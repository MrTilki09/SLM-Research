# Extraction playground: notes

## How to run

```
python server.py                       # page at http://localhost:8765
.venv\Scripts\python.exe -m pytest     # tests, no Ollama needed
python run_samples.py [model]          # 3 sample pages through the real model, totals table
```

`server.py` and `run_samples.py` use only the standard library, so any Python 3.11+ works.
`.venv` exists only to hold `pytest` (`pip install -r requirements.txt`).

## Status on 2026-10-19

- **Ollama is not installed on this machine** (`ollama` not on PATH, nothing in the usual
  install folders, nothing on port 11434). So no real-model numbers yet.
- What was run: 28 pytest tests with a fake model client (all pass). The page was checked in a
  browser twice: once with Ollama down (shows "model call failed", every key fact missed,
  traps listed) and once with a fake client injected (highlighting, red failing fact,
  found/missed/extra, "quote NOT in text (invented)", saving one ticked fact to the vault).
- Planned model: `qwen2.5:3b` (Qwen2.5 3B Instruct; the Ollama tag is the instruct model).

## Layout

```
server.py              http.server: page + small JSON API
extract.py             chunker, quote finder, matcher, votes, pipeline, Ollama client, run log, vault
index.html             the page (plain HTML/CSS/JS)
run_samples.py         terminal table for the 3 sample pages
jobs/extract_facts/    job.yaml, prompt.md, schema.json, checks.py
tests/test_extract.py  pytest, fake model only
data/                  your test set (read-only; answer-key.md is never read)
settings.json          created on first save/run
runs/<date>/calls.jsonl, vault/inbox/   created when used
```

## Thinking mode (Qwen3-style models)

Before the first call to a model, the client asks Ollama `POST /api/show` for its
`capabilities`. If `"thinking"` is in the list, every `/api/chat` call sends `"think": false`
(top-level request field). Models without thinking (e.g. qwen2.5) don't get the field, since
some Ollama versions reject `think` for models that can't think. To check that it worked, look
at `raw_output` in the run log: it should hold plain JSON with no `<think>` text.

## Choices I made where the instructions were open

**Files and settings**
- `job.yaml` is written as JSON (JSON is valid YAML), so it parses with the standard library.
- Settings persist in `settings.json`. Every Run also saves the current settings.
- The model list comes from Ollama's `/api/tags` (the same data `ollama list` prints) instead
  of running the CLI.
- The run uses `prompt.md` as saved on disk; pressing Run saves the text area first, so
  the prompt in the run log is always the one in the file.
- Ollama is called at `127.0.0.1`, not `localhost` (avoids a slow IPv6 attempt on Windows).
  No `num_ctx` is set, so Ollama's default context applies. A very long "no chunking" text
  could be cut off silently. Not an issue for the ~120-word samples.
- The server uses HTTP/1.1 keep-alive. With the default HTTP/1.0 the browser saw random
  connection resets on this Windows machine.

**Chunking**
- Words = runs of non-whitespace. Each chunk is an exact slice of the original text (original
  spacing and line breaks kept), at most `chunk size` words; the next chunk starts
  `size - overlap` words later. Text at or under the chunk size is one chunk.
- The sample pages are 114 to 120 words. **With the default 250 words, "chunked" is one chunk
  and gives the same result as "no chunking".** `run_samples.py` therefore also runs a
  60/10 setting so that splitting actually happens.

**Checks**
- The whole output is rejected (0 facts for that call) if it isn't valid JSON or doesn't match
  `schema.json` (missing field, extra field, wrong type). Small stdlib schema checker in `checks.py`.
- Quote check: lowercase and collapse whitespace on both sides, then substring. Nothing else is
  normalised: curly vs straight quotes, dashes and dropped commas all count as changed text.
- Empty claim or empty quote fails.

**Answer-key compare**
- "Share at least 60% of the words" = share of the **key quote's** words (lowercased tokens,
  keeping things like `1,840`, `1.2-metre`, `vasquez-holm` whole) that appear in the produced
  quote. So a produced quote that copies a longer stretch still matches. One produced fact can
  match several key facts, and several produced facts can match one key fact.
- Only facts that **passed** the quote check can mark a key fact found. Every failing fact is
  listed as an extra (and will show "quote NOT in text").
- Extras are counted across all chunks without de-duplication. Overlapping chunks can produce
  the same fact twice, and both copies count.
- The answer-key compare only appears for a sample page with a gold file. The page name stays
  attached if you edit the loaded text; choose "(pasted text)" to drop it.

**Votes**
- With votes = N, each chunk is sent N times and a fact is kept if at least N//2+1 runs produced
  it (2 of 3). "Same fact" = the two quotes share ≥ threshold of the words of the longer quote.
  The first run's wording is kept. Voting happens before the quote check. At temperature 0, runs
  are usually identical, so votes only mean something with temperature > 0.
- Each vote is one model call and one log line (`vote` field added).

**Run log**
- Every call writes one line to `runs/<local date>/calls.jsonl` with the requested fields plus
  `vote` and `error`. Failed calls (Ollama down) are logged too, with empty `raw_output`.

**Vault**
- Note name = page file name without `.txt`, or `pasted-text` for pasted text.
- Names must be plain (letters, digits, `_ . -` and spaces, not starting with a dot) and
  resolve directly inside `vault/inbox/`, otherwise the save is refused.
- If the note already exists, only facts whose quote isn't already there are appended as new
  bullets; the original front-matter is kept (so a status you edited isn't overwritten).
- Only facts that passed the quote check get a checkbox. All start unticked.
