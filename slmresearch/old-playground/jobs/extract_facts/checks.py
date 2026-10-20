"""Code checks for the extract_facts job, run after every model call."""
import json
import re


def validate(value, schema, path="$"):
    """Tiny JSON-schema subset: type, properties, required, additionalProperties, items.
    Returns a list of error strings (empty means valid)."""
    types = {"object": dict, "array": list, "string": str}
    t = schema.get("type")
    if t and not isinstance(value, types[t]):
        return [f"{path}: expected {t}"]
    errors = []
    if t == "object":
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing '{key}'")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: extra field '{key}'")
        for key, sub in props.items():
            if key in value:
                errors += validate(value[key], sub, f"{path}.{key}")
    if t == "array" and "items" in schema:
        for i, item in enumerate(value):
            errors += validate(item, schema["items"], f"{path}[{i}]")
    return errors


def parse_output(raw, schema):
    """Returns (facts, error). facts is None when the whole output is rejected."""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not valid JSON: {e}"
    errors = validate(data, schema)
    if errors:
        return None, "schema: " + "; ".join(errors[:3])
    return data["facts"], None


def normalise(text):
    return re.sub(r"\s+", " ", text).strip().lower()


def check_fact(fact, chunk):
    """Returns None if the fact passes, else the reason it fails."""
    if not fact["claim"].strip():
        return "empty claim"
    if not fact["quote"].strip():
        return "empty quote"
    if normalise(fact["quote"]) not in normalise(chunk):
        return "quote not found in chunk"
    return None
