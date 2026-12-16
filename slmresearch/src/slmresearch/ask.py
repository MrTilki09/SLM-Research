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
Nothing is written to the vault; each question is logged to runs/ask/<time>.json.
"""
import datetime as dt
import json
import math
import re
import time
from pathlib import Path

import numpy as np

from .jobs import LMStudioClient, load_job
from .reqclf import Embedder
from .vaultgraph import LINK, read_note
from .vaultmatch import claim_of, is_junk, norm

QUERY_PREFIX, DOC_PREFIX = "search_query: ", "search_document: "
RRF_K = 60
STOP = {"the", "a", "an", "is", "are", "was", "were", "be", "been", "do", "does", "did", "of", "to", "in", "on",
        "at", "by", "for", "with", "and", "or", "it", "its", "this", "that", "these", "those", "what", "when",
        "where", "who", "whom", "which", "why", "how", "many", "much", "there", "they", "their", "has", "have",
        "had", "can", "could", "about", "tell", "me", "from", "as", "i", "you", "your", "my", "we", "our",
        "any", "some", "more", "most", "than", "then", "so", "if", "not", "no", "he", "she", "his", "her"}
FOLLOW_UP = re.compile(r"^\s*(?:and|but|also|what about|how about)\b|\b(?:it|its|they|them|their|he|she|his|her|this|that|these|those|there)\b",
                       re.I)
TOKEN = re.compile(r"[a-z0-9]+")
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
        q = set(terms(query))
        out = []
        for d in self.docs:
            s = 0.0
            for t in q:
                f = d.count(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avg))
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


def search_text(question, previous=None):
    """A short or pronoun follow-up is searched together with the previous question."""
    if previous and (FOLLOW_UP.search(question) or len(terms(question)) <= 1):
        return f"{previous} {question}"
    return question


def answer(vault, config, question, client=None, previous=None, top_k=8, log_dir=None, embed=None):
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
    if top:
        job = load_job(config, "answer_question")
        s = job.settings(config)
        schema = json.loads(json.dumps(job.schema))
        schema["properties"]["sentences"]["items"]["properties"]["facts"]["items"]["enum"] = list(numbered)
        block = "\n".join(f"[{n}] (from: {source_label(f['source'])}) {f['text']}" for n, f in numbered.items())
        prompt = job.prompt.replace("{facts}", block).replace("{question}", question)
        client = client or LMStudioClient(config.host)
        texts = {n: f["text"] for n, f in numbered.items()}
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
    cited = {n for s in out["sentences"] for n in s["facts"]}
    for f in out["facts"]:
        f["cited"] = f["n"] in cited
    out["seconds"] = round(time.time() - t0, 1)
    if log_dir:
        folder = Path(log_dir)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{dt.datetime.now():%Y-%m-%dT%H-%M-%S-%f}.json").write_text(
            json.dumps({**out, "previous": previous, "model": config.model}, ensure_ascii=False, indent=1),
            encoding="utf-8")
    return out
