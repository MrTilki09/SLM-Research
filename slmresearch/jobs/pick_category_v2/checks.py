"""Code checks for pick_category (called through reqeval.pick_categories).

choice(raw) -> (category or None, error): the answer must be exactly {"category": <one of CATEGORIES>}."""
import json

CATEGORIES = ("submission", "eligibility", "technical", "commercial", "schedule", "penalties", "other")


def choice(raw):
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not JSON: {e}"
    if not isinstance(data, dict) or set(data) != {"category"} or data["category"] not in CATEGORIES:
        return None, "schema: expected exactly {\"category\": <one of the list>}"
    return data["category"], None


def check(raw, unit):   # pipeline contract (unused)
    cat, error = choice(raw)
    return ([] if error is None else None), error
