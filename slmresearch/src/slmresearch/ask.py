"""Ask mode: answer a question from the facts already in the vault, citing each one.

The project's usual pattern: code finds candidates, the model makes one small, checkable step, code checks it.

1. Facts (code): every live fact note - not rejected; a whole clause, or a fragment's checked claim (or,
   without a claim, its full sentence); page furniture skipped; identical texts kept once.
2. Search (code + embedding model), two ways at once:
   - meaning: nomic-embed-text with its retrieval prefixes ("search_query: " for the question,
     "search_document: " for facts, cached on disk), ranked by cosine similarity;
   - words: BM25 over word stems (rare words that the question shares with a fact count most);
   the two rankings are merged by reciprocal rank fusion (score = sum of 1 / (60 + rank)), and the top
   `top_k` facts go to the model. A short follow-up ("and when did it open?") is searched together with
   the previous question, so "it" still finds the right facts.
3. Answer (model, job answer_question): 1-4 short sentences from those numbered facts only, each citing
   the facts it uses, or "answerable": false.
4. Check (code, jobs/answer_question/checks.py): every sentence must follow from the facts it cites
   (numbers, meaning-changing words, at most one new word in six). Failing sentences are removed and shown.
   When every sentence fails, the model is asked once more with the reasons (first try kept in the log).
5. No direct answer (related_answer): one more call has the model name the question's subject and restate
   1-3 given facts about it (jobs/answer_question/related.md); same checks, plus the subject must be a word of
   the question and every cited fact must contain it. Shown as "partial": labelled as not a direct answer.
Nothing is written to the vault; each question is logged to runs/ask/<time>.json.
"""
import datetime as dt
import json
import math
import re
import time
from pathlib import Path

import numpy as np

from .jobs import REASONING_EFFORT, LMStudioClient, load_job
from .models import DEFAULT_LOAD
from .reqclf import Embedder
from .vaultgraph import LINK, read_note
from .vaultmatch import claim_of, is_junk, norm

QUERY_PREFIX, DOC_PREFIX = "search_query: ", "search_document: "
RRF_K = 60
STOP = {"the", "a", "an", "is", "are", "was", "were", "be", "been", "do", "does", "did", "of", "to", "in", "on",
        "at", "by", "for", "with", "and", "or", "it", "its", "this", "that", "these", "those", "what", "when",
        "where", "who", "whom", "which", "why", "how", "many", "much", "there", "they", "their", "has", "have",
        "had", "can", "could", "about", "tell", "me", "from", "as", "i", "you", "your", "my", "we", "our",
        "any", "some", "more", "most", "than", "then", "so", "if", "not", "no", "he", "she", "his", "her",
        # the question's frame, not its subject: "explain to me why I should travel there" matched every fact
        # with "should" or "explained" in it
        "should", "would", "will", "shall", "explain", "describe", "please", "give", "know", "need", "want",
        "us", "am", "really"}
FOLLOW_UP = re.compile(r"^\s*(?:and|but|also|what about|how about)\b|\b(?:it|its|they|them|their|he|she|his|her|this|that|these|those|there)\b",
                       re.I)
TOKEN = re.compile(r"[a-z0-9]+")
PREFIX_MIN = 5          # a query word this long also matches longer words starting with it (BM25.scores)
PREFIX_WEIGHT = 0.5
_EMBEDDERS = {}      # (host, root, prefix) -> Embedder: its disk cache is large, so it is read once per process


def embedder(config, prefix):
    key = (config.host, str(config.root), prefix)
    if key not in _EMBEDDERS:
        _EMBEDDERS[key] = Embedder(config.host, config.root, prefix=prefix)
    return _EMBEDDERS[key]


def stem(w):
    if w[:1].isdigit():
        return w
    for suffix in ("ing", "ed", "es", "s", "e"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3 and not (suffix == "s" and w.endswith("ss")):
            return w[: -len(suffix)]
    return w


def terms(text):
    return [stem(w) for w in TOKEN.findall(str(text).lower().replace("n't", " not")) if w not in STOP]


def load_facts(vault):
    """[{title, text, source}] - every live fact once, in the words the model will see."""
    out, seen = [], set()
    folder = vault.folder("facts")
    for p in sorted(folder.glob("*.md")) if folder.exists() else []:
        meta, body = read_note(p)
        if not meta or meta.get("status") == "rejected":
            continue
        if meta.get("fragment") is True and meta.get("claim"):
            text = str(meta["claim"])
        else:       # a whole clause, or a fragment without a claim: its sentence (the "> " line, bold removed)
            text = claim_of(meta, body)
        text = " ".join(text.replace("**", "").split())
        if len(text.split()) < 4 or is_junk(text) or norm(text) in seen:
            continue
        seen.add(norm(text))
        src = LINK.search(str(meta.get("source", "")))
        out.append({"title": p.stem, "text": text,
                    "source": (src.group(1) if src else "").removeprefix("Source - ")})
    return out


class BM25:
    def __init__(self, docs, k1=1.2, b=0.75):
        self.docs = [terms(d) for d in docs]
        self.k1, self.b = k1, b
        self.avg = (sum(map(len, self.docs)) / len(self.docs)) if self.docs else 1.0
        df = {}
        for d in self.docs:
            for t in set(d):
                df[t] = df.get(t, 0) + 1
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def scores(self, query):
        """BM25 over the query's stems. A query word of PREFIX_MIN or more letters also matches, at
        PREFIX_WEIGHT, a longer word that starts with it: "afyon" finds "Afyonkarahisar" (a place name
        built on another word), "bridge" finds "Bridgewater"."""
        q = set(terms(query))
        n = len(self.docs)
        longer = {t: {v for v in self.idf if v != t and v.startswith(t)}
                  for t in q if len(t) >= PREFIX_MIN and not t[:1].isdigit()}
        longer = {t: vs for t, vs in longer.items() if vs}
        prefix_idf = {}
        for t, vs in longer.items():
            df = sum(1 for x in self.docs if not vs.isdisjoint(x))
            prefix_idf[t] = math.log(1 + (n - df + 0.5) / (df + 0.5))
        out = []
        for d in self.docs:
            s = 0.0
            norm_len = self.k1 * (1 - self.b + self.b * len(d) / self.avg)
            for t in q:
                f = d.count(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + norm_len)
                elif t in longer:
                    f = sum(1 for v in d if v in longer[t])
                    if f:
                        s += PREFIX_WEIGHT * prefix_idf[t] * f * (self.k1 + 1) / (f + norm_len)
            out.append(s)
        return out


def search(facts, question, config, top_k=8, embed=None):
    """-> (top facts with "score", "by"; note). by = which search found it: meaning, words or both.
    embed: optional (doc_embedder, query_embedder) pair, for tests."""
    if not facts:
        return [], ""
    words = BM25([f["text"] for f in facts]).scores(question)
    note = ""
    try:
        embed_doc, embed_q = embed or (embedder(config, DOC_PREFIX), embedder(config, QUERY_PREFIX))
        D = np.asarray(embed_doc([f["text"] for f in facts]), dtype=np.float32)
        q = np.asarray(embed_q([question])[0], dtype=np.float32)
        D /= np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-9)
        q /= max(float(np.linalg.norm(q)), 1e-9)
        sims = (D @ q).tolist()
    except Exception as e:      # embedding model not loaded: keywords only
        sims, note = None, f"meaning search off ({type(e).__name__}): keywords only"
    score = [0.0] * len(facts)
    by = [set() for _ in facts]
    word_rank = [i for i in sorted(range(len(facts)), key=lambda i: -words[i]) if words[i] > 0]
    for r, i in enumerate(word_rank):
        score[i] += 1 / (RRF_K + r + 1)
        if r < top_k:
            by[i].add("words")
    if sims is not None:
        for r, i in enumerate(sorted(range(len(facts)), key=lambda i: -sims[i])):
            score[i] += 1 / (RRF_K + r + 1)
            if r < top_k:
                by[i].add("meaning")
    best = sorted(range(len(facts)), key=lambda i: -score[i])[:top_k]
    top = [{**facts[i], "score": round(score[i], 4), "similarity": round(sims[i], 3) if sims else None,
            "by": " + ".join(sorted(by[i])) or "rank"} for i in best]
    return top, note


STAMP = re.compile(r"\s+\d{4}-\d{2}-\d{2} \d{4}(?: \(\d+\))?$")


def source_label(source):
    """'Samuel Brown (Royal Navy officer) 2026-10-21 1510' -> 'Samuel Brown (Royal Navy officer)';
    a chat paste keeps its time ('pasted text 2026-12-16 1404'): two pastes are two documents."""
    name = STAMP.sub("", source or "")
    if name.lower() in ("pasted.txt", "") and source:
        return "pasted text " + source[len(name):].strip()
    return name or "unknown"


# "what is afyon?", "who was Brown?", "about Afyon", "Afyon?": the question names its own subject, so it is a
# new topic even with a single search word ("how tall?" and "what year?" do not name one)
NAMES_SUBJECT = re.compile(r"^\s*(?:(?:what|who)\s+(?:is|are|was|were)\s+|(?:what|who)['’]s\s+|(?:tell\s+me\s+)?about\s+)?"
                           r"(?:the\s+|a\s+|an\s+)?[\w'’-]+\s*\??\s*$", re.I)


def search_text(question, previous=None):
    """A short or pronoun follow-up ("and how busy is it?", "when?", "how tall?") is searched together with
    the previous question. A question that names its own subject ("what is afyon?") is not, even with only
    one search word."""
    if not previous:
        return question
    n = len(terms(question))
    if FOLLOW_UP.search(question) or n == 0 or (n == 1 and not NAMES_SUBJECT.match(question)):
        return f"{previous} {question}"
    return question


def same_word(a, b):
    """Two search words name the same thing: equal, or one starts the other ("afyon" / "afyonkarahisar")
    when the shorter has PREFIX_MIN letters or more."""
    short, long_ = sorted((a, b), key=len)
    return a == b or (len(short) >= PREFIX_MIN and long_.startswith(short))


def mentions(text, subject):
    """True when `text` contains a search word of `subject`."""
    words = terms(text)
    return any(same_word(s, w) for s in terms(subject) for w in words)


def related_answer(job, client, settings, block, numbers, question, query, texts):
    """Best effort when no fact answers the question. The model must name the question's subject and write
    1-3 sentences from the given facts about it (prompt jobs/answer_question/related.md): a small model told
    it may give no answer nearly always gives none. Code then keeps a sentence only when it passes the usual
    checks (check_answer), the subject is a word of the question (`query`, which holds the previous question
    for a follow-up), and every fact the sentence cites contains the subject. So "What is the capital of
    France?" is not answered from facts about Ottoman capitals. -> {raw, subject, sentences, removed, error}."""
    prompt = (job.folder / "related.md").read_text(encoding="utf-8")
    prompt = prompt.replace("{facts}", block).replace("{question}", question)
    item = {"type": "object", "additionalProperties": False, "required": ["text", "facts"],
            "properties": {"text": {"type": "string"},
                           "facts": {"type": "array", "minItems": 1, "maxItems": 4,
                                     "items": {"type": "integer", "enum": numbers}}}}
    schema = {"type": "object", "additionalProperties": False, "required": ["subject", "sentences"],
              "properties": {"subject": {"type": "string"},
                             "sentences": {"type": "array", "minItems": 1, "maxItems": 3, "items": item}}}
    raw = client.chat(settings["model"], prompt, schema, settings["temperature"])
    out = {"raw": raw, "subject": "", "sentences": [], "removed": [], "error": None}
    try:
        data = json.loads(raw)
        subject, sentences = str(data["subject"]).strip(), data["sentences"]
    except (json.JSONDecodeError, TypeError, KeyError) as e:
        out["error"] = f"not usable: {type(e).__name__}"
        return out
    out["subject"] = subject
    got = job.checks.check_answer(json.dumps({"answerable": True, "sentences": sentences}), texts)
    out.update(removed=got["removed"], error=got["error"])
    for sent in got["sentences"]:
        off = [n for n in sent["facts"] if not mentions(texts[n], subject)]
        if not terms(subject) or not mentions(query, subject):
            out["removed"].append({**sent, "why": f'subject "{subject}" is not named in the question'})
        elif off:
            out["removed"].append({**sent, "why": f'cites a fact that does not name "{subject}": '
                                   + ", ".join(map(str, off))})
        else:
            out["sentences"].append(sent)
    return out


def compose_answer(config, client, swap, question, query, numbered, block, texts):
    """Ask's optional final step (jobs/compose_answer): a bigger model (GLM 4.7 Flash, thinking off) puts the
    retrieved facts together into 1-5 sentences plus a "gap" line on what the notes do not say; code checks
    every sentence (check_compose). swap(model, load_args) makes that model the loaded one (models.use), or
    None to leave loading to the caller. -> the fields to merge into the answer."""
    job = load_job(config, "compose_answer")
    s = job.settings(config)
    swapped = swap(s["model"], job.meta.get("load") or []) if swap else ""
    if "reasoning_effort" in s:
        REASONING_EFFORT[s["model"]] = s["reasoning_effort"]
    schema = json.loads(json.dumps(job.schema))
    schema["properties"]["sentences"]["items"]["properties"]["facts"]["items"]["enum"] = list(numbered)
    ask_line = f"Question: {question}"
    if query != question:     # a follow-up: the model sees what "there" / "it" refers to
        ask_line = f"Previous question: {query[: -len(question)].strip()}\n" + ask_line
    prompt = job.prompt.replace("{facts}", block).replace("Question: {question}", ask_line)
    raw = client.chat(s["model"], prompt, schema, s["temperature"])
    got = job.checks.check_compose(raw, texts, query)     # a follow-up's words include the previous question
    return {"composed": True, "answer_model": s["model"], "swap": swapped, "raw": raw,
            **{k: got[k] for k in ("answerable", "gap", "sentences", "removed", "error")}}


def answer(vault, config, question, client=None, previous=None, top_k=8, log_dir=None, embed=None,
           compose=False, swap=None):
    """compose=True: the final step (compose_answer) writes the answer instead of answer_question; if it
    fails (model cannot load, LM Studio error), the usual answer is given and the reason is in "note"."""
    question = " ".join(str(question or "").split())
    if not question:
        raise ValueError("type a question")
    t0 = time.time()
    facts = load_facts(vault)
    query = search_text(question, previous)
    top, note = search(facts, query, config, top_k, embed)
    out = {"question": question, "searched_with": query if query != question else "", "facts_in_vault": len(facts),
           "facts": [], "answerable": False, "sentences": [], "removed": [], "error": None, "note": note,
           "raw": None, "seconds": 0}
    numbered = {n + 1: f for n, f in enumerate(top)}
    out["facts"] = [{"n": n, **f} for n, f in numbered.items()]
    block = "\n".join(f"[{n}] (from: {source_label(f['source'])}) {f['text']}" for n, f in numbered.items())
    texts = {n: f["text"] for n, f in numbered.items()}
    client = client or LMStudioClient(config.host)
    if top and compose:
        try:
            out.update(compose_answer(config, client, swap, question, query, numbered, block, texts))
        except Exception as e:     # no memory, LM Studio error, ...: fall back to the usual answer
            out["note"] = "; ".join(x for x in (out["note"], f"final step failed ({type(e).__name__}: {e}), "
                                                f"answered by {config.model}") if x)
            if swap:
                try:
                    out["swap"] = swap(config.model, list(DEFAULT_LOAD))
                except Exception as e2:
                    out["note"] += f"; could not reload {config.model}: {e2}"
            compose = False
    if top and not compose:
        job = load_job(config, "answer_question")
        s = job.settings(config)
        schema = json.loads(json.dumps(job.schema))
        schema["properties"]["sentences"]["items"]["properties"]["facts"]["items"]["enum"] = list(numbered)
        prompt = job.prompt.replace("{facts}", block).replace("{question}", question)
        raw = client.chat(s["model"], prompt, schema, s["temperature"])
        got = job.checks.check_answer(raw, texts)
        if got["removed"] and not got["sentences"]:     # every sentence failed: one more try, told why
            why = "; ".join(f'"{r["text"]}" ({r["why"]})' for r in got["removed"])
            retry = (prompt.rpartition("Answer:")[0] + f"Your last answer was rejected: {why}.\n"
                     "Answer again. Use only facts that are about exactly what the question asks, in their own "
                     "words. If no fact is, set answerable to false.\nAnswer:")
            raw2 = client.chat(s["model"], retry, schema, s["temperature"])
            got2 = job.checks.check_answer(raw2, texts)
            out["first_try"] = {"raw": raw, "removed": got["removed"]}
            raw, got = raw2, got2
        out.update(raw=raw, **{k: got[k] for k in ("answerable", "sentences", "removed", "error")})
        if not out["sentences"]:        # no direct answer: say what the facts about the subject DO say
            out["related"] = related_answer(job, client, s, block, list(numbered), question, query, texts)
            if out["related"]["sentences"]:
                out["sentences"] = out["related"]["sentences"]
                out["partial"] = True
    cited = {n for s in out["sentences"] for n in s["facts"]}
    for f in out["facts"]:
        f["cited"] = f["n"] in cited
    out["seconds"] = round(time.time() - t0, 1)
    if log_dir:
        folder = Path(log_dir)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{dt.datetime.now():%Y-%m-%dT%H-%M-%S-%f}.json").write_text(
            json.dumps({**out, "previous": previous, "model": out.get("answer_model") or config.model},
                       ensure_ascii=False, indent=1),
            encoding="utf-8")
    return out
