# Claude Code start prompt: extraction playground (Phase 1)

How to use:

1. Make an empty folder, e.g. `slmresearch/`.
2. Copy the `test-data/` folder (passages, gold files, answer key) into it as `data/` (see "Test data" below).
3. Open Claude Code in that folder and paste everything under the line.

---

You are helping me build a small local tool to test one idea. Read this whole message, then start with the "First steps" section. Don't build anything else.

## The idea (why this exists)

I'm researching how to make small local language models (about 3B parameters, Qwen Instruct, served by Ollama) do useful work by splitting the job into small steps and letting code check everything it can. The first step I want to test is **fact extraction**: I paste some text, the small model pulls out facts, code checks every fact against the text, and I compare the result with a hand-written answer key. If this step is unreliable, nothing built on top of it will work, so I want to measure it before building more.

Later phases (not now): searching the web, answering questions, a decision loop, memory, WhatsApp. Do not build any of those.

## What to build: one page that controls everything

A single local web page. I open it in a browser, paste text, press a button, and see what the model extracted.

**Tech choices (keep it boring):**

- Python 3.11+, standard library only for the server (`http.server`) and for calling Ollama (`urllib` against `http://localhost:11434/api/chat`). The only extra package is `pytest`. No web frameworks, no agent frameworks (no LangChain, LlamaIndex, etc.), no npm, no build step.
- One Python file for the server plus one HTML file (plain HTML, CSS and JS, no libraries). If you think splitting the Python into two or three small modules makes it more readable, do it, but keep the total small.
- Everything runs on my machine. The only network call is to the local Ollama server.

**The page has these parts:**

1. **Input box**: paste text. A dropdown to load a sample page from `data/pages/`. An optional "question" field (what the text is being read for; may be empty).
2. **Settings panel** (values saved to `config.yaml`-style JSON so they persist; defaults in brackets):
   - model name (detect from `ollama list` and show a dropdown)
   - temperature [0]
   - chunk size in words [250], chunk overlap [30], and a "no chunking, send whole text" checkbox
   - votes [1] (if 3: run each chunk three times and keep a fact only if at least two runs produced it)
   - the instruction prompt, shown in an editable text area (loaded from `jobs/extract_facts/prompt.md`, and a "save prompt" button)
3. **Run button** and a results area showing, for each chunk: the chunk text, the raw model output, seconds taken, whether it parsed as valid JSON, and the extracted facts.
4. **Verification, done by code and shown clearly**: each fact has a claim and a quote. The quote must appear word for word in the chunk (compare after normalising whitespace and case). Facts that fail are shown in red with the reason and counted separately. Passing facts have their quote highlighted inside the chunk text.
5. **Answer-key compare** (this is the important part): if the loaded page has a gold file in `data/gold/`, show a second panel that, for each real fact in the key, says **found** or **missed**, and lists every produced fact that matched nothing in the key as **extra** (and whether its quote is actually in the text, which separates "invented" from "true but not in my key"). Matching rule: a produced fact matches a gold fact when their quotes share at least 60% of the words (the threshold is a setting). Show the gold file's `traps` notes under the results as plain text, so I can judge by eye whether the model fell for them. Do not try to detect traps automatically.
6. **Totals strip** at the top of the results: facts produced, passing the quote check, failing, found / missed vs key (recall), extra, total seconds.
7. **Save to vault**: a checkbox next to each passing fact (all unchecked by default) and a "save checked facts" button. Saving writes to `vault/inbox/<page-name>.md` only, in this exact shape, and creates the folder if needed:

   ```
   ---
   source: <file name or "pasted text">
   extracted_at: <ISO time>
   status: unreviewed
   ---
   # <file name or "pasted text">

   - claim text
     - quote: "exact words"
     - chunk: <id>
   ```

   Never write anywhere else in the vault. Nothing is saved without me ticking it.
8. **Run history**: every model call is appended as one JSON line to `runs/<date>/calls.jsonl` with: timestamp, model, settings, chunk id, full prompt, raw output, parsed ok, number of facts passing, seconds. I want to be able to replay what happened.

## The extraction job

Keep each job in its own folder so I can add more later:

```
jobs/extract_facts/
  job.yaml      name, description, which schema file, default settings
  prompt.md     the instruction text with {chunk} and {question} slots
  schema.json   JSON schema for the output
  checks.py     code checks run after the model call
```

Output the model must produce (enforced by passing `schema.json` to Ollama's `format` parameter, and also write "return only JSON" in the prompt):

```json
{"facts": [
  {"claim": "short statement in plain words",
   "quote": "exact words copied from the chunk"}
]}
```

Write `prompt.md` with these rules, in short plain sentences a 3B model can follow:

- Only facts stated in the text. No outside knowledge.
- The quote must be copied exactly from the text, word for word.
- Skip opinions, guesses, rumours, and words like "could", "may", "reportedly" (a statement that something is only rumoured or possible is not a fact about the thing itself).
- If there are no facts, return an empty list.
- No summary, no extra fields.
- Include 1 short example (use made-up content that is not in my test data).

`checks.py` rejects: output that doesn't match the schema, an empty claim, a quote that isn't in the chunk.

For Qwen3-style models that have a "thinking" mode, turn thinking off for this job (use the Ollama option for it); the point is a fast, direct answer. Write down in `NOTES.md` how you did it.

## Test data

I'm copying in a test set that I wrote. Layout:

```
data/pages/01-halden-ridge-observatory.txt
data/pages/02-kestrel-falls-oat-plant.txt
data/pages/03-tessa-4-pressure-sensor.txt
data/gold/<same name>.json
data/answer-key.md        (for me only; the app must NOT read or display this file)
```

Gold file format:

```json
{"page": "01-halden-ridge-observatory.txt",
 "facts":  [{"claim": "...", "quote": "exact words from the page"}],
 "traps":  [{"type": "opinion", "note": "what should NOT be extracted and why"}]}
```

All content is invented, on purpose, so the model can't answer from memory. 30 real facts across 3 pages. Treat `data/` as read-only: never edit these files.

## Tests

Write pytest tests that run **without Ollama**, using a fake model client that returns canned outputs:

- Chunker keeps all the text, respects the size limit, and respects the overlap.
- Quote check passes exact quotes and fails altered ones (including a different case or extra spaces: those should pass; a changed word should fail).
- The 60% word-overlap matcher: a known good pair matches, an unrelated pair doesn't.
- Vote logic: a fact in 2 of 3 runs is kept, a fact in 1 of 3 is dropped.
- Vault writer produces exactly the note shape above and refuses any path outside `vault/inbox/`.
- Pipeline test: fake model returns one good fact, one invented fact, and one malformed output; the totals strip numbers come out right.

## First steps (do these in order)

1. Run `ollama list` and `ollama --version`. Tell me which models I have. Pick the Qwen Instruct model of about 3B if there is one; if not, tell me which model you'd use and the pull command, and wait for my OK before downloading anything.
2. Give me a short plan: the file layout, and anything in this message you'd change or that is unclear. Ask at most 3 questions. If nothing blocks you, just proceed.
3. Build it. Choose the simplest option whenever instructions are open, and write every such choice in `NOTES.md`.
4. Run the tests. Then run the three sample pages through the real model once (temperature 0, no chunking, then chunked) and print the totals for each as a table in the terminal, so I can see the first numbers without opening the page. Do NOT tune the prompt to make the numbers look better yet. First numbers come from the first prompt.
5. Tell me how to start it (one command) and where the page is.

## Don't

- Don't add features not listed here (no web search, no answering, no UI frameworks, no database).
- Don't read or show `data/answer-key.md`.
- Don't change the test data to make a score look better.
- Don't claim something works unless you ran it. If you couldn't run the real model for any reason, say so clearly and show what was tested with the fake model only.

## Done when

- One command starts the page; I can paste text and see facts with their quote check.
- Loading a sample page shows the compare panel (found / missed / extra) and the totals strip.
- Saving ticked facts writes a correct note into `vault/inbox/`.
- Every model call is in `runs/<date>/calls.jsonl`.
- `pytest` passes with Ollama stopped.
- `NOTES.md` lists every choice you made where the instructions were open, plus how to run everything.
- You've shown me the first real-model numbers for the 3 sample pages, with an honest one-paragraph read of what went wrong (missed facts, invented facts, traps fallen for, speed).
