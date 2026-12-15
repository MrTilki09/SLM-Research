"""Stage 18: sub-causes of a run's (C2or) missed gold quotes on the pool: boundary mismatch with a kept item,
lead-in, mid-sentence fragment, dropped by a code trap rule, or dropped by the model.
Usage: python scripts/miss_subcauses.py runs/<time>/req-results.json"""
import json, re, sys
from collections import Counter, defaultdict
from slmresearch import cues
d = json.load(open(sys.argv[1], encoding="utf-8"))
rs = d["runs"] if isinstance(d, dict) and "runs" in d else d
r = [x for x in rs if x["run"] == "C2or"][0]
MODAL = re.compile(r"\b(shall|must|may|will|required|requires?|cannot|prohibited|agrees?|responsible|entitled|need to|has to|have to)\b", re.I)
W = lambda s: set(re.findall(r"[a-z0-9]+", s.lower()))
cause = defaultdict(Counter); ex = defaultdict(list)
for p in r["pages"]:
    fps = [f["quote"] for f in p["false_positives"]]
    for m in p["missed"]:
        q = " ".join(m["quote"].split()); wq = W(q)
        group = "modal" if MODAL.search(q) else ("fragment" if len(q.split()) <= 8 else "other")
        if group == "other":
            continue
        ov = max((len(wq & W(f)) / max(1, len(wq)) for f in fps), default=0)
        if ov >= 0.5:
            c = "boundary: a kept row overlaps it (split / quote span differs)"
        elif q.rstrip().endswith(":"):
            c = "lead-in ending ':'"
        elif re.match(r"^(?:and|or|but|which|that|who|where|as|to|for|of|in|with|by|are|is|be)\b", q) or q[:1].islower():
            c = "mid-sentence piece (starts lower case / with a joiner)"
        elif cues.trap_reason(q, None):
            c = f"code trap rule fires ({cues.trap_reason(q, None)})"
        else:
            c = "unit dropped (model label)"
        cause[group][c] += 1
        if len(ex[(group, c)]) < 4:
            ex[(group, c)].append(f"{p['page'][:2]} {q[:105]}")
for g in ("modal", "fragment"):
    print(f"== {g}: {sum(cause[g].values())}")
    for c, n in cause[g].most_common():
        print(f"{n:4} {c}")
        for e in ex[(g, c)]:
            print("        ", e)
