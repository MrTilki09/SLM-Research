"""Code checks for answer_question (called by slmresearch.ask).

check_answer(raw, facts) -> {"answerable", "sentences", "removed", "error"}
  facts: {number: fact text} - the numbered facts the model was given.
  - the answer must be exactly {"answerable": bool, "sentences": [{"text", "facts": [numbers]}]};
  - every sentence must cite at least one of the given fact numbers;
  - every number in a sentence must be in the facts it cites ("about 5,000 cars" when the fact says 4,000);
  - "not", "no", "never", "may", "could", "said" ... in a sentence must be in a cited fact (an added "not"
    turns a fact around; an added "may" or "said" changes how sure it is);
  - at most one word in six may be new (not in the cited facts in any form), so the model can join two
    facts into one sentence but cannot bring in outside knowledge. Words from the question do not count
    as known: "Is the gym deadly?" cannot make "deadly" appear in an answer.
A sentence that fails is removed (with the reason); the others stay. No sentences left = not answered.
"""
import json
import re

GLUE = {"the", "a", "an", "is", "are", "was", "were", "has", "have", "had", "it", "its", "they", "them",
        "their", "this", "that", "these", "those", "and", "or", "of", "to", "in", "on", "at", "by", "for",
        "with", "from", "as", "be", "been", "also", "which", "who", "whom", "whose", "there", "both", "each",
        "while", "but", "so", "than", "then", "he", "she", "his", "her", "we", "our", "you", "your", "one"}
KEEP = {"said", "say", "says", "announced", "reported", "reportedly", "according", "claimed", "claims",
        "believed", "believes", "estimated", "expected", "planned", "plans", "proposed", "rumoured", "rumored",
        "allegedly", "would", "could", "may", "might", "should", "must", "probably", "possibly", "likely",
        "not", "no", "never", "nor", "without", "about", "approximately", "around", "nearly", "almost",
        "roughly", "only", "all", "every", "always", "none"}
QUOTES = str.maketrans({c: '"' for c in "'‘’“”"})
WORD = re.compile(r"[a-z0-9]+(?:[.,'\-][a-z0-9]+)*")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
NEW_WORDS_PER = 6        # one new word allowed per six content words


def words(text):
    return WORD.findall(str(text).translate(QUOTES).lower().replace("n't", " not"))


def stem(w):
    """Word form without its ending: "opened" / "opens" / "open" match."""
    if w[:1].isdigit():
        return w
    for suffix in ("ing", "ed", "es", "s", "e"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3 and not (suffix == "s" and w.endswith("ss")):
            return w[: -len(suffix)]
    return w


def numbers(text):
    return {n.replace(",", "") for n in NUMBER.findall(str(text))}


def sentence_problem(text, cited):
    """Why this sentence does not follow from the cited fact texts, or None."""
    if not text.strip():
        return "empty sentence"
    source = " ".join(cited)
    extra = numbers(text) - numbers(source)
    if extra:
        return "number not in the cited facts: " + ", ".join(sorted(extra))
    src_words = set(words(source))
    src_stems = {stem(w) for w in src_words}
    sent = words(text)
    added = sorted({w for w in sent if w in KEEP and w not in src_words})
    if added:
        return "adds a word that changes the meaning: " + ", ".join(added)
    content = [w for w in sent if w not in GLUE and not w[:1].isdigit()]
    new = sorted({w for w in content if w not in src_words and stem(w) not in src_stems})
    if len(new) > len(content) // NEW_WORDS_PER:
        return "words not in the cited facts: " + ", ".join(new)
    return None


def check_answer(raw, facts):
    out = {"answerable": False, "sentences": [], "removed": [], "error": None}
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        out["error"] = f"not JSON: {e}"
        return out
    if (not isinstance(data, dict) or set(data) != {"answerable", "sentences"}
            or not isinstance(data["answerable"], bool) or not isinstance(data["sentences"], list)):
        out["error"] = 'schema: expected exactly {"answerable": true/false, "sentences": [...]}'
        return out
    for s in data["sentences"]:
        if not isinstance(s, dict) or not isinstance(s.get("text"), str) or not isinstance(s.get("facts"), list):
            out["removed"].append({"text": str(s), "facts": [], "why": "not a {text, facts} item"})
            continue
        text = " ".join(s["text"].split())
        nums = list(dict.fromkeys(n for n in s["facts"] if isinstance(n, int) and n in facts))
        if not nums:
            out["removed"].append({"text": text, "facts": s["facts"], "why": "cites no given fact"})
            continue
        why = sentence_problem(text, [facts[n] for n in nums])
        if why:
            out["removed"].append({"text": text, "facts": nums, "why": why})
        else:
            out["sentences"].append({"text": text, "facts": nums})
    out["answerable"] = bool(data["answerable"] and out["sentences"])
    return out


def check(raw, unit):   # pipeline contract (unused: this job is called through slmresearch.ask)
    got = check_answer(raw, {1: unit})
    return ([] if not got["error"] else None), got["error"]
