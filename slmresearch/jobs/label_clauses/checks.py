"""Code checks for label_clauses, run after every model call.

check(raw, clause) -> (facts, error), same contract as extract_facts:
  facts: [the clause as a fact] when the label is "fact", [] for any other valid label,
         None when the output is rejected (not JSON, or not exactly {"label": <one of LABELS>}).
label_of(raw) -> the label, or None if the output is rejected.
"""
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from slmresearch.verify import quote_in

LABELS = ("fact", "opinion_or_hedge", "not_a_claim")


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: Literal["fact", "opinion_or_hedge", "not_a_claim"]


def parse(raw):
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not JSON: {e}"
    try:
        return Output.model_validate(data).label, None
    except ValidationError as e:
        return None, "schema: " + "; ".join(err["msg"] for err in e.errors()[:3])


def label_of(raw):
    return parse(raw)[0]


def check(raw, clause):
    label, error = parse(raw)
    if label is None:
        return None, error
    if label != "fact":
        return [], None
    # no claim rewriting this round: the clause is both the claim and the quote
    passed = quote_in(clause, clause)
    return [{"claim": clause, "quote": clause, "helps_with": "", "label": label,
             "passed": passed, "reason": None if passed else "quote not in chunk"}], None
