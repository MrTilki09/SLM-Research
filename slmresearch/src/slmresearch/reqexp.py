"""Second test set: ReqExp (Zenodo 4630687, CC BY 4.0), one sentence -> requirement or not.

dev = PURE_valid.csv (decisions allowed); held-out = PURE_test.csv and Final_dataset_RFIs.csv (scored once, with
--final). PURE_train.csv is not used. Each sentence goes through the same pipeline as a document (hybrid units,
label_requirements, optional trap rules); the sentence counts as a requirement when any unit is kept.

Two mappings, because ReqExp's "requirement" is a software requirement where "should" counts:
- strict:  kept = obligation / permission / prohibition (our GUIDELINES)
- +hedge:  also opinion_or_hedge units that contain should / recommended / desirable (ReqExp's reading)"""
import csv
import re
import time
from collections import Counter

from . import cues, verify
from .jobs import RunLog, load_job
from .pipeline import process_text
from .reqeval import RegexClient, drop_traps, make_client, regex_label, rescue_strong

FILES = {"dev": ["PURE_valid.csv"], "heldout": ["PURE_test.csv", "Final_dataset_RFIs.csv"]}
RUNS = {"B0": "regex cue rule (no model)", "M3t": "label job, hybrid units", "M6": "M3t + trap rules",
        "M6s": "M6 + keep every shall/must unit the model dropped"}
SOFT = re.compile(r"\b(?:should|recommended|desirable|preferabl[ye]|ideally)\b", re.IGNORECASE)


def load(config, split="dev"):
    """[(file, row_no, sentence, is_requirement)]"""
    out = []
    for name in FILES[split]:
        path = config.root / "data" / "reqexp" / "raw" / name
        rows = list(csv.reader(path.open(encoding="utf-8", errors="replace")))
        head = rows[0]
        text_i = head.index("Requirement")
        label_i = head.index("Req/Not Req")
        for i, r in enumerate(rows[1:], 1):
            if len(r) <= max(text_i, label_i) or not r[text_i].strip():
                continue
            out.append((name, i, " ".join(r[text_i].split()), r[label_i].strip() in ("Req", "1", "yes")))
    return out


def predict(name, sentence, job, client, cfg, log, page):
    """(strict, plus_hedge) predictions for one sentence."""
    if name == "B0":
        lab = regex_label(sentence)
        strict = lab != "not_a_claim"
        return strict, strict or bool(SOFT.search(sentence))
    r = process_text({"source": page, "title": page, "text": sentence}, job, client, cfg, log, run=name)
    facts = rescue_strong(r) if name == "M6s" else r["facts"]
    facts = drop_traps(facts, r["chunks"]) if name in ("M6", "M6s") else facts
    strict = bool(facts)
    soft = any(u["label"] == "opinion_or_hedge" and SOFT.search(u["text"]) for u in r["units"])
    return strict, strict or soft


def score(pairs):
    tp = sum(p and g for p, g in pairs)
    fp = sum(p and not g for p, g in pairs)
    fn = sum(g and not p for p, g in pairs)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"n": len(pairs), "gold_req": tp + fn, "tp": tp, "fp": fp, "fn": fn,
            "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3)}


def run(names, config, split="dev", client_for=None, limit=None):
    cfg = config.model_copy(update={"label_unit": "hybrid", "write_claims": False, "votes": 1, "workers": 1})
    job = load_job(cfg, "label_requirements")
    verify.MODE = "new"
    data = load(cfg, split)[:limit] if limit else load(cfg, split)
    log = RunLog(cfg.runs)
    results = []
    for name in names:
        client = (client_for(name) if client_for else None) or (None if name == "B0" else make_client("model", cfg))
        t0 = time.perf_counter()
        rows = []
        for f, i, s, gold in data:
            strict, soft = predict(name, s, job, client, cfg, log, f"{f}:{i}")
            rows.append({"file": f, "row": i, "sentence": s, "gold": gold, "strict": strict, "soft": soft})
        res = {"run": name, "what": RUNS[name], "seconds": round(time.perf_counter() - t0, 1), "by_file": {}}
        for f in sorted({r["file"] for r in rows}):
            sub = [r for r in rows if r["file"] == f]
            res["by_file"][f] = {m: score([(r[m], r["gold"]) for r in sub]) for m in ("strict", "soft")}
        res["errors"] = rows
        results.append(res)
        for f, d in res["by_file"].items():
            print(f"{name:4} {f:24} strict P {d['strict']['precision']} R {d['strict']['recall']} F1 {d['strict']['f1']}"
                  f" | +hedge P {d['soft']['precision']} R {d['soft']['recall']} F1 {d['soft']['f1']}")
    md = ["# ReqExp sentence-level results", "", f"split: {split} ({', '.join(FILES[split])})", "",
          "| run | file | n | gold req | strict P | strict R | strict F1 | +hedge P | +hedge R | +hedge F1 | s |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        for f, d in r["by_file"].items():
            s, h = d["strict"], d["soft"]
            md.append(f"| {r['run']} | {f} | {s['n']} | {s['gold_req']} | {s['precision']} | {s['recall']} | {s['f1']} "
                      f"| {h['precision']} | {h['recall']} | {h['f1']} | {r['seconds']} |")
    md += ["", "Published BERT (ReqExp): PURE P 0.92 / R 0.80; RFIs P 0.90 / R 0.71."]
    (log.folder / "reqexp-results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    import json
    (log.folder / "reqexp-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"report: {(log.folder / 'reqexp-results.md').as_posix()}")
    return results, log.folder
