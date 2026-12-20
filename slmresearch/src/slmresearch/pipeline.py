"""clean -> chunk -> extract (votes) -> verify and merge. Shared by ingest and eval.

Jobs with `unit: clauses` (label_clauses) get one call per clause instead of per chunk:
code splits the page into clauses, the model labels each one, and the clauses labelled
"fact" become facts with quote = claim = the clause."""
from collections import Counter

from .chunker import chunk_text, requirement_units, split_clauses, split_sentences
from .cleaner import clean_page
from .jobs import call_job, parallel_map
from .verify import merge, vote


def units_for(page_text, job, config):
    if job.unit == "clauses":
        if config.label_unit == "hybrid":      # sentences, split only where they hold several requirements (M3)
            return [{"id": i, "text": u["text"], "sentence": u["sentence"], "words": len(u["text"].split()),
                     "start": u["start"], "end": u["end"], "sentence_id": u["sentence_id"]}
                    for i, u in enumerate(requirement_units(page_text, config.clause_appositives, config.clause_intros), 1)]
        if config.label_unit == "sentences":   # one label per whole sentence (requirements run M1)
            return [{"id": i, "text": page_text[a:b], "sentence": page_text[a:b], "words": len(page_text[a:b].split()),
                     "start": a, "end": b, "sentence_id": i}
                    for i, (a, b) in enumerate(split_sentences(page_text), 1)]
        return [{"id": i, "text": c["text"], "sentence": c["sentence"], "words": len(c["text"].split()),
                 "start": c["start"], "end": c["end"], "sentence_id": c["sentence_id"]}
                for i, c in enumerate(split_clauses(page_text, config.clause_appositives, config.clause_intros), 1)]
    return chunk_text(page_text, config.chunk_size, config.chunk_overlap, config.no_chunking,
                      config.chunk_mode, config.sentences_per_chunk, config.sentence_overlap)


def process_page(path, job, client, config, log, question="", run=1):
    return process_text(clean_page(path), job, client, config, log, question, run)


def process_text(page, job, client, config, log, question="", run=1):
    """page: {"source", "title", "text"} (what clean_page returns; Stage 2 builds it from a message)."""
    chunks = units_for(page["text"], job, config)
    calls, chunk_results, candidates, units = [], [], [], []
    # Requirements: a unit with shall / must / a legal-effect phrase (not a definition, not a lead-in) is kept by
    # rescue_strong whatever the model says, and its type comes from the cue rule, so its label call is skipped.
    pre = set()
    if job.name == "label_requirements" and getattr(config, "prelabel_strong", False):
        from .reqeval import DEFINITION, LEGAL_EFFECT, SHALL_MUST
        pre = {c["id"] for c in chunks if (SHALL_MUST.search(c["text"]) or LEGAL_EFFECT.search(c["text"]))
               and not DEFINITION.search(c["text"]) and not c["text"].rstrip().endswith(":")}

    def one(cv):
        chunk, v = cv
        if chunk["id"] in pre:
            raw = '{"label": "obligation"}'
            facts, error = job.checks.check(raw, chunk["text"])
            return {"facts": facts, "error": error, "raw": raw, "seconds": 0.0, "call_failed": False, "by_code": True}
        return call_job(job, chunk, question, client, config, log, page["source"], run, v + 1)
    tasks = [(chunk, v) for chunk in chunks for v in range(config.votes)]
    done = parallel_map(one, tasks, client, config.workers)
    for i, chunk in enumerate(chunks):
        outs = done[i * config.votes:(i + 1) * config.votes]
        calls += outs
        runs = [o["facts"] for o in outs]
        facts = (runs[0] or []) if config.votes == 1 else \
            vote(runs, config.dedupe_claim_threshold, config.votes // 2 + 1)
        candidates += [{**f, "chunk": chunk["id"]} for f in facts]
        chunk_results.append((chunk["id"], facts))
        if job.unit == "clauses":
            labels = [job.checks.label_of(o["raw"]) for o in outs if o["facts"] is not None]
            label = Counter(labels).most_common(1)[0][0] if labels else "error"
            units.append({"id": chunk["id"], "text": chunk["text"], "sentence": chunk["sentence"],
                          "label": label, "raw": [o["raw"] for o in outs],
                          "errors": [o["error"] for o in outs if o["error"]]})
    merged = merge(chunk_results, config.dedupe_claim_threshold)
    if job.name == "label_requirements":   # a requirement repeated in two places is two items (GUIDELINES)
        merged["facts"] = [c for c in candidates if c["passed"]]
        merged["duplicates_removed"] = 0
    result = {**page, "chunks": chunks, "calls": calls, "candidates": candidates, **merged}
    if job.unit == "clauses":
        result["units"] = units
        for f in result["facts"]:  # keep the source sentence with every kept clause
            f["sentence"] = next(c["sentence"] for c in chunks if c["id"] == f["chunk"])
        result["claim_calls"] = write_claims(result["facts"], client, config, log, page["source"], run) \
            if config.write_claims else []
    return result


def is_fragment(fact):
    """A kept clause that is not its whole sentence (so it may lack its subject)."""
    norm = lambda s: " ".join(s.split()).strip(" .;,").lower()
    return norm(fact["quote"]) != norm(fact.get("sentence", fact["quote"]))


def write_claims(facts, client, config, log, source="", run=1):
    """write_claims job on every kept fragment. A claim that passes the job's code check replaces
    the fact's claim (the quote stays the clause); otherwise the claim stays the clause and
    `claim_error` says why. When the answer only echoes the clause or takes its subject from
    another clause, the model is asked once more, told why and shown where the subject is
    (checks.subject_hint); the second answer goes through the same checks. Returns one record per
    fragment ("retried": a second call was made)."""
    import datetime as dt
    import time
    from .jobs import load_job
    job = load_job(config, "write_claims")
    s = job.settings(config)
    norm = lambda s: " ".join(s.split()).strip(" .;,").lower()

    def attempt(f, prompt, vote):
        """One model call + code check + log row. (raw, claim, error, failed, seconds)"""
        t0 = time.perf_counter()
        try:
            raw = client.chat(s["model"], prompt, job.schema, s["temperature"])
            claim, error = job.checks.check(raw, f["sentence"], f["quote"])
            failed = False
        except Exception as e:  # LM Studio down etc.
            raw, claim, error, failed = "", None, f"model call failed: {e}", True
        secs = round(time.perf_counter() - t0, 3)
        if getattr(client, "last_seconds", None) is not None:
            secs = client.last_seconds
        if claim and norm(claim) == norm(f["quote"]):
            claim = None                    # the model only echoed the clause: nothing gained
            error = "echo (same as the clause)"
        log.write({"timestamp": dt.datetime.now().isoformat(timespec="seconds"), "job": job.name,
                   "model": s["model"], "page": source, "run": run, "vote": vote, "chunk_id": f["chunk"],
                   "prompt": prompt, "raw_output": raw, "call_failed": failed, "parsed": claim is not None,
                   "error": error, "passed_checks": claim is not None, "facts": 1 if claim else 0,
                   "facts_passed": 1 if claim else 0, "connection_retries": 0, "seconds": secs})
        return raw, claim, error, failed, secs

    def one(f):
        prompt = job.render(f["quote"], "", f["sentence"])
        raw, claim, error, failed, secs = attempt(f, prompt, 1)
        retried = False
        hint = getattr(job.checks, "subject_hint", lambda *_: None)(f["sentence"], f["quote"])
        if not claim and not failed and hint and error and \
                (error.startswith("echo") or error.startswith("subject taken from another clause")):
            # one retry: say why the answer was rejected and where the clause's subject is
            why = ("it only repeated the clause; add who or what the clause is about" if error.startswith("echo")
                   else "it took the subject from the wrong part of the sentence")
            head, sep, _ = prompt.rpartition("Answer:")
            retry = (head if sep else prompt + "\n") + (
                f"Your last answer {raw.strip()} was rejected: {why}.\n"
                f"The clause is about the subject of this part of the sentence: \"{hint}\"\nAnswer:")
            raw2, claim2, error2, failed2, secs2 = attempt(f, retry, 2)
            retried, secs = True, round(secs + secs2, 3)
            if claim2 or not failed2:
                raw, claim, error, failed = raw2, claim2, error2, failed2
        if claim:
            f["claim"] = claim
            f["claim_written"] = True
        elif (error or "").startswith("echo"):
            f["claim_echo"] = True
        else:
            f["claim_error"] = error
        if retried:
            f["claim_retried"] = True
        return {"chunk": f["chunk"], "raw": raw, "claim": claim, "error": error,
                "call_failed": failed, "seconds": secs, "retried": retried}
    from .jobs import parallel_map
    return parallel_map(one, [f for f in facts if is_fragment(f)], client, config.workers)
