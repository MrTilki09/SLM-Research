# Phase 1 project setup prompt: "ingest" pipeline for a local small model

Paste everything below the line into your coding assistant (Claude Code, Codex, etc.) in an empty folder.

---

You are setting up a small, readable Python project called `slmresearch`. It tests one narrow idea: a small local language model (a ~3B Qwen Instruct model served by Ollama) can turn a web page into checked facts and save them as Obsidian notes, if the work is split into small steps and code verifies everything it can.

## Scope: Phase 1 only

Build this pipeline and nothing else:

1. **Clean** a saved page into plain text (code).
2. **Chunk** the text into small pieces (code).
3. **Extract facts** from each chunk (the only model call).
4. **Verify and merge** (code): drop any fact whose quote is not word for word in the chunk, remove duplicates.
5. **Write** the surviving facts to an Obsidian vault staging folder (code).

Do NOT build yet: web search, answering questions, a decision loop, memory or approval flows, WhatsApp, a web UI, or any agent framework (no LangChain, LlamaIndex, etc.). If something is unclear, choose the simplest option and record the choice in `NOTES.md`.

## Constraints

- Python 3.11+. Dependencies: the `ollama` Python client, `pydantic`, `pyyaml`, `pytest`, and one well-known HTML-to-text library (keep it behind a small function so it can be swapped).
- Everything runs locally. No network calls except to the local Ollama server.
- Pages come from saved files in `data/pages/` (plain text or HTML), not live downloads, so test runs are repeatable.
- The model name, Ollama host, temperature, chunk size and vote count live in `config.yaml`. Default temperature is 0. The model is the Qwen Instruct model I already run in Ollama; leave the name as a placeholder I can set.
- Every model call is logged as one line of JSON in `runs/<timestamp>/calls.jsonl`: job name, chunk id, full prompt, raw output, whether it parsed, whether it passed checks, seconds.

## Layout

```
slmresearch/
  config.yaml
  NOTES.md
  data/
    pages/            saved source pages (I will add them)
    gold/             one JSON file per page, hand-labelled facts (format below)
  jobs/
    extract_facts/
      job.yaml        name, inputs, output schema file, model settings
      prompt.md       instruction text with {chunk} and {question} slots
      schema.json     JSON schema for the output
      checks.py       code checks run after the model call
  src/slmresearch/
    cleaner.py        page file -> plain text
    chunker.py        text -> chunks (paragraph-aware, size from config, small overlap)
    jobs.py           loads a job folder and runs it against Ollama
    verify.py         quote check, dedupe, merge
    vault.py          writes Obsidian notes
    cli.py            command line entry points
    evaluate.py       scores extract_facts against data/gold
  tests/
  runs/               created at run time
  vault/              the Obsidian vault staging area (created at run time)
```

## The extract_facts job

Input: one chunk of text and an optional question the page is being read for.

Output (enforced with a JSON schema passed to Ollama's `format` parameter; also say "return as JSON" in the prompt):

```json
{"facts": [
  {"claim": "short statement in plain words",
   "quote": "exact words copied from the chunk",
   "helps_with": "what question this answers, or empty"}
]}
```

Prompt rules to write into `prompt.md`:

- Return only facts stated in the chunk. Do not add outside knowledge.
- The quote must be copied exactly from the chunk.
- If the chunk has no facts relevant to the question, return an empty list.
- No summary, no opinions, no extra fields.

`checks.py` must reject: output that does not match the schema, a quote that does not appear in the chunk (compare after normalising whitespace and case), and an empty claim.

## Verify and merge

- Drop failed facts and count them (this count is a key metric).
- Remove duplicates across chunks (same normalised quote, or very similar claims).
- Config option `votes` (default 1): when set to 3, run each chunk three times and keep a fact only if at least two runs produced it.

## Vault output

Write to `vault/inbox/`, one Markdown note per source page, with this shape:

```
---
source: <file name or url>
extracted_at: <ISO time>
status: unreviewed
---
# <page title or file name>

- claim text
  - quote: "exact words"
  - chunk: <id>
```

Facts stay `status: unreviewed` until I approve them by hand. Never write into any other vault folder.

## Command line

```
python -m slmresearch ingest data/pages/example.txt --question "optional question"
python -m slmresearch eval extract_facts          # scores all pages that have a gold file
python -m slmresearch eval extract_facts --runs 3 # repeat to measure run-to-run agreement
```

## Gold file format (data/gold/<page name>.json)

```json
{"page": "example.txt",
 "facts": [{"claim": "...", "quote": "exact words from the page"}]}
```

## Evaluation to implement

For each page with a gold file, report:

- **Schema validity rate**: share of model outputs that parsed and matched the schema.
- **Grounded rate**: share of produced facts whose quote is in the chunk (needs no gold file).
- **Recall**: share of gold facts matched by a produced fact. A match means the quotes overlap by at least a configurable fraction of words (default 0.6).
- **Unsupported rate**: produced facts that match no gold fact AND whose quote is not in the page.
- **Run agreement** (with `--runs 3`): share of facts that appear in every run.
- **Seconds per chunk** and total model calls.

Write a Markdown report to `runs/<timestamp>/report.md` and print a compact table. Support two switches so I can compare setups: `--no-chunking` (whole page in one call) and `--votes 3`.

## Tests (pytest)

- Chunker keeps all text and respects the size limit.
- Quote check passes for exact quotes and fails for altered ones.
- Dedupe merges repeated facts.
- Vault writer produces the exact note shape above.
- A fake model client returns canned outputs so the pipeline can be tested without Ollama.

## Done when

- `ingest` runs end to end on 3 sample pages and writes notes to `vault/inbox/`.
- `eval extract_facts` prints the metrics table for pages with gold files.
- Every model call appears in `calls.jsonl`.
- `pytest` passes without Ollama running.
- `NOTES.md` lists every choice you made where the instructions were open.
