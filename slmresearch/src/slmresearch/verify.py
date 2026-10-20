"""Quote check helpers, votes, dedupe and merge. All plain code, no model."""
import re
import string

# Scorer mode. "new" (round 2): straight/curly/single/double quotation marks count as the
# same character, and punctuation stuck to the ends of words is ignored. "old" (round 1):
# only case and whitespace are ignored. Set once per command (cli --scorer).
MODE = "new"

QUOTE_MARKS = "'\"‘’‚‛“”„‟´`"
_UNIFY = str.maketrans({c: '"' for c in QUOTE_MARKS})
_EDGE = string.punctuation + QUOTE_MARKS + "–—…"


def unify_quotes(text):
    return text.translate(_UNIFY)


def normalise(text):
    """Lowercase, single spaces. Used for dedupe (same quote) in both modes."""
    return re.sub(r"\s+", " ", text).strip().lower()


def match_text(text):
    """What the quote check compares, per MODE."""
    if MODE == "old":
        return normalise(text)
    tokens = (t.strip(_EDGE) for t in unify_quotes(text).lower().split())
    return " ".join(t for t in tokens if t)


def quote_in(text, quote):
    """Word-for-word check (see match_text for what is ignored)."""
    q = match_text(quote)
    return bool(q) and q in match_text(text)


def words(text):
    """Lowercase word tokens; keeps 1,840 / 1.2-metre / vasquez-holm whole. In "new" mode
    quotation marks are unified first, so it's / it’s give the same tokens."""
    if MODE != "old":
        text = unify_quotes(text)
    return set(re.findall(r"[a-z0-9]+(?:[.,'\-][a-z0-9]+)*", text.lower()))


def gold_overlap(gold_quote, produced_quote):
    """Share of the gold quote's words that also appear in the produced quote."""
    g = words(gold_quote)
    return len(g & words(produced_quote)) / len(g) if g else 0.0


def similarity(a, b):
    """Word overlap measured against the longer text."""
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return float(normalise(a) == normalise(b))
    return len(wa & wb) / max(len(wa), len(wb))


def same_fact(a, b, claim_threshold):
    """Duplicates: same normalised quote, or very similar claims."""
    return (normalise(a["quote"]) == normalise(b["quote"])
            or similarity(a["claim"], b["claim"]) >= claim_threshold)


def vote(runs, claim_threshold, min_votes):
    """runs: one fact list per call (None for a rejected output).
    Keeps a fact (first-seen wording) when at least min_votes runs produced it."""
    kept = []
    for facts in runs:
        for fact in facts or []:
            if any(same_fact(fact, k, claim_threshold) for k in kept):
                continue
            n = sum(1 for other in runs if other and any(same_fact(fact, o, claim_threshold) for o in other))
            if n >= min_votes:
                kept.append(fact)
    return kept


def dedupe(facts, claim_threshold):
    """Keeps the first copy of each fact. Returns (kept, number removed)."""
    kept = []
    for f in facts:
        if not any(same_fact(f, k, claim_threshold) for k in kept):
            kept.append(f)
    return kept, len(facts) - len(kept)


def merge(chunk_results, claim_threshold):
    """chunk_results: [(chunk_id, facts)] with facts already checked.
    Drops failed facts (counted), then dedupes across chunks."""
    passed, failed = [], []
    for chunk_id, facts in chunk_results:
        for f in facts:
            (passed if f["passed"] else failed).append({**f, "chunk": chunk_id})
    kept, dupes = dedupe(passed, claim_threshold)
    return {"facts": kept, "failed": failed, "duplicates_removed": dupes}
