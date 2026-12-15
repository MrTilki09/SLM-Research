"""Code checks for label_requirements, run after every model call.

check(raw, unit) -> (facts, error), same contract as label_clauses:
  facts: [the unit as a requirement with "type"] when the label is obligation / permission / prohibition,
         [] for any other valid label, None when the output is rejected.
label_of(raw) -> the label, or None if the output is rejected.
"""
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from slmresearch.verify import quote_in

LABELS = ("obligation", "permission", "prohibition", "information", "opinion_or_hedge", "not_a_claim")
KEEP = ("obligation", "permission", "prohibition")


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: Literal["obligation", "permission", "prohibition", "information", "opinion_or_hedge", "not_a_claim"]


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


def keep(label, unit):
    """A requirement label is kept, except for a lead-in that only introduces a list ("The Receiving Party
    shall:"): by the annotation rules the list items are the requirements, not the lead-in."""
    return label in KEEP and not unit.rstrip().endswith(":")


def check(raw, unit):
    label, error = parse(raw)
    if label is None:
        return None, error
    if not keep(label, unit):
        return [], None
    passed = quote_in(unit, unit)
    return [{"claim": unit, "quote": unit, "helps_with": "", "label": label, "type": label,
             "passed": passed, "reason": None if passed else "quote not in chunk"}], None
