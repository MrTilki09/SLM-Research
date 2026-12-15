"""Stage 21: unit-level classifier experiments on the 50 gold documents (pages 01-50; check6 is not used).

No LLM calls: units, gold labels and cached nomic embeddings only. Everything is 5-fold document CV, stratified
by doc type (reqeval.cv_folds), each fold's model trained only on the other folds' documents.

  python -m slmresearch.clfexp [out.md]

1. Learning curve: requirement-or-not classifier trained on n = 5/10/20/30/40 documents (5 random document draws
   per n below 40, spread over doc types), scored on every held-out unit: ROC AUC, average precision, and recall /
   precision at the product's "or" threshold (P >= 0.8).
2. Input variants at n = 40: base (unit embedding), ctx (+ previous unit and list lead-in), feats (+ 0/1
   features), both. Pooled and per doc type.
3. Type and category heads (multinomial) on the units that match a gold requirement, against the code rules
   (cue_type with the sentence / lead-in context; cues.category with the section heading).
The end-to-end F1 effects (C2or, C1) come from `reqeval ... --all50`, not from here.
"""
import statistics
import sys
from pathlib import Path

N_CURVE = (5, 10, 20, 30, 40)
SEEDS = (0, 1, 2, 3, 4)
VARIANTS = ("base", "ctx", "feats", "both")
HI = 0.8


def load(cfg):
    from . import reqclf
    from .evaluate import matches
    from .jobs import load_job
    from .pipeline import units_for
    from .reqeval import ALL50, THRESHOLD, gold_pages
    c = cfg.model_copy(update={"label_unit": "hybrid"})
    job = load_job(c, "label_requirements")
    emb = reqclf.Embedder(c.host, c.root)
    data = []
    for path, gold in gold_pages(c, ALL50, "gold_v2"):
        text = path.read_text(encoding="utf-8")
        units = units_for(text, job, c)
        reqs = gold["requirements"]
        gt = [(lambda m: reqs[m[0]] if m else None)(matches(u["text"], reqs, THRESHOLD)) for u in units]
        d = {"page": path.name, "doc_type": gold.get("doc_type"), "units": units, "text": text,
             "y": [1 if g else 0 for g in gt], "gt": gt}
        d["X"] = {v: reqclf.page_matrix(units, text, emb, v) for v in VARIANTS}
        data.append(d)
    return data


def _metrics(y, p):
    from sklearn.metrics import average_precision_score, roc_auc_score
    kept = [i for i, q in enumerate(p) if q >= HI]
    tp = sum(y[i] for i in kept)
    return {"auc": round(roc_auc_score(y, p), 3), "ap": round(average_precision_score(y, p), 3),
            "r80": round(tp / max(1, sum(y)), 3), "p80": round(tp / max(1, len(kept)), 3)}


def cv_probs(data, variant="base", n=None, seed=0):
    from . import reqclf
    from .reqeval import cv_folds
    out = {}
    for fold in cv_folds(data, 5):
        train = [d for d in data if d["page"] not in fold]
        if n and n < len(train):
            train = reqclf.subsample(train, n, seed)
        m = reqclf.train([x for d in train for x in d["X"][variant]], [v for d in train for v in d["y"]], norm=False)
        for d in data:
            if d["page"] in fold:
                out[d["page"]] = reqclf.predict(m, d["X"][variant], norm=False)
    return out


def pooled(data, probs, pages=None):
    ds = [d for d in data if pages is None or d["page"] in pages]
    return _metrics([v for d in ds for v in d["y"]], [q for d in ds for q in probs[d["page"]]])


def heads(data, variant="base"):
    """Type / category heads vs the code rules, on units that match a gold requirement (held-out folds)."""
    from . import cues, reqclf
    from .reqeval import MODAL, cue_type, cv_folds, type_context
    res = {f: {"clf": 0, "code": 0, "hyb": 0, "n": 0} for f in ("type", "category")}
    by_type = {}
    for fold in cv_folds(data, 5):
        train = [d for d in data if d["page"] not in fold]
        models = {}
        for f in ("type", "category"):
            X = [x for d in train for x, g in zip(d["X"][variant], d["gt"]) if g and g.get(f)]
            y = [g[f] for d in train for g in d["gt"] if g and g.get(f)]
            models[f] = reqclf.train(X, y, norm=False)
        for d in data:
            if d["page"] not in fold:
                continue
            idx = [i for i, g in enumerate(d["gt"]) if g]
            if not idx:
                continue
            pred = {f: m.predict(d["X"][variant][idx]).tolist() for f, m in models.items()}
            for j, i in enumerate(idx):
                u, g = d["units"][i], d["gt"][i]
                code = {"type": cue_type(u["text"], "obligation", type_context(u, d["units"])),
                        "category": cues.category(u["text"], cues.section_of(d["text"], u["start"]))}
                for f in ("type", "category"):
                    if not g.get(f):
                        continue
                    hyb = code[f] if (f == "type" and MODAL.search(u["text"])) else pred[f][j]
                    r = res[f]
                    r["n"] += 1
                    r["clf"] += pred[f][j] == g[f]
                    r["code"] += code[f] == g[f]
                    r["hyb"] += hyb == g[f]
                    t = by_type.setdefault((f, d["doc_type"]), {"clf": 0, "code": 0, "n": 0})
                    t["n"] += 1
                    t["clf"] += pred[f][j] == g[f]
                    t["code"] += code[f] == g[f]
    return res, by_type


def main(out_path=None):
    from .config import load_config
    from .reqeval import cv_folds
    cfg = load_config("config.yaml")
    data = load(cfg)
    lines = [f"# Stage 21 classifier experiments ({len(data)} documents, "
             f"{sum(len(d['units']) for d in data)} units, {sum(sum(d['y']) for d in data)} requirement units; "
             "5-fold document CV stratified by doc type)", ""]
    lines += ["Folds: " + "; ".join(", ".join(n.split("-")[0] for n in f) for f in cv_folds(data, 5)), ""]
    lines += ["## 1. Learning curve (requirement or not, base input)", "",
              "Mean ± sd over 5 document draws (one draw at n = 40). AUC / AP over all held-out units; r80 / p80 = "
              "recall / precision of the units with P >= 0.8 (the product's \"or\" threshold).", "",
              "| training docs | AUC | AP | r80 | p80 |", "|---|---|---|---|---|"]
    for n in N_CURVE:
        runs = [pooled(data, cv_probs(data, "base", n, s)) for s in (SEEDS if n < 40 else (0,))]
        cell = lambda k: (f"{statistics.fmean(r[k] for r in runs):.3f} ± {statistics.pstdev([r[k] for r in runs]):.3f}"
                          if len(runs) > 1 else f"{runs[0][k]:.3f}")
        lines.append(f"| {n} | {cell('auc')} | {cell('ap')} | {cell('r80')} | {cell('p80')} |")
        print("curve", n, runs[-1], flush=True)
    types = sorted({d["doc_type"] for d in data})
    lines += ["", "## 2. Input variants (40 training docs per fold)", "",
              "| variant | AUC | AP | r80 | p80 | " + " | ".join(f"AP {t}" for t in types) + " |",
              "|---|---|---|---|---|" + "---|" * len(types)]
    for v in VARIANTS:
        pr = cv_probs(data, v)
        m = pooled(data, pr)
        per = [pooled(data, pr, {d["page"] for d in data if d["doc_type"] == t})["ap"] for t in types]
        lines.append(f"| {v} | {m['auc']} | {m['ap']} | {m['r80']} | {m['p80']} | " + " | ".join(map(str, per)) + " |")
        print("variant", v, m, flush=True)
    lines += ["", "## 3. Type and category on units that match a gold requirement", "",
              "code = cue_type (with sentence / lead-in context) and cues.category (with section heading); clf = "
              "multinomial head; hyb (type only) = cue type when the unit has a modal, else clf.", "",
              "| field (input) | units | code | clf | hyb |", "|---|---|---|---|---|"]
    bt = {}
    for v in ("base", "both"):
        res, by_type = heads(data, v)
        for f, r in res.items():
            lines.append(f"| {f} ({v}) | {r['n']} | {r['code'] / r['n']:.3f} | {r['clf'] / r['n']:.3f} | "
                         f"{r['hyb'] / r['n']:.3f} |")
        if v == "base":
            bt = by_type
    lines += ["", "By doc type (base input): code / clf", "", "| field | " + " | ".join(types) + " |",
              "|---|" + "---|" * len(types)]
    for f in ("type", "category"):
        lines.append(f"| {f} | " + " | ".join(
            f"{bt[(f, t)]['code'] / bt[(f, t)]['n']:.3f} / {bt[(f, t)]['clf'] / bt[(f, t)]['n']:.3f}"
            if (f, t) in bt else "-" for t in types) + " |")
    md = "\n".join(lines) + "\n"
    if out_path:
        Path(out_path).write_text(md, encoding="utf-8")
    print(md)
    return md


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
