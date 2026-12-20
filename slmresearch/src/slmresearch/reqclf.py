"""Stage 12 lever: a trained requirement-or-not classifier on unit embeddings.

Each unit is embedded with LM Studio's embedding model (nomic-embed-text v1.5, /v1/embeddings, with the
"classification: " task prefix) and a logistic regression (scikit-learn) gives P(unit is a requirement).
Training labels come from the gold: a unit is positive when it matches a gold requirement (the scorer's matcher).
Evaluation trains only on the other folds' documents (`reqeval.cv_folds`), optionally plus ReqExp's PURE_train
sentences (CC BY 4.0, `data/reqexp/raw/PURE_train.csv`).

Embeddings are cached in `cache/embeddings-<model>.jsonl` (hash of the text -> vector), so reruns cost nothing.
"""
import csv
import hashlib
import json
import time
import urllib.request
from pathlib import Path

EMBED_MODEL = "text-embedding-nomic-embed-text-v1.5"
PREFIX = "classification: "


class Embedder:
    def __init__(self, host, root, model=EMBED_MODEL, batch=64, prefix=PREFIX):
        """prefix: nomic's task prefix ("classification: " for the requirement classifier,
        "clustering: " for comparing facts with each other); it is part of the cache key."""
        self.host, self.model, self.batch, self.prefix = host.rstrip("/"), model, batch, prefix
        self.path = Path(root) / "cache" / f"embeddings-{model.replace('/', '_')}.jsonl"
        self.cache, self.seconds, self.embedded = {}, 0.0, 0
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                d = json.loads(line)
                self.cache[d["h"]] = d["v"]

    def key(self, text):
        return hashlib.sha1((self.prefix + " ".join(text.split())).encode("utf-8")).hexdigest()

    def __call__(self, texts):
        todo = list(dict.fromkeys(t for t in texts if self.key(t) not in self.cache))
        if todo:
            self.path.parent.mkdir(exist_ok=True)
            with self.path.open("a", encoding="utf-8") as out:
                for i in range(0, len(todo), self.batch):
                    part = todo[i:i + self.batch]
                    t0 = time.perf_counter()
                    body = json.dumps({"model": self.model, "input": [self.prefix + " ".join(t.split()) for t in part]})
                    req = urllib.request.Request(f"{self.host}/embeddings", data=body.encode("utf-8"),
                                                 headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=120) as resp:
                        data = json.loads(resp.read().decode("utf-8"))["data"]
                    self.seconds += time.perf_counter() - t0
                    self.embedded += len(part)
                    for t, d in zip(part, sorted(data, key=lambda d: d["index"])):
                        h = self.key(t)
                        self.cache[h] = d["embedding"]
                        out.write(json.dumps({"h": h, "v": d["embedding"]}) + "\n")
        return [self.cache[self.key(t)] for t in texts]


def unit_labels(units, gold, threshold):
    """1 when the unit matches a gold requirement (the scorer's matcher), else 0."""
    from .evaluate import matches
    reqs = gold["requirements"]
    return [1 if matches(u["text"], reqs, threshold) else 0 for u in units]


def pure_train(root):
    """ReqExp PURE_train sentences: [(text, 1 for Req / 0 for Not_Req)]."""
    path = Path(root) / "data" / "reqexp" / "raw" / "PURE_train.csv"
    with path.open(encoding="utf-8", errors="replace", newline="") as f:
        rows = list(csv.DictReader(f))
    return [(r["Requirement"], 1 if r["Req/Not Req"].strip().lower() == "req" else 0)
            for r in rows if (r.get("Requirement") or "").strip()]


def _norm(X):
    import numpy as np
    X = np.asarray(X, dtype=float)
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)


def train(X, y, C=1.0, weights=None, norm=True):
    """L2 logistic regression with balanced classes on L2-normalised vectors (norm=False: X is already built by
    page_matrix, whose parts are normalised one by one). Several classes in y: multinomial (type / category)."""
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    clf = LogisticRegression(C=C, class_weight="balanced", max_iter=3000)
    clf.fit(_norm(X) if norm else np.asarray(X, dtype=float), np.asarray(y),
            sample_weight=None if weights is None else np.asarray(weights))
    return clf


def predict(clf, X, norm=True):
    import numpy as np
    return clf.predict_proba(_norm(X) if norm else np.asarray(X, dtype=float))[:, 1].tolist()


def predict_label(clf, X, norm=True):
    import numpy as np
    return clf.predict(_norm(X) if norm else np.asarray(X, dtype=float)).tolist()


# ----- Stage 21 experiments: context and simple features next to the embedding (variant "ctx" / "feats" / "both")

SECTION_TYPES = ("none", "submission", "schedule", "eligibility", "commercial", "penalties", "technical")
FEATURE_NAMES = ("modal", "strong", "deadline", "list_item", "has_lead_in", "lead_in_modal", "is_lead_in",
                 "heading", "trap_cue", "short") + tuple(f"section_{t}" for t in SECTION_TYPES)


def unit_features(units, text):
    """Plain 0/1 features per unit: modal / strong cue, a deadline, a list item mark, a lead-in before it (and
    whether that lead-in has a modal), the unit is itself a lead-in, heading, a trap cue, under 6 words, and the
    type of its section heading (cues.category of the heading; "none" without one)."""
    import re
    from . import cues
    from .reqeval import MODAL, STRONG, ends_lead, lead_in_for
    rows = []
    for u in units:
        t = u["text"]
        lead = lead_in_for(u, units)
        sec = cues.section_of(text, u.get("start"))
        st = cues.category(sec) if sec else "none"
        rows.append([bool(MODAL.search(t)), bool(STRONG.search(t)), bool(cues.deadline(t)),
                     bool(cues._MARK.match(t) or re.match(r"\s*[-•●▪]\s", t)), bool(lead),
                     bool(lead and MODAL.search(lead)), ends_lead(t), cues.is_heading(t),
                     cues.trap_reason(t) is not None, len(t.split()) < 6]
                    + [st == x for x in SECTION_TYPES])
    return [[float(v) for v in r] for r in rows]


def page_matrix(units, text, embedder, variant="base"):
    """Rows for the classifier. base: the unit's embedding (normalised); ctx: + embeddings of the previous unit
    and of the list lead-in (zeros when there is none); feats: + unit_features; both: all three parts."""
    import numpy as np
    from .reqeval import lead_in_for
    E = _norm(embedder([u["text"] for u in units]))
    parts = [E]
    if variant in ("ctx", "both"):
        def ctx(texts):
            out = np.zeros_like(E)
            idx = [i for i, t in enumerate(texts) if t.strip()]
            if idx:
                out[idx] = _norm(embedder([texts[i] for i in idx]))
            return out
        parts += [ctx([units[i - 1]["text"] if i else "" for i in range(len(units))]),
                  ctx([lead_in_for(u, units) or "" for u in units])]
    if variant in ("feats", "both"):
        parts.append(np.asarray(unit_features(units, text), dtype=float))
    return np.hstack(parts)


def subsample(pages, n, seed=0):
    """n training documents, spread over doc types (shuffled within each type by seed, then dealt round-robin)."""
    import random
    rng = random.Random(seed)
    by_type = {}
    for p in sorted(pages, key=lambda p: p["page"]):
        by_type.setdefault(p["doc_type"], []).append(p)
    for v in by_type.values():
        rng.shuffle(v)
    order = []
    while any(by_type.values()):
        for t in sorted(by_type):
            if by_type[t]:
                order.append(by_type[t].pop())
    return order[:n]


# ----- the product model (`slmresearch reqclf-train`; used by `run --method requirements` when req_classifier)

MODEL_FILE = Path("models") / "req-classifier.json"
THRESHOLD_OR = 0.8     # Stage 12: a unit the label job did not keep is kept when P >= 0.8 (C2or, pooled CV)


def train_product(config, splits, gold_dir="gold_v2"):
    """Train on every unit of the gold pages in `splits`; write models/req-classifier.json (plain numbers, no
    pickle: the product needs only numpy to score). Returns the model dict."""
    from datetime import date
    from .jobs import load_job
    from .pipeline import units_for
    from .reqeval import THRESHOLD, gold_pages
    cfg = config.model_copy(update={"label_unit": "hybrid"})
    job = load_job(cfg, "label_requirements")
    emb = Embedder(cfg.host, cfg.root)
    X, y, pages = [], [], []
    for path, gold in gold_pages(cfg, tuple(splits), gold_dir):
        units = units_for(path.read_text(encoding="utf-8"), job, cfg)
        X += emb([u["text"] for u in units])
        y += unit_labels(units, gold, THRESHOLD)
        pages.append(path.name)
    clf = train(X, y)
    model = {"embed_model": EMBED_MODEL, "prefix": PREFIX, "threshold_or": THRESHOLD_OR,
             "coef": clf.coef_[0].tolist(), "intercept": float(clf.intercept_[0]),
             "trained_on": pages, "units": len(y), "positives": int(sum(y)), "date": date.today().isoformat(),
             "how": "L2 logistic regression, balanced classes, C=1, on L2-normalised nomic embeddings"}
    out = cfg.root / MODEL_FILE
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(model), encoding="utf-8")
    return model


def load_product(root):
    path = Path(root) / MODEL_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def score(model, X):
    """P(requirement) per vector with the saved model (numpy only)."""
    import numpy as np
    z = _norm(X) @ np.asarray(model["coef"]) + model["intercept"]
    return (1 / (1 + np.exp(-z))).tolist()


def add_confident(r, model, embedder):
    """Product step (C2or): units the label job did not keep whose P >= threshold_or become kept obligations
    (type from the cue rule later), marked "classifier". Changes r["facts"] and r["units"]; returns the count."""
    kept = {f["chunk"] for f in r["facts"]}
    todo = [c for c in r["chunks"] if c["id"] not in kept]
    if not todo:
        return 0
    probs = score(model, embedder([c["text"] for c in todo]))
    extra = [{"claim": c["text"], "quote": c["text"], "helps_with": "", "label": "obligation", "type": "obligation",
              "passed": True, "reason": None, "chunk": c["id"], "sentence": c["sentence"], "classifier": True}
             for c, p in zip(todo, probs) if p >= model.get("threshold_or", THRESHOLD_OR)]
    ids = {f["chunk"] for f in extra}
    for u in r.get("units", []):
        if u["id"] in ids:
            u["model_label"], u["label"] = u["label"], "obligation"
    r["facts"] = sorted(r["facts"] + extra, key=lambda f: f["chunk"])
    return len(extra)
