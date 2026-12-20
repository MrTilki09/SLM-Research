"""Code checks for extract_requirements (single-prompt baseline).

check(raw, text) -> (facts, error): facts = [{"quote", "type", "passed", "verbatim"}] or None when the output
is not valid JSON for the schema. Nothing is dropped: the baseline is scored on everything the model returned.
"verbatim" says whether the quote is found word for word in the document (spacing ignored).
"""
import json
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from slmresearch.verify import quote_in


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    quote: str
    type: Literal["obligation", "permission", "prohibition"]


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    requirements: List[Item]


def check(raw, text):
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not JSON: {e}"
    try:
        out = Output.model_validate(data)
    except ValidationError as e:
        return None, "schema: " + "; ".join(err["msg"] for err in e.errors()[:3])
    facts = [{"quote": r.quote.strip(), "type": r.type, "passed": True, "verbatim": bool(quote_in(text, r.quote))}
             for r in out.requirements if r.quote.strip()]
    return facts, None
