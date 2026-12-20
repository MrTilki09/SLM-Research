"""Stage 17: sort a run's missed gold quotes (run C2or) by structure. Usage: python scripts/miss_classes.py runs/<time>/req-results.json"""
import json, re, sys
from collections import Counter, defaultdict
d = json.load(open(sys.argv[1], encoding="utf-8"))
rs = d["runs"] if isinstance(d, dict) and "runs" in d else d
r = [x for x in rs if x["run"] == "C2or"][0]
MODAL = re.compile(r"\b(shall|must|may|will|required|requires?|cannot|can not|prohibited|agrees?|responsible|entitled|obligat\w+|need to|has to|have to)\b", re.I)
LEGAL = re.compile(r"\b(is|are|shall be|will be)\s+(deemed|void|null|binding|final|conclusive|construed|subject to|governed|considered)\b|\bconstitutes?\b|\bwaives?\b|\bbecome[s]? the property\b|\bis not\b.*\bliable\b", re.I)
IMPER = re.compile(r"^(?:\(?[a-z0-9ivx]{1,4}[.)]\s*)?(submit|provide|include|attach|complete|sign|return|contact|send|list|describe|identify|state|indicate|ensure|maintain|keep|notify|report|use|mark|deliver|attend|read|review|print|enclose|upload|email|e-mail|mail|furnish|demonstrate|explain|obtain|retain|comply|follow|label|place|have|do not|don't|never)\b", re.I)
LABEL = re.compile(r"^[A-Z][\w /&().'’-]{2,50}:\s*\S")
DATE = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December|\d{1,2}/\d{1,2}/\d{2,4})\b", re.I)
ITEM = re.compile(r"^\s*(?:\(?[a-z0-9ivx]{1,4}[.)]|[-•*–])\s+")
COND = re.compile(r"^(?:\(?[a-z0-9ivx]{1,4}[.)]\s*)?(if|when|where|unless|in the event|provided that)\b", re.I)
classes = Counter(); by_type = defaultdict(Counter); ex = defaultdict(list)
for p in r["pages"]:
    t = p["page"].split("-")[1]
    for m in p["missed"]:
        q = " ".join(m["quote"].split())
        if MODAL.search(q):
            c = "has modal (model/type/split miss)"
        elif LABEL.match(q) and DATE.search(q):
            c = "label line with date (title block / schedule)"
        elif LABEL.match(q):
            c = "label: value line (form / title block)"
        elif LEGAL.search(q):
            c = "legal-effect clause"
        elif COND.match(q):
            c = "numbered condition"
        elif IMPER.match(q):
            c = "imperative (command)"
        elif len(q.split()) <= 8:
            c = "short item (form / checklist field)"
        else:
            c = "other no-modal sentence"
        classes[c] += 1; by_type[c][t] += 1
        if len(ex[c]) < 6: ex[c].append(f"{p['page'][:2]} {q[:110]}")
for c, n in classes.most_common():
    print(f"{n:4} {c}  {dict(by_type[c])}")
    for e in ex[c]: print("      ", e)
