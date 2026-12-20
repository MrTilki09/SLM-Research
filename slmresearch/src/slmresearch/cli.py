"""Command line: python -m slmresearch ingest|eval ..."""
import argparse
import sys
from pathlib import Path

from .config import load_config
from .evaluate import eval_and_report, text_table
from . import verify
from .jobs import ConstantClient, LMStudioClient, ReplayClient, RunLog, load_job
from .pipeline import process_page
from .vault import write_note


def build_parser():
    p = argparse.ArgumentParser(prog="slmresearch")
    p.add_argument("--config", default="config.yaml")
    sub = p.add_subparsers(dest="command", required=True)

    def setup_switches(sp):
        sp.add_argument("--no-chunking", action="store_true", help="whole page in one call")
        sp.add_argument("--votes", type=int, help="calls per chunk (3 = keep facts 2 of 3 produced)")
        sp.add_argument("--model", help="override the model in config.yaml")
        sp.add_argument("--reasoning", help="reasoning_effort sent with --model (e.g. none: thinking off)")
        sp.add_argument("--chunk-size", type=int, help="override chunk_size (words)")
        sp.add_argument("--chunk-overlap", type=int, help="override chunk_overlap (words)")
        sp.add_argument("--chunk-mode", choices=["words", "sentences"], help="override chunk_mode")
        sp.add_argument("--sentences-per-chunk", type=int,
                        help="sentences mode: N sentences per chunk (1 = one call per sentence; 0 = pack up to chunk_size words)")

    ing = sub.add_parser("ingest", help="page -> checked facts -> vault/inbox note")
    ing.add_argument("pages", nargs="+")
    ing.add_argument("--question", default="")
    ing.add_argument("--job", default="extract_facts", help="extract_facts or label_clauses")
    setup_switches(ing)

    ev = sub.add_parser("eval", help="score a job against data/gold")
    ev.add_argument("job")
    ev.add_argument("--runs", type=int, default=1, help="repeat to measure run-to-run agreement")
    ev.add_argument("--question", default="")
    ev.add_argument("--replay", metavar="CALLS_JSONL",
                    help="re-score saved model outputs instead of calling the model (use the original chunk settings)")
    ev.add_argument("--scorer", choices=["new", "old", "new-1to1"], default="new",
                    help="old = round-1 text matching; new = round-2 matching; new-1to1 = round-2 "
                         "matching where a produced fact credits at most one key fact")
    ev.add_argument("--claims", action="store_true", default=None,
                    help="label_clauses: run write_claims on kept fragments (overrides config.yaml)")
    ev.add_argument("--no-appositives", action="store_true",
                    help="label_clauses: round-3 clause splitter (no appositive rule), for comparisons")
    ev.add_argument("--baseline", choices=["every-clause"],
                    help="no model: label_clauses with every clause labelled fact")
    setup_switches(ev)

    rl = sub.add_parser("relink", help="Stage 2 vault: regenerate every auto block (safe to run twice)")
    rl.add_argument("--use-inferred", action="store_true",
                    help="let inferred entities make Related links for this run (overrides use_inferred_in_related)")
    sub.add_parser("check_vault", aliases=["check-vault"],
                   help="Stage 2 vault: links resolve, names unique, frontmatter parses, every fact has a source")

    rq = sub.add_parser("reqeval", help="Requirements Finder runs (B0 B0c B1 B2 M1 M2) on data/requirements")
    rq.add_argument("runs", nargs="*", default=["B0", "B0c", "B1", "B2", "M1", "M2"])
    rq.add_argument("--replay", metavar="CALLS_JSONL",
                    help="answer model runs from a saved calls.jsonl instead of LM Studio (same prompts needed)")
    rq.add_argument("--replay-run", help="use the answers logged under this run name (default: each run's own)")
    rq.add_argument("--final", action="store_true",
                    help="the final check: also score the frozen held-out and fresh final sets (use once, at the end)")
    rq.add_argument("--fresh", action="store_true",
                    help="score the frozen fresh set (pages 15-18) next to dev; use once")
    rq.add_argument("--next", action="store_true", dest="next_set",
                    help="score the frozen next set (pages 19-24) next to dev; use once")
    rq.add_argument("--check", action="store_true", dest="check_set",
                    help="score the frozen check set (pages 25-28, Stage 11) alone; use once")
    rq.add_argument("--check2", action="store_true", dest="check2_set",
                    help="score the frozen check2 set (pages 29-32, Stage 13) alone; use once")
    rq.add_argument("--check3", action="store_true", dest="check3_set",
                    help="score the frozen check3 set (pages 33-36, Stage 15) alone; use once")
    rq.add_argument("--check4", action="store_true", dest="check4_set",
                    help="score the frozen check4 set (pages 41-44, Stage 18) alone; use once")
    rq.add_argument("--check5", action="store_true", dest="check5_set",
                    help="score the frozen check5 set (pages 47-50, Stage 19) alone; use once")
    rq.add_argument("--check6", action="store_true", dest="check6_set",
                    help="score the frozen check6 set (pages 51-54, Stage 20) alone; use once")
    rq.add_argument("--all50", action="store_true",
                    help="Stage 21: every gold document but check6 (pages 01-50), 5-fold document CV")
    rq.add_argument("--pool27", action="store_true",
                    help="Stage 18: the pool without page 40 (pool3), i.e. the 27 documents with logged model answers")
    rq.add_argument("--pool", action="store_true",
                    help="Stage 11: score every used set (24 documents) with 4-fold document cross-validation")
    rq.add_argument("--base", help="with --pool: the run the others are compared with (default: first model run)")
    rq.add_argument("--workers", type=int, default=1,
                    help="model calls at once (default 1: repeatable; 4 = product speed, ~1.4%% labels differ)")
    rq.add_argument("--gold", default="gold", help="gold folder under data/requirements/ (gold = v1 rules, gold_v2 = v2)")

    rc = sub.add_parser("reqclf-train", help="train the requirement classifier (Stage 12) on gold_v2 -> models/req-classifier.json")
    rc.add_argument("--splits", nargs="+", default=["dev", "heldout", "final", "fresh", "next", "check"],
                    help="gold splits to train on (default: all 28 documents)")
    rx = sub.add_parser("reqexp", help="ReqExp public set (Zenodo 4630687): sentence -> requirement or not")
    rx.add_argument("runs", nargs="*", default=["B0", "M3t", "M6"])
    rx.add_argument("--final", action="store_true", help="score the held-out files (PURE_test, RFIs); once, at the end")
    rx.add_argument("--replay", metavar="CALLS_JSONL", help="answer model runs from a saved calls.jsonl")
    rx.add_argument("--limit", type=int, help="first N sentences only (smoke test)")

    cl = sub.add_parser("clauses", help="print the clauses of pages (no model), one per line")
    cl.add_argument("paths", nargs="+", help="page files or folders")

    rn = sub.add_parser("run", help="documents (.txt .md .html .pdf, files or folders) -> vault notes + report")
    rn.add_argument("paths", nargs="+", help="files, folders (searched recursively) or http(s) links (fetched, saved under data/fetched/)")
    rn.add_argument("--method", default="label_clauses",
                    help="label_clauses (default), sentence_per_call, clauses_no_model, or requirements "
                         "(Requirements Finder: compliance matrix + review list)")
    claims = rn.add_mutually_exclusive_group()
    claims.add_argument("--claims", dest="claims", action="store_true", default=None,
                        help="write a standalone claim for each kept fragment (overrides config.yaml)")
    claims.add_argument("--no-claims", dest="claims", action="store_false", help="keep the clause as the claim")
    rn.add_argument("--basic-html", action="store_true", help="use the round-1 HTML reader instead of main text")
    rn.add_argument("--vault", help="vault folder to write into (default: vault_dir in config.yaml, i.e. vault/)")
    rn.add_argument("--workers", type=int, help="model calls at once (default: workers in config.yaml, 8)")
    rn.add_argument("--no-classifier", action="store_true",
                    help="requirements: do not add the units the trained classifier is sure of (req_classifier)")

    sv = sub.add_parser("serve", help="local page: settings, run eval, read reports")
    sv.add_argument("--port", type=int, default=8765)

    cmp = sub.add_parser("compare", help="one table from several eval runs")
    cmp.add_argument("runs", nargs="+", metavar="LABEL=RUN_DIR[=SETUP]",
                     help="e.g. A=runs/2026-10-20T14-30-00='whole page'")
    cmp.add_argument("--out", default="comparison.md", help="file name inside a new runs/<timestamp>/ folder")
    cmp.add_argument("--by-scorer", action="store_true", help="found under new vs new-1to1 instead")
    cmp.add_argument("--round3", action="store_true",
                     help="columns found, trapped, useful, produced, calls, seconds (totals per run)")
    return p


def compare_command(args):
    from .compare import METRICS, METRICS_R3, by_scorer_markdown, comparison_markdown
    config = load_config(args.config)
    runs = []
    for spec in args.runs:
        label, run_dir, *setup = spec.split("=", 2)
        runs.append((label, setup[0] if setup else "", run_dir))
    text = by_scorer_markdown(runs) if args.by_scorer else \
        comparison_markdown(runs, METRICS_R3 if args.round3 else METRICS)
    log = RunLog(config.runs)
    path = log.folder / args.out
    path.write_text(text, encoding="utf-8")
    print(text)
    print(f"saved: {path.relative_to(config.root).as_posix()}")


def clauses_command(args):
    from .chunker import split_clauses
    from .cleaner import clean_page
    files = []
    for p in map(Path, args.paths):
        if not p.exists():
            print(f"{p.as_posix()}: does not exist")
        elif p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in {".txt", ".html", ".htm"})
        else:
            files.append(p)
    for f in files:
        page = clean_page(f)
        clauses = split_clauses(page["text"])
        print(f"===== {f.name}: {len(clauses)} clauses =====")
        last = None
        for c in clauses:
            if c["sentence_id"] != last:
                print(f"-- sentence {c['sentence_id']}")
                last = c["sentence_id"]
            print(f"   {c['text']}")
    return files


def main(argv=None, client=None):
    args = build_parser().parse_args(argv)
    if args.command == "compare":
        return compare_command(args)
    if args.command == "clauses":
        return clauses_command(args)
    if args.command == "reqeval":
        from .reqeval import RUNS, run_all, spec_of
        bad = [r for r in args.runs if r not in RUNS]
        if bad:
            sys.exit(f"unknown run(s): {', '.join(bad)}; choose from {', '.join(RUNS)}")
        if args.replay:   # replay saved answers; prompts the log does not have go to the live model
            from .jobs import FallbackClient
            live = client or LMStudioClient(load_config(args.config).host)
            # each model run replays its own tagged answers (--replay-run picks another run's, e.g. M3t for M4)
            client_for = lambda name: FallbackClient(ReplayClient(args.replay, args.replay_run or name), live) \
                if spec_of(name)["client"] == "model" else None
        else:
            client_for = (lambda name: client) if client else None
        from .reqeval import CHECK, CHECK2, CHECK3, CHECK4, CHECK5, ALL50, CHECK6, DEV_ONLY, FINAL, FRESH, NEXT, POOL, POOL27
        splits = ALL50 if args.all50 else POOL if args.pool else POOL27 if args.pool27 else FINAL if args.final else FRESH if args.fresh else NEXT if args.next_set else CHECK if args.check_set else CHECK2 if args.check2_set else CHECK3 if args.check3_set else CHECK4 if args.check4_set else CHECK5 if args.check5_set else CHECK6 if args.check6_set else DEV_ONLY
        results, folder = run_all(args.runs, load_config(args.config), client_for, splits, args.gold, args.workers,
                                  args.base)
        print(f"\nreport: {(folder / 'req-comparison.md').as_posix()}")
        return results
    if args.command == "reqclf-train":
        from .reqclf import MODEL_FILE, train_product
        m = train_product(load_config(args.config), args.splits)
        print(f"trained on {len(m['trained_on'])} documents, {m['units']} units ({m['positives']} requirements) "
              f"-> {MODEL_FILE.as_posix()}")
        return m
    if args.command == "reqexp":
        from .reqexp import RUNS as RX, run as rx_run
        bad = [r for r in args.runs if r not in RX]
        if bad:
            sys.exit(f"unknown run(s): {', '.join(bad)}; choose from {', '.join(RX)}")
        client_for = (lambda name: client) if client else None
        if args.replay:
            from .jobs import FallbackClient
            live = client or LMStudioClient(load_config(args.config).host)
            client_for = lambda name: FallbackClient(ReplayClient(args.replay, name), live)
        return rx_run(args.runs, load_config(args.config), "heldout" if args.final else "dev", client_for, args.limit)
    if args.command == "run":
        from .runner import run_documents
        try:
            report = run_documents(args.paths, args.config, args.method, args.claims, client,
                                   "basic" if args.basic_html else None, vault=args.vault,
                                   workers=args.workers, classifier=False if args.no_classifier else None)
        except RuntimeError as e:
            sys.exit(str(e))
        print(f"\nvault: {report['vault']} ({report['notes']} notes, check "
              f"{'OK' if report['check_ok'] else 'PROBLEMS'})\nreport: {report['report_path']}")
        if report["missing"]:
            print("skipped: " + "; ".join(report["missing"]))
        return report
    if args.command in ("relink", "check_vault", "check-vault"):
        import json as _json
        from .vaultgraph import Vault
        config = load_config(args.config)
        vault = Vault(config.root / "vault")
        if args.command == "relink":
            result = vault.relink(use_inferred=args.use_inferred or config.use_inferred_in_related)
        else:
            result = vault.check()
        print(_json.dumps(result, indent=1, ensure_ascii=False))
        if args.command != "relink" and not result["ok"]:
            sys.exit(1)
        return result
    if args.command == "serve":
        from .web import serve
        return serve(args.config, args.port, client)
    config = load_config(args.config, votes=args.votes, model=args.model,
                         no_chunking=args.no_chunking or None,
                         chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap,
                         chunk_mode=args.chunk_mode, sentences_per_chunk=args.sentences_per_chunk,
                         write_claims=getattr(args, "claims", None) if args.command == "eval" else None,
                         clause_appositives=False if getattr(args, "no_appositives", False) else None)
    verify.MODE = "new"  # eval sets its own mode from --scorer (evaluate.SCORERS)
    if getattr(args, "replay", None):
        client = ReplayClient(args.replay)
    if getattr(args, "baseline", None) == "every-clause":
        if args.job != "label_clauses":
            sys.exit("--baseline every-clause only works with: eval label_clauses")
        client = ConstantClient('{"label": "fact"}')
    client = client or LMStudioClient(config.host)
    if getattr(args, "reasoning", None) and args.model:
        from . import jobs as _jobs
        _jobs.REASONING_EFFORT[args.model] = args.reasoning

    if args.command == "eval":
        job = load_job(config, args.job)
        report, _, log = eval_and_report(job, client, config, args.runs, args.question,
                                         args.scorer, args.replay, args.baseline)
        if not report["pages"]:
            sys.exit(f"No page in {config.pages} has a gold file in {config.gold}.")
        print(text_table(report))
        print(f"\nreport: {(log.folder / 'report.md').relative_to(config.root).as_posix()}")
        print(f"calls:  {log.path.relative_to(config.root).as_posix()}")
        return

    log = RunLog(config.runs)
    if args.command == "ingest":
        job = load_job(config, args.job)
        for page in args.pages:
            r = process_page(page, job, client, config, log, args.question)
            if r["facts"]:
                path, added = write_note(config.inbox, r["source"], r["title"], r["facts"])
                dest = f"{path.relative_to(config.root).as_posix()} (+{added} new)"
            else:
                dest = "no note written"
            bad = sum(c["facts"] is None for c in r["calls"])
            print(f"{r['source']}: {len(r['chunks'])} chunk(s), {len(r['calls'])} call(s), "
                  f"{bad} rejected output(s), {len(r['candidates'])} facts produced, "
                  f"{len(r['failed'])} failed checks, {r['duplicates_removed']} duplicate(s), "
                  f"{len(r['facts'])} kept -> {dest}")
            for err in sorted({c["error"] for c in r["calls"] if c["error"]}):
                print(f"  error: {err}")
        print(f"calls:  {log.path.relative_to(config.root).as_posix()}")
