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
    ev.add_argument("--baseline", choices=["every-clause"],
                    help="no model: label_clauses with every clause labelled fact")
    setup_switches(ev)

    cl = sub.add_parser("clauses", help="print the clauses of pages (no model), one per line")
    cl.add_argument("paths", nargs="+", help="page files or folders")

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
    if args.command == "serve":
        from .web import serve
        return serve(args.config, args.port, client)
    config = load_config(args.config, votes=args.votes, model=args.model,
                         no_chunking=args.no_chunking or None,
                         chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap,
                         chunk_mode=args.chunk_mode, sentences_per_chunk=args.sentences_per_chunk)
    verify.MODE = "new"  # eval sets its own mode from --scorer (evaluate.SCORERS)
    if getattr(args, "replay", None):
        client = ReplayClient(args.replay)
    if getattr(args, "baseline", None) == "every-clause":
        if args.job != "label_clauses":
            sys.exit("--baseline every-clause only works with: eval label_clauses")
        client = ConstantClient('{"label": "fact"}')
    client = client or LMStudioClient(config.host)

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
