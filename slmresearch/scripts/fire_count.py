"""Stage 17: for each run in a pool comparison, the documents whose output differs from M8c (where a rule fires). Usage: python scripts/fire_count.py runs/<time>"""
import json, sys
d = json.load(open(sys.argv[1] + "/req-results.json", encoding="utf-8"))
rs = d["runs"] if isinstance(d, dict) and "runs" in d else d
by = {r["run"]: {p["page"]: p for p in r["pages"]} for r in rs}
KEYS = ("produced", "found", "real", "traps_kept", "type_correct", "deadline_hit", "deadline_extra", "party_comb_hit",
        "category_model_hit", "review_size", "review_caught")
def sig(p):
    return tuple(p.get(k) for k in KEYS) + (tuple(sorted(m["quote"] for m in p["missed"])),
                                            tuple(sorted(str(f) for f in p["false_positives"])))
base = by["M8c"]
for run in by:
    if run == "M8c":
        continue
    fired = [pg for pg in base if sig(base[pg]) != sig(by[run][pg])]
    gain = [pg for pg in fired if by[run][pg]["found"] != base[pg]["found"] or by[run][pg]["produced"] != base[pg]["produced"]]
    print(f"{run:11} fires on {len(fired):2}/{len(base)} docs (kept set changes on {len(gain):2}): {' '.join(sorted(p[:2] for p in fired))}")
