"""Code checks for extract_facts, run after every model call.

check(raw, chunk) -> (facts, error)
  facts: list of dicts, each with "passed" and "reason" added; None if the whole output is rejected.
  error: why the output was rejected, else None.
"""
import json

from pydantic import BaseModel, ConfigDict, ValidationError

from slmresearch.verify import quote_in


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    claim: str
    quote: str
    helps_with: str


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    facts: list[Fact]


def fact_problem(fact, chunk):
    if not fact["claim"].strip():
        return "empty claim"
    if not fact["quote"].strip():
        return "empty quote"
    if not quote_in(chunk, fact["quote"]):  # shared with the scorer: slmresearch.verify
        return "quote not in chunk"
    return None


def check(raw, chunk):
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not JSON: {e}"
    try:
        out = Output.model_validate(data)
    except ValidationError as e:
        return None, "schema: " + "; ".join(err["msg"] for err in e.errors()[:3])
    facts = []
    for f in out.facts:
        fact = f.model_dump()
        fact["reason"] = fact_problem(fact, chunk)
        fact["passed"] = fact["reason"] is None
        facts.append(fact)
    return facts, None
