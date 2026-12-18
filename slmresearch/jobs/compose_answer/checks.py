"""Code checks for compose_answer (called by slmresearch.ask when the final step is on).

check_compose(raw, facts, question) -> {"answerable", "gap", "sentences", "removed", "error"}
  facts: {number: fact text} - the numbered facts the model was given.
  The model may rephrase and combine facts (unlike answer_question, there is no limit on new words), so the
  checks look for what would change or add a fact:
  - the answer must be exactly {"gap": str, "sentences": [{"text", "facts": [numbers]}]};
  - every sentence must cite at least one given fact; citation marks the model writes into the text
    ("... adults [4,5,6].") are removed first;
  - every number in a sentence must be in the facts it cites;
  - "not", "no", "never", "all", "only" ... in a sentence must be in a cited fact (they turn a fact around or
    widen it);
  - a name (a capitalised word inside the sentence) must be in the cited facts or the question;
  - a long technical word (TERM_LETTERS letters or more) must be in the given facts or the question
    ("Cr and PCr" written out as "phosphocreatine" is outside knowledge);
  - the gap line is dropped when it has a number the question does not, or names things that a given fact
    does cover (GAP_COVERED or more words not in the question: "the notes do not mention ... conditions like
    fibromyalgia" while fact 6 is about fibromyalgia).
A sentence that fails is removed (with the reason); the others stay.
"""
import json
import re

FLIP = {"not", "no", "never", "nor", "without", "none", "always", "all", "every", "only"}
GENERIC = {"the", "a", "an", "is", "are", "was", "were", "be", "do", "does", "did", "not", "no", "of", "to", "in",
           "on", "at", "by", "for", "with", "and", "or", "it", "its", "this", "that", "these", "those", "there",
           "notes", "note", "facts", "fact", "mention", "mentions", "say", "says", "said", "give", "gives", "state",
           "states", "describe", "describes", "include", "includes", "information", "about", "whether", "how",
           "what", "which", "who", "when", "where", "why", "any", "other", "specific", "details", "detail",
           "such", "as", "like", "their", "they", "them", "has", "have", "had", "if", "than", "more"}
WORD = re.compile(r"[a-z0-9]+(?:[.,'\-][a-z0-9]+)*")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
CITE_MARK = re.compile(r"\s*\[\d+(?:\s*[,–-]\s*\d+)*\]")
NAME = re.compile(r"(?<!^)(?<![.!?:]\s)(?<![\"“(]\s)\b[A-Z][A-Za-z’'-]+")
TERM_LETTERS = 12
GAP_COVERED = 2     # words a gap line may share with the facts (not with the question): "the town" alone is fine
PREFIX_MIN = 5


def words(text):
    return WORD.findall(str(text).translate(str.maketrans({c: "'" for c in "’‘"})).lower().replace("n't", " not"))


def numbers(text):
    return {n.replace(",", "") for n in NUMBER.findall(str(text))}


def stem(w):
    if w[:1].isdigit():
        return w
    for suffix in ("ing", "ed", "es", "s", "e"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3 and not (suffix == "s" and w.endswith("ss")):
            return w[: -len(suffix)]
    return w


def known(word, pool):
    """`word` is in `pool` (a set of words) as itself, in another form, or as the start of a longer name."""
    if word in pool or stem(word) in {stem(p) for p in pool}:
        return True
    return any(len(s) >= PREFIX_MIN and l.startswith(s) for p in pool for s, l in [sorted((word, p), key=len)])


def sentence_problem(text, cited, all_facts, question):
    """Why this sentence changes or adds to its cited facts, or None."""
    if not text.strip():
        return "empty sentence"
    src = " ".join(cited)
    extra = numbers(text) - numbers(src)
    if extra:
        return "number not in the cited facts: " + ", ".join(sorted(extra))
    src_words = set(words(src))
    added = sorted(w for w in set(words(text)) if w in FLIP and w not in src_words)
    if added:
        return "adds a word that turns a fact around: " + ", ".join(added)
    near = src_words | set(words(question))
    names = sorted({n for n in NAME.findall(text) if not all(known(w, near) for w in words(n))})
    if names:
        return "name not in the cited facts: " + ", ".join(names)
    pool = set(words(" ".join(all_facts) + " " + question))
    terms = sorted({w for w in words(text) if len(w) >= TERM_LETTERS and w.isalpha() and not known(w, pool)})
    if terms:
        return "term not in the facts: " + ", ".join(terms)
    return None


def gap_problem(gap, facts, question):
    if not gap:
        return None
    extra = numbers(gap) - numbers(question)
    if extra:
        return "number not in the question: " + ", ".join(sorted(extra))
    asked = set(words(question))
    covered = set(words(" ".join(facts)))
    said = sorted({w for w in words(gap) if w not in GENERIC and len(w) > 3 and not known(w, asked)
                   and known(w, covered)})
    if len(said) >= GAP_COVERED:
        return "says the notes lack something a given fact covers: " + ", ".join(said)
    return None


def check_compose(raw, facts, question):
    out = {"answerable": False, "gap": "", "sentences": [], "removed": [], "error": None}
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        out["error"] = f"not JSON: {e}"
        return out
    if (not isinstance(data, dict) or set(data) != {"gap", "sentences"} or not isinstance(data["gap"], str)
            or not isinstance(data["sentences"], list)):
        out["error"] = 'schema: expected exactly {"gap": "...", "sentences": [...]}'
        return out
    for s in data["sentences"]:
        if not isinstance(s, dict) or not isinstance(s.get("text"), str) or not isinstance(s.get("facts"), list):
            out["removed"].append({"text": str(s), "facts": [], "why": "not a {text, facts} item"})
            continue
        text = " ".join(CITE_MARK.sub("", s["text"]).split())
        nums = list(dict.fromkeys(n for n in s["facts"] if isinstance(n, int) and n in facts))
        why = (sentence_problem(text, [facts[n] for n in nums], list(facts.values()), question)
               if nums else "cites no given fact")
        if why:
            out["removed"].append({"text": text, "facts": nums or s["facts"], "why": why})
        else:
            out["sentences"].append({"text": text, "facts": nums})
    gap = " ".join(data["gap"].split())
    why = gap_problem(gap, list(facts.values()), question)
    if why:
        out["removed"].append({"text": gap, "facts": [], "why": "gap line: " + why})
    else:
        out["gap"] = gap
    out["answerable"] = bool(out["sentences"])
    return out


def check(raw, unit):   # pipeline contract (unused: this job is called through slmresearch.ask)
    return check_compose(raw, unit.get("facts", {}), unit.get("question", ""))
