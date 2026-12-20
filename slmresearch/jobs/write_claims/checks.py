"""Code checks for write_claims, run after every model call.

check(raw, sentence, clause) -> (claim, error)
  claim: the checked claim text, or None when the output is rejected.
  error: why it was rejected, else None.

A claim is accepted only when it is grounded in its parent sentence:
- the output is exactly {"claim": "<non-empty text>"};
- every word of the claim (lowercase, quote marks unified, punctuation at word ends ignored)
  appears in the sentence, or another form of it ("transform" for "transforming", see stem),
  except a few glue words a rewrite may need (GLUE);
- every number in the claim appears in the sentence;
- the claim keeps most of the clause: at least half of the clause's words that are not glue
  words appear in the claim (so it cannot drift to another part of the sentence);
- every number in the clause is still in the claim (a dropped date or amount changes the fact);
- every attribution, modality or negation word in the clause (KEEP) is still in the claim, so
  "an announcement had said the plant would open" cannot become "the plant would open", and
  "not" cannot disappear;
- words the claim adds from outside its clause (the subject it fills in) come from the nearest clause
  chain before it, with no "while" / "but" / "so" / ";" ... (BOUNDARY) in between, so "and reduces
  stress" cannot take the subject of an earlier clause (see borrowed_too_far).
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
# a word that starts a clause with a new subject ("..., while consistent movement improves ...", "so your body
# burns ...", ";"). Not when the next word is an -ing / -ed form ("while boosting your mood" keeps the subject)
# or, for "since", a number ("since 1990").
BOUNDARY = re.compile(r"\b(?:while|whereas|but|because|although|though|so|which|who|when|if|unless|yet)\b"
                      r"(?!\s+[a-z]+(?:ing|ed)\b)|\bsince\b(?!\s+\d)|;")
# words a rewrite may take from anywhere without naming a subject ("reduces your stress")
PRONOUNS = {"your", "you", "our", "we", "my", "i", "his", "her", "him", "he", "she", "them", "us", "me"}


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    claim: str


def words(text):
    return WORD.findall(text.translate(QUOTES).lower())


def stem(w):
    """Word form without its ending, so "transforming" / "transforms" / "transform" and "reduces" /
    "reducing" / "reduce" match. Numbers and short words stay as they are."""
    if w[:1].isdigit():
        return w
    for suffix in ("ing", "ed", "es", "s", "e"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3 and not (suffix == "s" and w.endswith("ss")):
            return w[:-len(suffix)]
    return w


def known(w, exact, stems):
    """A claim word is grounded when the sentence has it, or another form of it. Attribution,
    modality and negation words (KEEP) must be there exactly ("notes" does not let in "not")."""
    return w in exact or (w not in KEEP and stem(w) in stems)


def problem(claim, sentence, clause):
    if not claim.strip():
        return "empty claim"
    sent = set(words(sentence))
    sent_stems = {stem(w) for w in sent}
    new = [w for w in words(claim) if not known(w, sent, sent_stems) and w not in GLUE]
    if new:
        return "words not in sentence: " + ", ".join(sorted(set(new))[:5])
    nums = set(NUMBER.findall(claim)) - set(NUMBER.findall(sentence))
    if nums:
        return "numbers not in sentence: " + ", ".join(sorted(nums))
    have = set(words(claim))
    have_stems = {stem(w) for w in have}
    core = [w for w in words(clause) if w not in GLUE]
    if core and sum(known(w, have, have_stems) for w in core) / len(core) < 0.5:
        return "claim drops most of the clause"
    lost = set(NUMBER.findall(clause)) - set(NUMBER.findall(claim))
    if lost:
        return "numbers dropped: " + ", ".join(sorted(lost))
    lost = {w for w in words(clause) if w in KEEP} - have
    if lost:
        return "attribution or modality dropped: " + ", ".join(sorted(lost))
    far = borrowed_too_far(claim, sentence, clause)
    if far:
        return "subject taken from another clause: " + far
    return None


def borrowed_too_far(claim, sentence, clause):
    """The words a claim adds from outside its clause (usually the subject) must come from the
    nearest clause chain before it. In "strength training raises your metabolic rate, while
    consistent movement improves sleep, sharpens focus, and reduces stress", the clause "and
    reduces stress" may borrow "consistent movement", but not "strength training": a "while"
    (BOUNDARY) that starts a new subject lies between them. Returns the far words, or None."""
    low = sentence.translate(QUOTES).lower()
    at = low.find(clause.translate(QUOTES).lower().strip(" .;,"))
    if at <= 0:
        return None
    in_clause = {stem(w) for w in words(clause)}
    borrowed = {stem(w): w for w in words(claim) if w not in GLUE and w not in PRONOUNS and stem(w) not in in_clause}
    starts = []
    for s, w in borrowed.items():
        spots = [m.start() for m in WORD.finditer(low[:at]) if stem(m.group()) == s]
        if spots:
            starts.append((spots[-1], w))     # the nearest use before the clause
    if not starts:
        return None
    first = min(p for p, _ in starts)
    b = BOUNDARY.search(low, first)
    if b and b.start() < at:
        return ", ".join(sorted(w for p, w in starts if p < b.start())[:5])
    return None


def subject_hint(sentence, clause):
    """The part of the sentence whose subject the clause shares: from the last BOUNDARY word
    ("while", "whereas", "but", ";", ...) before the clause up to the clause, or from the sentence
    start. "..., whereas anti-lock braking systems modulate hydraulic pressure to prevent wheel
    lockup and maintain steering control." -> "whereas anti-lock braking systems modulate hydraulic
    pressure to prevent wheel lockup". None when the clause starts the sentence."""
    low = sentence.translate(QUOTES).lower()
    at = low.find(clause.translate(QUOTES).lower().strip(" .;,"))
    if at <= 0:
        return None
    marks = [m.start() for m in BOUNDARY.finditer(low[:at])]
    hint = sentence[marks[-1] if marks else 0:at].strip(" ,;")
    return hint or None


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
