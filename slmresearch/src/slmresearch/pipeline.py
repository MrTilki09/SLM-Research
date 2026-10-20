"""clean -> chunk -> extract (votes) -> verify and merge. Shared by ingest and eval.

Jobs with `unit: clauses` (label_clauses) get one call per clause instead of per chunk:
code splits the page into clauses, the model labels each one, and the clauses labelled
"fact" become facts with quote = claim = the clause."""
from collections import Counter

from .chunker import chunk_text, split_clauses
from .cleaner import clean_page
from .jobs import call_job
from .verify import merge, vote


def units_for(page_text, job, config):
    if job.unit == "clauses":
        return [{"id": i, "text": c["text"], "sentence": c["sentence"], "words": len(c["text"].split()),
                 "start": c["start"], "end": c["end"], "sentence_id": c["sentence_id"]}
                for i, c in enumerate(split_clauses(page_text), 1)]
    return chunk_text(page_text, config.chunk_size, config.chunk_overlap, config.no_chunking,
                      config.chunk_mode, config.sentences_per_chunk, config.sentence_overlap)


def process_page(path, job, client, config, log, question="", run=1):
    page = clean_page(path)
    chunks = units_for(page["text"], job, config)
    calls, chunk_results, candidates, units = [], [], [], []
    for chunk in chunks:
        outs = [call_job(job, chunk, question, client, config, log, page["source"], run, v + 1)
                for v in range(config.votes)]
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
    result = {**page, "chunks": chunks, "calls": calls, "candidates": candidates, **merged}
    if job.unit == "clauses":
        result["units"] = units
        for f in result["facts"]:  # keep the source sentence with every kept clause
            f["sentence"] = next(c["sentence"] for c in chunks if c["id"] == f["chunk"])
    return result
