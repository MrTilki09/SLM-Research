"""Code checks for pick_party. The enum in schema.json is replaced per document (see reqeval.pick_parties).

choice(raw, options) -> (party or None, error): the answer must be exactly {"party": <one of options or "none">}.
"""
import json


def choice(raw, options):
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not JSON: {e}"
    if not isinstance(data, dict) or set(data) != {"party"} or not isinstance(data["party"], str):
        return None, "schema: expected exactly {\"party\": \"...\"}"
    if data["party"] not in list(options) + ["none"]:
        return None, f"not in the list: {data['party']!r}"
    return (None if data["party"] == "none" else data["party"]), None


def check(raw, unit):   # pipeline contract (unused: this job is called through reqeval.pick_parties)
    party, error = choice(raw, [])
    return ([] if error is None else None), error
