"""Checks data/requirements/<gold dir>/*.json against the rules in GUIDELINES.md. Exit code 1 on any problem.
Run: python data/requirements/validate_gold.py [gold|gold_v2]   (from slmresearch/)"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TYPES = {"obligation", "permission", "prohibition"}
TRAP_TYPES = {"definition", "background", "hedge", "example", "reference", "heading"}
CATEGORIES = {"submission", "eligibility", "technical", "commercial", "schedule", "penalties", "other"}
SPLITS = {"dev", "heldout", "final", "fresh", "next", "check", "check2", "check3", "pool2", "pool3", "pool4", "check4", "check5", "check6"}


def norm(s):
    s = s.translate(str.maketrans({c: '"' for c in "'‘’“”"}))
    return re.sub(r"\s+", " ", s).strip().lower()


def main():
    problems, totals = [], {"requirements": 0, "traps": 0}
    gold_dir = sys.argv[1] if len(sys.argv) > 1 else "gold"      # gold (v1 rules) or gold_v2
    golds = sorted((HERE / gold_dir).glob("*.json"))
    if not golds:
        problems.append("no gold files")
    for g in golds:
        try:
            gold = json.loads(g.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            problems.append(f"{g.name}: not JSON: {e}")
            continue
        page = HERE / "pages" / gold.get("page", "")
        if not page.exists():
            problems.append(f"{g.name}: page {gold.get('page')!r} not found")
            continue
        text = norm(page.read_text(encoding="utf-8"))
        if gold.get("split") not in SPLITS:
            problems.append(f"{g.name}: split must be dev, heldout, final or fresh")
        reqs, traps = gold.get("requirements", []), gold.get("traps", [])
        totals["requirements"] += len(reqs)
        totals["traps"] += len(traps)
        for i, r in enumerate(reqs):
            where = f"{g.name} requirement {i}"
            if norm(r.get("quote", "")) not in text or not r.get("quote", "").strip():
                problems.append(f"{where}: quote not in page: {r.get('quote', '')[:80]!r}")
            if r.get("type") not in TYPES:
                problems.append(f"{where}: bad type {r.get('type')!r}")
            if r.get("category") not in CATEGORIES:
                problems.append(f"{where}: bad category {r.get('category')!r}")
            for k in ("party", "deadline", "amount"):
                if k not in r:
                    problems.append(f"{where}: missing field {k}")
        for i, t in enumerate(traps):
            where = f"{g.name} trap {i}"
            if norm(t.get("quote", "")) not in text or not t.get("quote", "").strip():
                problems.append(f"{where}: quote not in page: {t.get('quote', '')[:80]!r}")
            if t.get("type") not in TRAP_TYPES:
                problems.append(f"{where}: bad trap type {t.get('type')!r}")
        both = {norm(r["quote"]) for r in reqs} & {norm(t["quote"]) for t in traps}
        if both:
            problems.append(f"{g.name}: quote listed as requirement and trap: {sorted(both)[:2]}")
        print(f"{g.name:34} {gold.get('split', '?'):8} requirements {len(reqs):3}  traps {len(traps):3}")
    print(f"total: {totals['requirements']} requirements, {totals['traps']} traps, {len(golds)} files")
    for p in problems:
        print("PROBLEM:", p)
    print("OK" if not problems else f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
