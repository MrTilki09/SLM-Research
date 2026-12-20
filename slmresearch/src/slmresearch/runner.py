"""`python -m slmresearch run <file or folder> ...`: documents in, vault notes and a short report out.

Each document (.txt .md .html .htm .pdf, or an http(s) link: fetched and saved first, fetcher.py) is cleaned (cleaner.clean_page), sent through the
Stage 2 pipeline with the default method (label clauses), and written to the project vault
(`vault/sources`, `vault/facts`, `vault/entities`), which is relinked and checked at the end.
The report goes to `runs/<timestamp>/run-report.md` (and `run-report.json`)."""
import csv
import datetime as dt
import json
import time
from pathlib import Path

from . import cues
from .cleaner import SUFFIXES, clean_page, tidy
from .fetcher import FetchError, fetch, is_url, thin_text_reason

# review aid: units NOT kept that carry a modal / legal-effect / deadline cue (on dev it shows 9 of 21 misses
# in 9% of the units; see NOTES "review aid")
REVIEW_COLUMNS = ["document", "section", "cue", "why_not_kept", "text", "source_url"]
RECOMMEND_COLUMNS = ["document", "section", "text", "source_url"]   # Stage 15: "should" advice, not requirements
FACT_COLUMNS = ["document", "n", "label", "quote", "claim", "note", "source_url"]   # every kept fact (facts.csv)
REQ_COLUMNS = ["document", "section", "type", "party", "category", "quote", "claim", "deadline", "amount", "sentence", "note",
               "source_url"]
from .jobs import LMStudioClient, RunLog
from .stage2 import METHODS, Stage2


def collect(paths):
    """Files to read, in a stable order; folders are searched recursively. http(s) links stay as strings (fetched
    in run_documents). Returns (files, missing)."""
    files, missing = [], []
    for raw in paths:
        if is_url(raw):
            files.append(str(raw).strip())
            continue
        p = Path(raw)
        if not p.exists():
            missing.append(str(p))
        elif p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in SUFFIXES)
        elif p.suffix.lower() in SUFFIXES:
            files.append(p)
        else:
            missing.append(f"{p} (not a .txt/.md/.html/.pdf file)")
    return files, missing


def lm_studio_problem(config):
    try:
        models = LMStudioClient(config.host, timeout=15).models()   # /v1/models can take ~5 s with several models listed
    except Exception as e:
        return f"LM Studio is not reachable at {config.host} ({e.__class__.__name__}). Start its local server."
    if config.model not in models:
        return f"Model {config.model!r} is not loaded in LM Studio (loaded: {', '.join(models) or 'none'})."
    return None


def run_documents(paths, config_path="config.yaml", method="label_clauses", claims=None, client=None,
                  extractor=None, progress=print, vault=None, workers=None, classifier=None,
                  unit_progress=None, on_card=None):
    """unit_progress(done, total): model calls of the current document (the chat page's progress).
    on_card(doc, card): the Stage 2 card of each document as soon as it is done (the chat page shows it)."""
    overrides = {}
    if classifier is not None:
        overrides["req_classifier"] = classifier
    if workers:
        overrides["workers"] = workers
    if claims is None and method == "requirements":
        claims = False          # the matrix shows the exact quote; rewritten claims cost ~20 s per 30 pages for nothing
    if claims is not None:
        overrides["write_claims"] = claims
    if extractor:
        overrides["html_extractor"] = extractor
    if vault:
        overrides["vault_dir"] = str(vault)
    s2 = Stage2(config_path, client, overrides)
    config = s2.config()
    if method not in METHODS:
        raise ValueError(f"method must be one of {', '.join(METHODS)}")
    files, missing = collect(paths)
    if client is None and METHODS[method]["model"]:
        problem = lm_studio_problem(config)
        if problem:
            raise RuntimeError(problem)
    log = RunLog(config.runs)
    docs, rows, review_rows, recommend_rows, key_dates, fact_rows = [], [], [], [], [], []
    for f in files:
        t0 = time.perf_counter()
        url = f if isinstance(f, str) else None
        doc = {"file": str(f), "type": "link" if url else f.suffix.lower().lstrip("."), "title": None, "words": 0,
               "error": None, "source_url": url or ""}
        try:
            if url:      # a link: fetch and save under data/fetched/<date>/, then read the saved copy
                try:
                    got = fetch(url, config.root / "data" / "fetched")
                except FetchError as e:
                    raise FetchError(f"link not used: {e}") from None
                f = got["path"]
                doc.update(file=str(f), type=got["kind"], fetched_at=got["fetched_at"], final_url=got["final_url"],
                           saved_meta=str(f.with_suffix(".json")))
            page = clean_page(f, config.html_extractor)
            doc.update(title=page["title"], words=len(page["text"].split()))
            if not page["text"].strip():
                raise ValueError("no text found (scanned PDF or empty page?)")
            if url and thin_text_reason(doc["words"]):
                raise FetchError(f"link not used: {thin_text_reason(doc['words'])}")
            card = s2.run_message(page["text"], page["title"], method, source_url=url, progress=unit_progress)
            if method == "requirements":
                text = tidy(page["text"])
                for x in card["facts"]:
                    section = cues.section_of(text, x.get("start")) or ""
                    rows.append({"document": f.name, "section": section,
                                 "type": x.get("label") or "", "party": x.get("party") or "",
                                 "category": x.get("category") or cues.category(x["quote"], section),
                                 "quote": x["quote"], "claim": x.get("claim") or "",
                                 "deadline": cues.deadline(x["quote"]) or "", "amount": cues.amount(x["quote"]) or "",
                                 "sentence": " ".join((x.get("sentence") or "").split()), "note": x.get("title") or "",
                                 "source_url": url or ""})
                for v in card.get("review") or []:   # review aid: cue units not kept, for a person to check
                    review_rows.append({"document": f.name, "section": cues.section_of(text, v.get("start")) or "",
                                        "cue": v["cue"], "why_not_kept": v["why"], "text": " ".join(v["text"].split()),
                                        "source_url": url or ""})
                doc["review"] = len(card.get("review") or [])
                for v in card.get("recommendations") or []:
                    recommend_rows.append({"document": f.name, "section": cues.section_of(text, v.get("start")) or "",
                                           "text": " ".join(v["text"].split()), "source_url": url or ""})
                doc["recommendations"] = len(card.get("recommendations") or [])
                from .reqeval import key_dates_block     # Stage 15: key dates block at the top of the matrix
                key_dates.extend({"document": f.name, "source_url": url or "", **k} for k in key_dates_block(text))
            n = card["numbers"]
            doc.update(units=n["units"], kept=n["kept"], dropped=n["dropped"], dropped_by_label=n["dropped_by_label"],
                       calls=n["calls"], errors=n["errors"], seconds=n["seconds"], claims=n.get("claims") or {},
                       source_note=card["vault"]["source"], message_id=card["id"],
                       samples=[{"claim": x.get("claim"), "quote": x["quote"], "note": x.get("title")}
                                for x in card["facts"][:5]])
            vault_facts = s2.vault.folder("facts")
            for i, x in enumerate(card["facts"], 1):     # every kept fact, in page order (facts.csv / the page)
                claim = x.get("claim") if x.get("claim") and x.get("claim") != x["quote"] else ""
                fact_rows.append({"document": Path(f).name, "n": i, "label": x.get("label") or "", "quote": x["quote"],
                                  "claim": claim, "note": x.get("title") or "", "source_url": url or "",
                                  "note_path": str(vault_facts / f"{x['title']}.md") if x.get("title") else ""})
            if on_card:
                on_card(doc, card)
        except FetchError as e:   # a link that could not be used: the reason is already plain words
            doc["error"] = str(e)
        except Exception as e:  # one bad document must not stop the folder
            doc["error"] = f"{e.__class__.__name__}: {e}"
        doc["wall_seconds"] = round(time.perf_counter() - t0, 1)
        docs.append(doc)
        if progress:
            progress(line_for(doc))
    vault = s2.vault
    touched = vault.root.exists() and not (method == "requirements" and not config.requirements_vault)
    stats = vault.relink(use_inferred=config.use_inferred_in_related) if touched else {}
    check = vault.check() if touched else {"ok": True}
    report = {"time": dt.datetime.now().isoformat(timespec="seconds"), "method": method,
              "model": config.model if METHODS[method]["model"] else None,
              "write_claims": config.write_claims, "html_extractor": config.html_extractor,
              "documents": docs, "missing": missing, "vault": str(vault.root),
              "vault_status": vault.status_counts() if vault.root.exists() else {},
              "relink": stats, "check_ok": check.get("ok"), "notes": check.get("notes"),
              "facts_without_links": len(check.get("facts_without_links") or []),
              "check_problems": {k: check[k] for k in ("broken_links", "duplicate_names", "bad_frontmatter",
                                                       "facts_without_source") if check.get(k)}}
    facts_csv = log.folder / "facts.csv"          # every kept fact of every document (not only the first 5)
    with open(facts_csv, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=FACT_COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(fact_rows)
    (log.folder / "facts.md").write_text(facts_markdown(fact_rows), encoding="utf-8")
    report.update(facts_csv=str(facts_csv), facts_md=str(log.folder / "facts.md"), facts_count=len(fact_rows))
    (log.folder / "facts.json").write_text(json.dumps(fact_rows, ensure_ascii=False), encoding="utf-8")
    if method == "requirements":
        csv_path = log.folder / "requirements.csv"
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as fh:   # utf-8-sig: Excel opens it right
            w = csv.DictWriter(fh, fieldnames=REQ_COLUMNS)
            w.writeheader()
            w.writerows(rows)
        report["requirements_csv"] = str(csv_path)
        review_path = log.folder / "requirements-review.csv"
        with open(review_path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=REVIEW_COLUMNS)
            w.writeheader()
            w.writerows(review_rows)
        report["review_csv"] = str(review_path)
        report["review_count"] = len(review_rows)
        rec_path = log.folder / "requirements-recommendations.csv"
        with open(rec_path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=RECOMMEND_COLUMNS)
            w.writeheader()
            w.writerows(recommend_rows)
        report["recommendations_csv"] = str(rec_path)
        report["recommendations_count"] = len(recommend_rows)
        report["key_dates"] = key_dates
        report["requirements"] = {t: sum(1 for r in rows if r["type"] == t) for t in ("obligation", "permission", "prohibition")}
    (log.folder / "run-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    md_path = log.folder / "run-report.md"
    md_path.write_text(report_markdown(report), encoding="utf-8")
    report["report_path"] = str(md_path)
    return report


def line_for(doc):
    name = Path(doc["file"]).name if not (doc.get("source_url") and doc["file"] == doc["source_url"]) else doc["file"]
    if doc.get("source_url"):
        name = f"{doc['source_url']} -> {Path(doc['file']).name}" if doc["file"] != doc["source_url"] else doc["source_url"]
    if doc["error"]:
        return f"{name}: ERROR {doc['error']}"
    c = doc.get("claims") or {}
    claims = f", claims {c.get('written', 0)}/{c.get('calls', 0)}" if c.get("calls") else ""
    return (f"{name}: {doc['words']} words, {doc['units']} clauses, {doc['kept']} facts kept, "
            f"{doc['dropped']} dropped{claims}, {doc['calls']} calls, {doc['seconds']} s model"
            f"{', ' + str(doc['errors']) + ' errors' if doc['errors'] else ''}")


def facts_markdown(rows):
    """facts.md: per document, every kept fact in page order (exact quote; claim when one was written)."""
    cell = lambda v: " ".join(str(v or "").split()).replace("|", "\\|")
    out = ["# Facts found", "", f"{len(rows)} facts. Each quote is exact; a claim is the standalone sentence the "
           "model wrote for a fragment (not checked). Note = the vault note's title.", ""]
    for doc in dict.fromkeys(r["document"] for r in rows):
        mine = [r for r in rows if r["document"] == doc]
        url = mine[0].get("source_url")
        out += [f"## {doc} ({len(mine)} facts)"] + ([f"Link: <{url}>"] if url else []) + [
            "", "| # | quote | claim | label | note |", "|---|---|---|---|---|"]
        out += [f"| {r['n']} | {cell(r['quote'])} | {cell(r['claim'])} | {cell(r['label'])} | {cell(r['note'])} |" for r in mine]
        out.append("")
    return "\n".join(out) + "\n"


def report_markdown(r, samples=True):
    """The short run summary; samples=False leaves out the first-5 lists (the Documents page shows every fact)."""
    docs = r["documents"]
    ok = [d for d in docs if not d["error"]]
    out = [f"# Run report {r['time']}", "",
           f"Method: `{r['method']}` · model: `{r['model']}` · write claims: `{r['write_claims']}` · "
           f"HTML reader: `{r['html_extractor']}`", "",
           "| document | type | words | clauses | kept | dropped | claims written | calls | model s | errors |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for d in docs:
        if d["error"]:
            out.append(f"| {d.get('source_url') or Path(d['file']).name} | {d['type']} | {d['words']} | - | - | - | - | - | - | "
                       f"{d['error']} |")
            continue
        c = d.get("claims") or {}
        out.append(f"| {Path(d['file']).name} | {d['type']} | {d['words']} | {d['units']} | {d['kept']} | "
                   f"{d['dropped']} | {c.get('written', 0)}/{c.get('calls', 0)} | {d['calls']} | {d['seconds']} | {d['errors']} |")
    tot = lambda k: sum(d.get(k) or 0 for d in ok)
    out.append(f"| **all ({len(ok)} ok, {len(docs) - len(ok)} failed)** | | {tot('words')} | {tot('units')} | "
               f"{tot('kept')} | {tot('dropped')} | {sum((d.get('claims') or {}).get('written', 0) for d in ok)} | "
               f"{tot('calls')} | {round(tot('seconds'), 1)} | {tot('errors')} |")
    if r["missing"]:
        out += ["", "Skipped: " + "; ".join(r["missing"])]
    if r.get("requirements_csv"):
        out += ["", f"Requirements matrix: `{r['requirements_csv']}` · {r['requirements']}"]
        if r.get("review_csv"):
            out += [f"Please check: `{r['review_csv']}` · {r['review_count']} sentence(s) with a modal, legal-effect "
                    f"or deadline cue that were not kept (the finder misses some requirements; most misses it can "
                    f"see are in this list)."]
        if r.get("recommendations_csv"):
            out += [f"Recommendations (\"should\" advice, not counted as requirements): `{r['recommendations_csv']}` · "
                    f"{r['recommendations_count']} sentence(s)."]
        if r.get("key_dates"):
            out += ["", "Key dates (found by code; check against the document):", ""] + \
                   [f"- **{k['date']}** · {k['text']} ({k['document']})" for k in r["key_dates"]]
    out += ["", f"Vault: `{r['vault']}` · {r['notes']} notes · check: **{'OK' if r['check_ok'] else 'PROBLEMS'}** · "
            f"statuses: {r['vault_status']} · facts with no link (warning): {r['facts_without_links']}"]
    if r["check_problems"]:
        out.append(f"Problems: {r['check_problems']}")
    out += ["", "Every fact is an exact quote from its document and is `unreviewed` until you approve it "
            "(Stage 2 page or the `status:` line in the note)."]
    if r.get("facts_csv"):
        out += ["", f"All {r['facts_count']} facts (every kept fact, in page order): `{r['facts_csv']}` · `{r['facts_md']}`. "
                    + ("Below: the first 5 per document." if samples else "")]
    for d in ok:
        out += ["", f"## {Path(d['file']).name}"] + ([f"Link: <{d['source_url']}> (fetched {d.get('fetched_at')}, "
                                                         f"saved copy `{d['file']}`)"] if d.get("source_url") else []) + [
                f"Source note: [[{d['source_note']}]]",
                f"Dropped by label: {d['dropped_by_label'] or 'none'}"]
        if not samples:
            continue
        out.append("First facts:")
        out += [f"- {s['claim'] or s['quote']}" + (f"  (quote: \"{s['quote']}\")" if s['claim'] else "")
                for s in d["samples"]] or ["- none"]
    return "\n".join(out) + "\n"
