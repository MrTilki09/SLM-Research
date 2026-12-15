"""Inter-annotator agreement between two gold folders (default gold vs gold_v2) on the pages both have.
Run: .venv\\Scripts\\python.exe data/requirements/agreement.py [gold] [gold_v2]   (from slmresearch/)

Requirement-level F1: one-to-one matching, greedy by overlap; a pair matches when each quote covers >= 60%
of the other's words (strict, symmetric) - also shown: either direction (lenient).
Type agreement and Cohen's kappa on matched pairs; party / category agreement on matched pairs.
Traps: same matching on trap quotes."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
T = 0.6


def words(s):
    s = s.translate(str.maketrans({c: "'" for c in "‘’“”\""}))
    return set(re.findall(r"[a-z0-9]+(?:[.,'\-][a-z0-9]+)*", s.lower()))


def cover(a, b):
    wa = words(a)
    return len(wa & words(b)) / len(wa) if wa else 0.0


def match(xs, ys, strict=True):
    pairs = []
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            a, b = cover(x["quote"], y["quote"]), cover(y["quote"], x["quote"])
            ok = min(a, b) >= T if strict else max(a, b) >= T
            if ok:
                pairs.append((-(a + b), i, j))
    used_i, used_j, out = set(), set(), []
    for _, i, j in sorted(pairs):
        if i not in used_i and j not in used_j:
            used_i.add(i), used_j.add(j), out.append((i, j))
    return out


def f1(n_match, n_a, n_b):
    return 2 * n_match / (n_a + n_b) if n_a + n_b else 1.0


def kappa(pairs):
    if not pairs:
        return float("nan")
    po = sum(a == b for a, b in pairs) / len(pairs)
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / len(pairs) ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def norm_party(p):
    return (p or "").strip().lower().removeprefix("the ").rstrip("s")


def main():
    a_dir, b_dir = (sys.argv[1:3] + ["gold", "gold_v2"][len(sys.argv[1:3]):])[:2]
    rows, tot = [], Counter()
    all_types = []
    for fb in sorted((HERE / b_dir).glob("*.json")):
        fa = HERE / a_dir / fb.name
        if not fa.exists():
            continue
        ga, gb = json.loads(fa.read_text("utf-8")), json.loads(fb.read_text("utf-8"))
        ra, rb, ta, tb = ga["requirements"], gb["requirements"], ga.get("traps", []), gb.get("traps", [])
        strict, lenient, traps = match(ra, rb), match(ra, rb, strict=False), match(ta, tb)
        types = [(ra[i]["type"], rb[j]["type"]) for i, j in strict]
        all_types += types
        c = Counter(req_a=len(ra), req_b=len(rb), strict=len(strict), lenient=len(lenient),
                    type_same=sum(a == b for a, b in types),
                    party_same=sum(norm_party(ra[i]["party"]) == norm_party(rb[j]["party"]) for i, j in strict),
                    cat_same=sum(ra[i]["category"] == rb[j]["category"] for i, j in strict),
                    trap_a=len(ta), trap_b=len(tb), trap_match=len(traps))
        # a requirement in one gold that the other lists as a trap
        c["req_a_as_trap_b"] = len(match(ra, tb))
        c["req_b_as_trap_a"] = len(match(rb, ta))
        tot.update(c)
        rows.append((fb.stem, c))
    print(f"agreement {a_dir} (A) vs {b_dir} (B), match = each quote covers >= {T:.0%} of the other\n")
    print("| page | req A | req B | matched | F1 strict | F1 lenient | type agree | party agree | category agree "
          "| traps A / B / matched | A-req = B-trap | B-req = A-trap |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, c in rows + [("**all**", tot)]:
        m = c["strict"] or 1
        print(f"| {name} | {c['req_a']} | {c['req_b']} | {c['strict']} | {f1(c['strict'], c['req_a'], c['req_b']):.3f} "
              f"| {f1(c['lenient'], c['req_a'], c['req_b']):.3f} | {c['type_same'] / m:.3f} | {c['party_same'] / m:.3f} "
              f"| {c['cat_same'] / m:.3f} | {c['trap_a']} / {c['trap_b']} / {c['trap_match']} "
              f"| {c['req_a_as_trap_b']} | {c['req_b_as_trap_a']} |")
    print(f"\ntype kappa on matched pairs: {kappa(all_types):.3f}")
    conf = Counter((a, b) for a, b in all_types if a != b)
    if conf:
        print("type disagreements (A -> B): " + ", ".join(f"{a}->{b} {n}" for (a, b), n in conf.most_common()))


if __name__ == "__main__":
    main()
