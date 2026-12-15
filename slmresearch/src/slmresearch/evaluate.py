"""Scores a job against data/gold. Never reads data/answer-key.md."""
import json
from pathlib import Path

from .pipeline import process_page
from .verify import gold_overlap, quote_in, same_fact

PAGE_SUFFIXES = {".txt", ".html", ".htm"}
SPLITS = ["dev", "heldout"]  # subtotal order; a page without "split" counts as "dev"


def gold_pages(config):
    """[(page path, gold dict)] for every page in data/pages that has a gold file (none if the folder is missing,
    e.g. a user project with no test pages)."""
    out = []
    if not config.pages.is_dir():
        return out
    for page in sorted(config.pages.iterdir()):
        gold = config.gold / f"{page.stem}.json"
        if page.suffix.lower() in PAGE_SUFFIXES and gold.exists():
            out.append((page, json.loads(gold.read_text(encoding="utf-8"))))
    return out


def ratio(a, b):
    return round(a / b, 3) if b else None


NOT_A_START = {"and", "but", "which", "who", "whom", "whose", "though", "while", "because", "after", "before",
               "it", "its", "they", "their", "them", "this", "these", "those", "he", "she", "his", "her",
               "or", "so", "then", "where", "when", "creating", "making", "including"}


def is_standalone(claim):
    """Readable on its own, by a code rule: at least 4 words and it does not start with a
    connector or a pronoun (so it names what it is about)."""
    words = claim.split()
    return len(words) >= 4 and words[0].strip("\"'(").lower() not in NOT_A_START


# scorer name -> (text matching mode in verify.py, one-to-one crediting)
SCORERS = {"old": ("old", False), "new": ("new", False), "new-1to1": ("new", True)}


def matches(quote, targets, threshold):
    """Indexes of targets (dicts with "quote") whose quote words are >= threshold covered."""
    return [i for i, t in enumerate(targets) if t.get("quote") and gold_overlap(t["quote"], quote) >= threshold]


def credit(facts, keys, threshold, one_to_one=False):
    """For each fact, the key indexes it credits.
    many-to-many: every key it covers at >= threshold (one long quote can credit several keys).
    one-to-one:   a fact credits at most one key and a key is credited at most once. All
                  (fact, key) pairs at >= threshold are taken greedily by overlap score, highest
                  first; ties go to the earlier fact, then the earlier key (page order)."""
    if not one_to_one:
        return [matches(f["quote"], keys, threshold) for f in facts]
    pairs = [(-gold_overlap(k["quote"], f["quote"]), fi, ki)
             for fi, f in enumerate(facts) for ki, k in enumerate(keys)
             if k.get("quote") and gold_overlap(k["quote"], f["quote"]) >= threshold]
    hits, used_f, used_k = [[] for _ in facts], set(), set()
    for _, fi, ki in sorted(pairs):
        if fi not in used_f and ki not in used_k:
            hits[fi].append(ki)
            used_f.add(fi)
            used_k.add(ki)
    return hits


def score_page(result, gold, threshold, one_to_one=False, claim_threshold=0.8):
    """Metrics for one processed page against its gold facts and traps."""
    calls = result["calls"]
    produced = result["candidates"]           # facts the model gave, after votes, before checks
    kept = result["facts"]                    # passed the quote check, deduped
    keys, traps = gold["facts"], gold.get("traps", [])
    kept_hits = credit(kept, keys, threshold, one_to_one)
    found = {i for hits in kept_hits for i in hits}
    key_hits = credit(produced, keys, threshold, one_to_one)
    any_key = [matches(f["quote"], keys, threshold) for f in produced]
    useful = [f for f, hits in zip(produced, key_hits) if hits]
    trapped = [(f, [traps[i] for i in matches(f["quote"], traps, threshold)])
               for f, hits in zip(produced, key_hits) if not hits]
    trapped = [(f, ts) for f, ts in trapped if ts]
    unsupported = [f for f, hits in zip(produced, any_key)
                   if not hits and not quote_in(result["text"], f["quote"])]
    merged = [(f, [keys[i]["claim"] for i in hits]) for f, hits in zip(kept, kept_hits)]
    merged = [(f, cs) for f, cs in merged if len(cs) > 1]
    extra = clause_metrics(result, keys, traps, threshold) if result.get("units") else {}
    # claim quality: a kept fact credited to a key fact whose claim covers >= threshold of the
    # key's *claim* words (the quote is what earns the credit; this checks the readable claim)
    claim_match = sum(1 for f, hits in zip(kept, kept_hits) for i in hits
                      if keys[i].get("claim") and gold_overlap(keys[i]["claim"], f.get("claim") or f["quote"]) >= threshold)
    if result.get("units") is not None:
        from .pipeline import is_fragment
        extra.update(standalone=sum(is_standalone(f.get("claim") or f["quote"]) for f in kept),
                     fragments=sum(is_fragment(f) for f in kept),
                     claims_written=sum(bool(f.get("claim_written")) for f in kept),
                     claims_rejected=sum(bool(f.get("claim_error")) for f in kept),
                     claim_calls=len(result.get("claim_calls") or []))
    return {
        **extra,
        "claim_match": claim_match,
        "calls": len(calls),
        "call_errors": sum(c["call_failed"] for c in calls),
        "valid_outputs": sum(c["facts"] is not None for c in calls),
        "produced": len(produced),
        "grounded": sum(f["passed"] for f in produced),
        "failed": len(result["failed"]),
        "duplicates_removed": result["duplicates_removed"],
        "kept": len(kept),
        "gold": len(keys),
        "found": len(found),
        "useful": len(useful),
        "trapped": len(trapped),
        "unsupported": len(unsupported),
        "seconds": round(sum(c["seconds"] for c in calls), 2),
        "chunks": len(result["chunks"]),
        "missed_facts": [g["claim"] for i, g in enumerate(keys) if i not in found],
        "trapped_facts": [f'{f["claim"]} ("{f["quote"]}") -> {ts[0]["type"]} trap' for f, ts in trapped],
        "merged_facts": [f'{f["claim"]}: 1 fact -> {len(cs)} key facts ({"; ".join(cs)})' for f, cs in merged],
        "unsupported_facts": [f'{f["claim"]} ("{f["quote"]}")' for f in unsupported],
        "errors": sorted({c["error"] for c in calls if c["error"]}),
    }


def clause_metrics(result, keys, traps, threshold):
    """label_clauses only. A clause "matches" a key / trap when it covers >= threshold of its
    words (any match, not one-to-one: this is about what the labeller did with each clause)."""
    dropped, traps_kept, traps_removed, labels = [], [], [], {}
    for u in result["units"]:
        labels[u["label"]] = labels.get(u["label"], 0) + 1
        is_key = bool(matches(u["text"], keys, threshold))
        is_trap = not is_key and bool(matches(u["text"], traps, threshold))
        if is_key and u["label"] != "fact":
            dropped.append(f'{u["text"]} -> {u["label"]}')
        if is_trap:
            (traps_kept if u["label"] == "fact" else traps_removed).append(f'{u["text"]} -> {u["label"]}')
    return {"clauses": len(result["units"]), "real_facts_dropped": len(dropped),
            "traps_kept": len(traps_kept), "trap_clauses": len(traps_kept) + len(traps_removed),
            "dropped_facts": dropped, "kept_traps": traps_kept, "removed_traps": traps_removed,
            "label_counts": labels}


def score_variant(result, gold, threshold, scorer, claim_threshold):
    """found / trapped / useful for one page under another scorer, from the same outputs:
    the quote check and dedupe are redone with that scorer's text matching."""
    from . import verify
    mode, one_to_one = SCORERS[scorer]
    saved = verify.MODE
    verify.MODE = mode
    try:
        chunk_text = {c["id"]: c["text"] for c in result["chunks"]}
        cands = [{**f, "passed": bool(f["claim"].strip()) and bool(f["quote"].strip())
                  and quote_in(chunk_text[f["chunk"]], f["quote"])} for f in result["candidates"]]
        kept, _ = verify.dedupe([f for f in cands if f["passed"]], claim_threshold)
        s = score_page({**result, "candidates": cands, "facts": kept, "units": None},
                       gold, threshold, one_to_one)
    finally:
        verify.MODE = saved
    return {k: s[k] for k in ("found", "gold", "trapped", "useful", "produced")}


def rates(s):
    return {"schema_validity": ratio(s["valid_outputs"], s["calls"] - s["call_errors"]),
            "grounded_rate": ratio(s["grounded"], s["produced"]),
            "recall": ratio(s["found"], s["gold"]),
            "useful_rate": ratio(s["useful"], s["produced"]),
            "unsupported_rate": ratio(s["unsupported"], s["produced"]),
            "sec_per_chunk": ratio(s["seconds"], s["calls"] / max(1, s.get("votes", 1))),
            "calls": s["calls"]}


def agreement(fact_sets, claim_threshold):
    """Share of distinct facts (across all runs) that appear in every run."""
    distinct = []
    for facts in fact_sets:
        for f in facts:
            if not any(same_fact(f, d, claim_threshold) for d in distinct):
                distinct.append(f)
    if not distinct:
        return None
    every = [d for d in distinct
             if all(any(same_fact(d, f, claim_threshold) for f in facts) for facts in fact_sets)]
    return round(len(every) / len(distinct), 3)


def subtotal(name, pages, votes, runs):
    total = {k: sum(p["total"][k] for p in pages) for k in pages[0]["total"]}
    total.update(votes=votes, runs=runs)
    return {"page": name, "total": total, **rates(total), "agreement": None,
            "by_scorer": sum_scorers(pages)}


def sum_scorers(items):
    """Add up {"by_scorer": {name: {found, gold, trapped, useful, produced}}} dicts."""
    out = {}
    for item in items:
        for name, v in item.get("by_scorer", {}).items():
            acc = out.setdefault(name, {k: 0 for k in v})
            for k in v:
                acc[k] += v[k]
    return out


def run_eval(job, client, config, log, runs=1, question="", scorer="new"):
    one_to_one = SCORERS[scorer][1]
    pages = []
    for path, gold in gold_pages(config):
        scores, kept_sets = [], []
        for r in range(1, runs + 1):
            result = process_page(path, job, client, config, log, question, run=r)
            s = score_page(result, gold, config.match_threshold, one_to_one)
            s["by_scorer"] = {name: score_variant(result, gold, config.match_threshold, name,
                                                  config.dedupe_claim_threshold) for name in SCORERS}
            scores.append(s)
            kept_sets.append(result["facts"])
        total = {k: sum(s[k] for s in scores) for k in scores[0]
                 if isinstance(scores[0][k], (int, float)) and not isinstance(scores[0][k], bool)}
        total.update(votes=config.votes, runs=runs)
        pages.append({"page": path.name, "split": gold.get("split", "dev"), "runs": scores,
                      "total": total, **rates(total), "by_scorer": sum_scorers(scores),
                      "agreement": agreement(kept_sets, config.dedupe_claim_threshold) if runs > 1 else None,
                      "traps": gold.get("traps", [])})
    groups = [s for s in SPLITS if any(p["split"] == s for p in pages)]
    groups += sorted({p["split"] for p in pages} - set(SPLITS))
    subtotals = [subtotal(s, [p for p in pages if p["split"] == s], config.votes, runs) for s in groups]
    overall = subtotal("ALL", pages, config.votes, runs) if pages else {}
    return {"pages": pages, "subtotals": subtotals, "overall": overall, "scorer": scorer}


COLUMNS = [("page", "page"), ("split", "split"), ("chunks", "chunks"), ("calls", "calls"),
           ("errors", "call_errors"), ("valid", "schema_validity"), ("produced", "produced"),
           ("grounded", "grounded_rate"), ("failed", "failed"), ("dupes", "duplicates_removed"),
           ("found", "found"), ("recall", "recall"), ("useful", "useful_rate"), ("trapped", "trapped"),
           ("unsupp", "unsupported_rate"), ("agree", "agreement"), ("s/chunk", "sec_per_chunk")]


def table_rows(report):
    """Counts are per run (averaged when --runs > 1); rates are over all runs."""
    rows = []
    summary = report.get("subtotals", []) + ([report["overall"]] if report["overall"] else [])
    for p in report["pages"] + summary:
        t = p["total"]
        per = lambda k: f"{t[k] / t['runs']:g}"
        val = {"page": p["page"][:30], "split": p.get("split", ""), "chunks": per("chunks"),
               "produced": per("produced"), "call_errors": str(t["call_errors"]),
               "failed": per("failed"), "duplicates_removed": per("duplicates_removed"),
               "trapped": per("trapped"), "found": f'{per("found")}/{per("gold")}',
               **{k: p.get(k) for k in ("calls", "schema_validity", "grounded_rate", "recall",
                                        "useful_rate", "unsupported_rate", "agreement", "sec_per_chunk")}}
        rows.append(["-" if val[key] is None else str(val[key]) for _, key in COLUMNS])
    return [h for h, _ in COLUMNS], rows


def text_table(report):
    head, rows = table_rows(report)
    widths = [max(len(x) for x in col) for col in zip(head, *rows)]
    fmt = lambda r: "  ".join(x.ljust(w) for x, w in zip(r, widths))
    return "\n".join([fmt(head), "  ".join("-" * w for w in widths), *map(fmt, rows)])


def scorer_table(report):
    names = list(SCORERS)
    head = ["page", "split"] + [f"{n} {m}" for n in names for m in ("found", "trapped", "useful")]
    rows = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    runs = report["overall"]["total"]["runs"] if report.get("overall") else 1
    for p in report["pages"] + report.get("subtotals", []) + ([report["overall"]] if report.get("overall") else []):
        cells = [p["page"], p.get("split", "")]
        for n in names:
            v = p.get("by_scorer", {}).get(n)
            if not v:
                cells += ["-", "-", "-"]
                continue
            cells += [f'{v["found"] / runs:g}/{v["gold"] / runs:g}', f'{v["trapped"] / runs:g}',
                      str(ratio(v["useful"], v["produced"]) if v["produced"] else "-")]
        rows.append("| " + " | ".join(cells) + " |")
    return rows


def markdown_report(report, settings):
    head, rows = table_rows(report)
    out = ["# Evaluation report", "", "Settings: " + ", ".join(f"`{k}={v}`" for k, v in settings.items()), "",
           "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    out += ["", "Counts are per run (averaged over runs); rates are over all runs. "
            "Columns: errors = model calls that failed on the server side, with no output "
            "(left out of validity); valid = schema validity rate of the outputs that came back; "
            "grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; "
            "dupes = duplicates removed; found = key facts matched by a kept fact; "
            "useful = produced facts matching at least one key fact; trapped = produced facts whose "
            "quote matches a trap quote and no key fact; unsupp = produced facts matching no key "
            "fact and not quoted from the page; agree = share of facts present in every run; "
            "s/chunk = model seconds per chunk. Rows dev / heldout / ALL are subtotals."]
    out += ["", f"Main scorer: `{report.get('scorer', 'new')}`. The same outputs under every scorer "
            "(counts per run; quote check and dedupe redone with each scorer's text matching):", ""]
    out += scorer_table(report)
    if any("clauses" in p["total"] for p in report["pages"]):
        out += ["", "| page | split | clauses | real facts dropped | trap clauses | traps kept |",
                "|---|---|---|---|---|---|"]
        for p in report["pages"] + report.get("subtotals", []) + [report["overall"]]:
            t = p["total"]
            out.append(f"| {p['page']} | {p.get('split', '')} | {t['clauses'] / t['runs']:g} | "
                       f"{t['real_facts_dropped'] / t['runs']:g} | {t['trap_clauses'] / t['runs']:g} | "
                       f"{t['traps_kept'] / t['runs']:g} |")
    for p in report["pages"]:
        out += ["", f"## {p['page']} ({p['split']})"]
        for i, s in enumerate(p["runs"], 1):
            label = f" (run {i})" if len(p["runs"]) > 1 else ""
            if s["errors"]:
                out.append(f"- Errors{label}: " + "; ".join(s["errors"]))
            if "clauses" in s:
                out.append(f"- Labels{label}: " + ", ".join(f"{k} {v}" for k, v in sorted(s["label_counts"].items())))
                out.append(f"- Real facts dropped{label}: " + ("; ".join(s["dropped_facts"]) or "none"))
                out.append(f"- Traps kept{label}: " + ("; ".join(s["kept_traps"]) or "none"))
                out.append(f"- Traps removed{label}: " + ("; ".join(s["removed_traps"]) or "none"))
            out.append(f"- Missed{label}: " + ("; ".join(s["missed_facts"]) or "none"))
            out.append(f"- Trapped{label}: " + ("; ".join(s["trapped_facts"]) or "none"))
            out.append(f"- Merged{label}: " + ("; ".join(s["merged_facts"]) or "none"))
            out.append(f"- Unsupported{label}: " + ("; ".join(s["unsupported_facts"]) or "none"))
        if p["traps"]:
            out.append("- Traps in this page: " + "; ".join(f"{t['type']}: {t['note']}" for t in p["traps"]))
    return "\n".join(out) + "\n"


def eval_settings(job, config, runs, scorer, replay, baseline=None):
    return {**job.settings(config), "job": job.name, "baseline": baseline or "",
            "chunk_mode": config.chunk_mode if job.unit == "chunks" else "clauses",
            "chunk_size": config.chunk_size, "chunk_overlap": config.chunk_overlap,
            "sentences_per_chunk": config.sentences_per_chunk,
            "sentence_overlap": config.sentence_overlap, "no_chunking": config.no_chunking,
            "votes": config.votes, "runs": runs, "match_threshold": config.match_threshold,
            "scorer": scorer, "replay": replay or "", "write_claims": config.write_claims,
            "clause_appositives": config.clause_appositives}


def eval_and_report(job, client, config, runs=1, question="", scorer="new", replay=None, baseline=None):
    """Run an eval, write report.md/report.json into a new runs/<ts>/ folder. Used by the CLI
    and the page. Returns (report, settings, log)."""
    from . import verify
    from .jobs import RunLog
    if scorer not in SCORERS:
        raise ValueError(f"scorer must be one of {', '.join(SCORERS)}")
    verify.MODE = SCORERS[scorer][0]
    log = RunLog(config.runs)
    try:
        report = run_eval(job, client, config, log, runs, question, scorer)
    except Exception:
        if not any(log.folder.iterdir()):  # e.g. bad chunk settings: nothing ran, leave no folder
            log.folder.rmdir()
        raise
    settings = eval_settings(job, config, runs, scorer, replay, baseline)
    if report["pages"]:
        write_report(report, settings, log.folder)
    return report, settings, log


def write_report(report, settings, folder):
    path = Path(folder) / "report.md"
    path.write_text(markdown_report(report, settings), encoding="utf-8")
    (Path(folder) / "report.json").write_text(
        json.dumps({"settings": settings, **report}, indent=1, default=str), encoding="utf-8")
    return path
