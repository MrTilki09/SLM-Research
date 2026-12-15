"""Code checks for pick_fields (called through reqeval.pick_fields). The party enum is replaced per document.

choice(raw, options) -> ((party or None, category) or None, error)."""
import json

CATEGORIES = ("submission", "eligibility", "technical", "commercial", "schedule", "penalties", "other")


def choice(raw, options):
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not JSON: {e}"
    if not isinstance(data, dict) or set(data) != {"party", "category"}:
        return None, "schema: expected exactly {\"party\": ..., \"category\": ...}"
    if data["party"] not in list(options) + ["none"]:
        return None, f"party not in the list: {data['party']!r}"
    if data["category"] not in CATEGORIES:
        return None, f"category not in the list: {data['category']!r}"
    return ((None if data["party"] == "none" else data["party"]), data["category"]), None


def check(raw, unit):   # pipeline contract (unused)
    return None, "use reqeval.pick_fields"
