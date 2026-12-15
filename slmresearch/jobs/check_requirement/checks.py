"""Code checks for check_requirement.

check(raw, unit) -> (facts, error): [the unit] when the answer is "binding", [] when "not_binding",
None when the output is rejected (not exactly {"answer": "binding" | "not_binding"}).
"""
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

ANSWERS = ("binding", "not_binding")


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    answer: Literal["binding", "not_binding"]


def parse(raw):
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not JSON: {e}"
    try:
        return Output.model_validate(data).answer, None
    except ValidationError as e:
        return None, "schema: " + "; ".join(err["msg"] for err in e.errors()[:3])


def label_of(raw):
    return parse(raw)[0]


def check(raw, unit):
    answer, error = parse(raw)
    if answer is None:
        return None, error
    if answer != "binding":
        return [], None
    return [{"claim": unit, "quote": unit, "helps_with": "", "passed": True, "reason": None}], None
