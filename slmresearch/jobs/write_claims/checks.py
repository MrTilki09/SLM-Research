"""Code checks for write_claims, run after every model call.

check(raw, sentence, clause) -> (claim, error)
  claim: the checked claim text, or None when the output is rejected.
  error: why it was rejected, else None.

A claim is accepted only when it is grounded in its parent sentence:
- the output is exactly {"claim": "<non-empty text>"};
- every word of the claim (lowercase, quote marks unified, punctuation at word ends ignored)
  appears in the sentence, except a few glue words a rewrite may need (GLUE);
- every number in the claim appears in the sentence;
- the claim keeps most of the clause: at least half of the clause's words that are not glue
  words appear in the claim (so it cannot drift to another part of the sentence);
- every number in the clause is still in the claim (a dropped date or amount changes the fact);
- every attribution, modality or negation word in the clause (KEEP) is still in the claim, so
  "an announcement had said the plant would open" cannot become "the plant would open", and
  "not" cannot disappear.
"""
import json
import re

from pydantic import BaseModel, ConfigDict, ValidationError

GLUE = {"the", "a", "an", "is", "are", "was", "were", "has", "have", "had", "it", "its", "they",
        "their", "this", "that", "these", "those", "and", "of", "to", "in", "on", "at", "by", "for",
        "with", "be", "been", "also", "which", "who", "whom", "whose", "there"}
QUOTES = str.maketrans({c: '"' for c in "'‘’“”"})
WORD = re.compile(r"[a-z0-9]+(?:[.,'\-][a-z0-9]+)*")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
KEEP = {"said", "say", "says", "saying", "announced", "announcement", "reported", "reportedly", "report",
        "according", "claimed", "claims", "believed", "believes", "estimated", "expected", "planned", "plans",
        "proposed", "rumoured", "rumored", "allegedly", "would", "could", "may", "might", "should", "probably",
        "possibly", "likely", "not", "no", "never", "nor", "without", "about", "approximately", "around",
        "nearly", "almost", "roughly", "up"}


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    claim: str


def words(text):
    return WORD.findall(text.translate(QUOTES).lower())


def problem(claim, sentence, clause):
    if not claim.strip():
        return "empty claim"
    sent = set(words(sentence))
    new = [w for w in words(claim) if w not in sent and w not in GLUE]
    if new:
        return "words not in sentence: " + ", ".join(sorted(set(new))[:5])
    nums = set(NUMBER.findall(claim)) - set(NUMBER.findall(sentence))
    if nums:
        return "numbers not in sentence: " + ", ".join(sorted(nums))
    have = set(words(claim))
    core = [w for w in words(clause) if w not in GLUE]
    if core and sum(w in have for w in core) / len(core) < 0.5:
        return "claim drops most of the clause"
    lost = set(NUMBER.findall(clause)) - set(NUMBER.findall(claim))
    if lost:
        return "numbers dropped: " + ", ".join(sorted(lost))
    lost = {w for w in words(clause) if w in KEEP} - have
    if lost:
        return "attribution or modality dropped: " + ", ".join(sorted(lost))
    return None


def check(raw, sentence, clause):
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"not JSON: {e}"
    try:
        claim = Output.model_validate(data).claim.strip()
    except ValidationError as e:
        return None, "schema: " + "; ".join(err["msg"] for err in e.errors()[:3])
    reason = problem(claim, sentence, clause)
    return (None, reason) if reason else (claim, None)
