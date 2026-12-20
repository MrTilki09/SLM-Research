"""Code checks for match_facts (called through vaultmatch.judge).

relation(raw, a, b) -> (relation or None, error)
  - the answer must be exactly {"relation": <one of RELATIONS>};
  - "same" needs the same numbers in both facts: "1820" vs "1824" is not the same fact, so it
    becomes "related" (the note says code changed it).
"""
import json
import re

RELATIONS = ("same", "adds_detail", "contradicts", "related", "unrelated")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def numbers(text):
    return sorted(n.replace(",", ".") for n in NUMBER.findall(text or ""))


def relation(raw, a, b):
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not JSON: {e}"
    if not isinstance(data, dict) or set(data) != {"relation"} or data["relation"] not in RELATIONS:
        return None, "schema: expected exactly {\"relation\": one of " + ", ".join(RELATIONS) + "}"
    rel = data["relation"]
    if rel == "same" and numbers(a) != numbers(b):
        return "related", "code: 'same' but the numbers differ"
    return rel, None


def check(raw, unit):   # pipeline contract (unused: this job is called through vaultmatch.judge)
    rel, error = relation(raw, unit, unit)
    return ([] if rel else None), error
