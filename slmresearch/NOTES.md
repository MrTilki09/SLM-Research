# slmresearch: Phase 1 notes

Built from `phase1-project-setup-prompt.md` (ingest pipeline, command line, no web UI).

## How to run

From this folder (Windows; on macOS/Linux use `.venv/bin/python`):

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -e .
```

Start LM Studio's local server with the model loaded (`config.yaml` has
`model: qwen2.5-3b-instruct`, `host: http://127.0.0.1:1234/v1`), then:

```
.venv\Scripts\python.exe -m slmresearch ingest data/pages/01-halden-ridge-observatory.txt --question "optional"
.venv\Scripts\python.exe -m slmresearch ingest data/pages/*.txt
.venv\Scripts\python.exe -m slmresearch eval extract_facts
.venv\Scripts\python.exe -m slmresearch eval extract_facts --runs 3
.venv\Scripts\python.exe -m slmresearch eval extract_facts --no-chunking
.venv\Scripts\python.exe -m slmresearch eval extract_facts --votes 3
.venv\Scripts\python.exe -m pytest
```

**Local page** (settings panel, run eval, read reports, open past runs):

```
.venv\Scripts\python.exe -m slmresearch serve
```

Then open http://127.0.0.1:8765 (`--port N` to change it).

`ingest` and `eval` both accept `--no-chunking`, `--votes N`, `--model NAME`,
`--chunk-size N`, `--chunk-overlap N`, `--chunk-mode words|sentences` and
`--sentences-per-chunk N` (these override `config.yaml` for one command).
`eval` also takes `--replay runs/<ts>/calls.jsonl` (re-score saved outputs, no model; pass the
same chunk flags as the original run) and `--scorer old|new`. To build one table from several runs:

```
.venv\Scripts\python.exe -m slmresearch compare "A=runs/<ts>=whole page" "B=runs/<ts>=words 60/10" --out round2-comparison.md
```

## Status on 2026-10-20

- Runs against **LM Studio** (not Ollama), with `qwen2.5-3b-instruct` loaded. See "LM Studio"
  below for what changed from the spec and why.
- 42 pytest tests pass without LM Studio (fake model client, plus a stand-in HTTP server for the
  LM Studio client).
- Real-model runs done: `ingest` on the 3 sample pages (notes in `vault/inbox/`), and `eval` with
  defaults, `--no-chunking`, `--votes 3` and `--runs 3`. First numbers are at the end of this file.
- The eval runs `runs/2026-10-20T00-21-*` and `00-22-23` were made **before** the engine-hiccup
  retry was added, so server errors there are counted as invalid outputs. Ignore them. The clean
  runs are `00-24-43`, `00-25-10`, `00-26-01`, `00-27-01`.

## LM Studio (changed from the spec)

The spec says Ollama and the `ollama` Python client. You host models in LM Studio, so:
- `jobs.LMStudioClient` calls LM Studio's OpenAI-compatible server (`POST /v1/chat/completions`)
  using only the standard library (`http.client`); the `ollama` package is no longer a dependency.
- The output schema is enforced with `response_format: {"type": "json_schema", "json_schema":
  {"name": "output", "strict": true, "schema": <schema.json>}}`, LM Studio's equivalent of
  Ollama's `format`. Checked on a real call: the output is valid JSON matching the schema.
- `config.yaml`: `host:` replaces `ollama_host:`; `model:` is the id LM Studio lists
  (`GET /v1/models` or `lms ls`).
- **Thinking mode:** the `think` option was removed. `qwen2.5-3b-instruct` has no thinking mode,
  and LM Studio has no single request flag for it. If you test a Qwen3-style model (e.g. your
  `qwen3.5-2b`), turning thinking off needs to be worked out and checked first.

**Connection problems on this machine** (worth fixing outside this project):
- About a third of *new* local TCP connections to `127.0.0.1` get reset (`WinError 10054`). It
  happens with the sandbox off too, and to LM Studio's port as well as Python's own test servers.
  A *reused* keep-alive connection was fine: 40/40 and 60/60 in tests. So the client keeps one
  connection open and reconnects/retries (up to 5 tries) only if it drops.
- LM Studio itself sometimes answers `HTTP 400 {"error":"Engine protocol predict request failed:
  fetch failed"}` (after ~19 s) or `{"error":"terminated"}`. These look like the same local-connection
  drops inside LM Studio (its server talks to its engine process). The client retries these two
  errors. Each retry is counted in `connection_retries` in `calls.jsonl`.
- Any call that still fails is counted in a separate **errors** column and left out of schema
  validity, so a server problem is never scored as a bad model answer.
- The only security software reported is Windows Defender. I didn't dig further.

## Layout

```
config.yaml, pyproject.toml, requirements.txt, NOTES.md
data/pages, data/gold            your test set (read-only; data/answer-key.md is never read)
jobs/extract_facts/              job.yaml, prompt.md, schema.json, checks.py
src/slmresearch/
  config.py      loads and validates config.yaml (pydantic)        [added]
  cleaner.py     page file -> plain text
  chunker.py     text -> chunks
  jobs.py        job folder loader, Ollama client, run log
  pipeline.py    clean -> chunk -> extract -> verify/merge         [added: shared by ingest and eval]
  verify.py      quote check / text matching, votes, dedupe, merge
  vault.py       Obsidian notes
  evaluate.py    metrics, table, report.md + report.json
  compare.py     one table from several runs' report.json            [added in round 2]
  cli.py, __main__.py
tests/test_pipeline.py
runs/<timestamp>/calls.jsonl (+ report.md for eval), vault/inbox/   created at run time
old-playground/                  the earlier single-page web tool (see below)
```

## Choices I made where the instructions were open

**Project**
- `src/` layout installed in editable mode (`pip install -e .`), so `python -m slmresearch`
  works from the project folder. `config.yaml` is read from the current folder (or
  `--config PATH`), and that folder is the project root for `data/`, `jobs/`, `runs/`, `vault/`.
- I added two small modules to the given layout: `config.py` and `pipeline.py`.
- Pydantic is used for `config.yaml` validation and for the output check in `checks.py`
  (strict: wrong types and extra fields are rejected). `schema.json` is the hand-written schema
  passed to Ollama's `format`, and a test checks that both list the same fields.
- HTML library: BeautifulSoup with Python's built-in parser, only inside `cleaner.html_to_text()`.
  It drops `head/script/style/nav/header/footer/aside/form` and turns block tags into
  paragraphs. Title = `<title>`, or the file name for `.txt` pages. Cleaning a `.txt` file only
  collapses repeated spaces and blank lines.
- `job.yaml` holds `model_settings`; anything in it overrides `config.yaml` for that job.
  Right now that is only `temperature: 0`.
- The host is `127.0.0.1`, not `localhost` (which is slow on Windows). The context length is
  whatever the model was loaded with in LM Studio, so a very long `--no-chunking` page could be
  cut off silently.

**Prompt and schema**
- `helps_with` is required in the schema (structured output is more reliable with every field
  required); the prompt tells the model to leave it `""` when there is no question.
- I kept the "no opinions" rule and added one plain line about skipping things that only
  "could" or "may" happen, because the sample pages contain such traps. There is one short
  example with made-up content.

**Chunking**
- Words are runs of non-whitespace; a paragraph is separated by a blank line. A chunk is an
  exact slice of the cleaned text with at most `chunk_size` words. If a paragraph break falls
  inside the window (after the overlap), the chunk ends there. A paragraph longer than the
  window is cut by words. Each next chunk starts with the last `chunk_overlap` words of the
  previous one.
- The sample pages are 114 to 120 words. **With the default 250 they are one chunk each, so
  chunked and `--no-chunking` give the same result.** Try `chunk_size: 60` to see splitting.

**Checks, votes, dedupe**
- Quote check = substring after lowercasing and collapsing whitespace. Nothing else is
  normalised (curly quotes, dashes, a dropped comma all count as changed text).
- The whole output is rejected if it isn't JSON or doesn't match the schema; the call still
  counts in the validity rate.
- Duplicates = same normalised quote, OR claims sharing ≥ `dedupe_claim_threshold` (0.8) of the
  words of the longer claim. The first copy is kept (earliest chunk).
- Votes: N calls per chunk, keep a fact that at least N//2+1 calls produced (2 of 3), "same
  fact" as for dedupe. Voting happens before the quote check. At temperature 0 runs are
  usually identical, so votes and `--runs` mostly matter with temperature > 0.

**Metrics** (`eval`)
- *Produced* = facts from valid outputs after voting, before checks.
- *Schema validity* = valid outputs / model calls.
- *Grounded rate* = produced facts whose quote is in the chunk / produced.
- *Recall* = gold facts matched by a kept fact (passed checks, deduped) / gold facts. Match =
  share of the **gold quote's** words found in the produced quote ≥ `match_threshold` (0.6).
  One produced fact can match several gold facts.
- *Unsupported rate* = produced facts that match no gold fact (same rule) and whose quote is
  not in the page / produced.
- **Known limit:** word overlap can't tell numbers apart. "It employs 40 staff" shares 3 of 4
  words with gold "It employs 23 staff", so it counts as matching, and is not "unsupported"
  even though it's invented. It can't raise recall, though, because it fails the quote check.
  There is a test that pins this behaviour down.
- *Run agreement* (`--runs N`) = distinct kept facts across runs that appear in every run /
  all distinct kept facts. Shown as `-` when no facts were kept.
- *Seconds per chunk* = call seconds / (calls / votes), so it includes all votes for a chunk
  **and any retry waits** (see LM Studio above). Per-call `seconds` and `connection_retries` are in
  `calls.jsonl` if you want pure model time.
- *Errors* = calls that got no model output (server/connection failure after retries). They are
  left out of schema validity.
- In the table, counts are per run (averaged over runs) and rates are over all runs.
- The gold files' `traps` notes are copied into `report.md` for checking by eye. They are not
  scored.
- `eval` processes every page in `data/pages/` that has `data/gold/<same stem>.json`.

**Run log**
- One folder per command: `runs/<YYYY-MM-DDTHH-MM-SS>/calls.jsonl`. Each line: timestamp, job,
  model, page, run, vote, chunk_id, prompt, raw_output, call_failed, parsed, error, passed_checks
  (output valid and every fact passed), facts, facts_passed, connection_retries, seconds. Failed
  calls are logged too.

**Vault**
- One note per page: `vault/inbox/<page file stem>.md`. Only the file stem is used, so a path
  can never point outside `vault/inbox/`; odd names (leading dot, characters outside
  letters/digits/`_ . -`/space) are refused.
- If the note exists, only facts whose quote isn't already in it are appended; the front matter
  is left as is, so a `status` you changed by hand is kept.
- If no facts survive for a page, no note is written.

## old-playground/

Before you pointed me at this prompt I had built the other spec (`claude-code-start-prompt.md`):
a single local web page with an answer-key compare panel. This spec says no web UI, so I moved
those files into `old-playground/` instead of deleting them. That folder isn't maintained, and its
paths and job files no longer line up with the project. Delete it if you don't want it.

## First real-model numbers (2026-10-20, qwen2.5-3b-instruct in LM Studio, temperature 0, first prompt, no tuning)

| setup | errors | valid | produced | grounded | failed | found | recall | unsupported |
|---|---|---|---|---|---|---|---|---|
| default (chunk 250/30, votes 1) | 0 | 1.0 | 6 | 0.833 | 1 | 7/30 | 0.233 | 0.0 |
| `--no-chunking` | 0 | 1.0 | 6 | 0.833 | 1 | 7/30 | 0.233 | 0.0 |
| `--votes 3` | 0 | 1.0 | 6 | 0.833 | 1 | 7/30 | 0.233 | 0.0 |
| `--runs 3` (agreement 1.0 on every page) | 0 | 1.0 | 6 per run | 0.833 | 1 | 7/30 | 0.233 | 0.0 |

Per page: Halden 2/11, Kestrel 1/7, Tessa-4 4/12. All four setups are identical. That's expected:
at temperature 0 the answers are deterministic, and every page is one chunk at the default size.
Model time is 0.8 to 2.6 s per page when no retry happened.

What went wrong:
- **Missed facts are the main problem.** The model stops after 1 to 3 facts per page, and recall
  is 23%. Each page has 7 to 12 facts.
- **Invented facts: none.** No fact was unsupported, and no quote was made up outright. The one
  failed check was a stitched quote: "The Halden Ridge Observatory was founded in 1931..." where the
  text says "It was founded in 1931...". So the claim was right, but the quote wasn't copied word for word.
- **Traps:** none fallen for in these runs: no opinion, rumour or "could" statement was extracted.
  With so few facts produced, that's weak evidence.
- **Quotes are often whole sentences.** This is why one Tessa-4 quote matched two gold facts.
- **`helps_with` is filled with an invented question** even when no question is given, which
  copies the prompt's example. It isn't scored, but it's noise in the notes' source data.
- **Speed:** fine for the model itself. The slow calls are all LM Studio/loopback hiccups and
  their retries (see "LM Studio").
## Chunk size comparison (2026-10-20, same model and prompt, temperature 0, votes 1)

| chunk size / overlap | chunks | produced | grounded | failed | found | recall | unsupported | s/chunk | run |
|---|---|---|---|---|---|---|---|---|---|
| 250 / 30 (baseline, = whole page) | 3 | 6 | 0.833 | 1 | 7/30 | **0.233** | 0.0 | — * | `00-24-43` |
| 60 / 10 | 10 | 15 | 0.933 | 1 | 12/30 | **0.400** | 0.067 | 0.96 | `01-22-31` |
| 40 / 10 | 12 | 11 | 0.909 | 1 | 10/30 | **0.333** | 0.091 | 0.67 | `01-22-42` |

\* The baseline's s/chunk is inflated by LM Studio retries. Model time was 0.8 to 2.6 s per page.

Per page recall: Halden 2/11 -> 2/11 -> 4/11; Kestrel 1/7 -> 3/7 -> 2/7; Tessa-4 4/12 -> 7/12 -> 4/12.

What this shows:
- **Smaller chunks raise recall:** the model makes about 1 to 3 facts per call regardless of chunk
  size, so more calls produce more facts. 60 words was best overall (23% -> 40%). 40 words was
  better for Halden but worse for the other two, so going smaller isn't automatically better.
- **Recall is still low:** even at 60 words, 18 of 30 facts are missed. The Halden page stays at
  2/11 at 60 words. Its telescope/staff/January sentences are never picked.
- **The only "unsupported" fact isn't invented.** It's the Kestrel trap, phrased acceptably as
  "Tom Bellweather called the project 'a gamble nobody asked for'" (the fact that he *said* it).
  But the model changed the page's double quotes to single quotes, probably to avoid escaping `"`
  in JSON, so the quote check (correctly) rejects it as not word for word. No facts were made up,
  and no rumour or "could" statement was extracted.
- Duplicates removed across overlapping chunks: 0 at both sizes.
- The 60/10 split at Halden makes a short chunk 2 (17 words, 10 of them overlap). This comes from
  the "end at a paragraph break" rule and is worth knowing when reading per-chunk results.
## Round 2 (2026-10-20): honest scoring + sentence-aware chunking

Done from `claude-code-round2-prompt.md`. Prompt, schema and model settings were **not** touched.
`data/` was refreshed from `test-data/` (6 pages; gold files gained `split` and trap `quote`).
Held-out pages (04-06) are reported but nothing was changed because of them.

The page settings panel was built afterwards, at your request. See "Local page" below.

### Scorer choices
- **Text matching** (quote check *and* word-overlap matcher, one shared function,
  `verify.match_text`): these quotation marks all count as the same character:
  `' " ‘ ’ ‚ ‛ “ ” „ ‟ ´` and the backtick. Punctuation stuck to the start or end of a word
  is stripped: ASCII punctuation, the quote marks, en/em dash, ellipsis. A token that is only
  punctuation (e.g. a lone `-`) disappears. Case and whitespace are ignored as before. Inside a
  word nothing changes (`1,840`, `1.2-metre`, `vasquez-holm`). Side effect: `telescope installed`
  now matches `telescope,\ninstalled` (the comma was end-of-word punctuation). The test was updated
  to say so.
- `--scorer old` restores round-1 matching exactly. Replaying the step-0 baselines with it
  reproduced every step-0 number, which checks that the replay is faithful.
- **Trapped** = a *produced* fact (after votes, before checks, so it includes facts that fail the
  quote check) whose quote covers ≥ 60% of a trap quote's words **and** covers no key fact at
  ≥ 60%. A trapped fact whose quote isn't in the page also counts as unsupported.
- **Useful rate** = produced facts that cover ≥ 1 key fact / produced. This uses produced facts
  (literal reading of the prompt), so a fact that fails the quote check can still be "useful". Recall
  still only counts kept facts.
- **Merged** ("1 fact -> N key facts") is listed for *kept* facts, the ones that count toward recall.
- **Subtotals**: by gold `split`, in the order dev, heldout, then any other split name; a gold
  file without `split` counts as dev. ALL = every page.
- `report.json` is written next to `report.md` (same numbers, machine-readable, for `compare`).
- **Replay** (`eval --replay`): the saved prompt is the lookup key, so the chunk settings must
  match the original run. A prompt not in the log is a call error, so a mismatch shows up and
  isn't silently scored. Seconds are taken from the original log.
- **Bug fixed:** two commands started in the same second wrote into the same `runs/` folder (one
  report overwrote the other). Now the second gets `-2`, `-3`, ... It affected only my replay folders,
  not any numbers.

### Sentence chunking rules (`chunk_mode: sentences`)
- A sentence ends at `.`, `!` or `?`, plus any closing quotes or brackets right after it, when
  followed by whitespace and then a capital letter or an opening quote/bracket (`" ' “ ‘ (`).
- No split after these words (compared lowercase): e.g, i.e, mr, mrs, ms, dr, prof, st, jr, sr,
  vs, etc, no, approx, inc, ltd, co, fig, cf, al, or after a single letter (initials like `J.`).
  So a real sentence ending in "etc." followed by a capital is *not* split. Known limit.
- A `.` not followed by whitespace never ends a sentence, so decimals (`3.20`, `0.25`) and
  `1.2-metre` are safe. A blank line always ends a sentence (headings with no full stop).
- Packing (`sentences_per_chunk: 0`): add whole sentences while the chunk stays ≤ `chunk_size`
  words; a sentence longer than that is a chunk on its own.
- `sentences_per_chunk: N` (N ≥ 1): exactly N sentences per chunk (the last may have fewer).
  `chunk_size` is ignored then.
- `sentence_overlap` (default 0): the next chunk starts with the last N sentences of the previous
  one, but always moves forward at least one sentence. It's only in `config.yaml`, with no CLI flag.
- Every chunk is an exact slice of the cleaned text, from the start of its first sentence to the end
  of its last.
- `chunk_overlap` (words) is ignored in sentences mode; `--no-chunking` overrides both modes.
- On the 6 pages the splitter finds 7, 6, 8, 9, 8, 9 sentences and cuts none incorrectly (checked by eye).

### Results
Step 0 baseline (current code, before any change): whole page `runs/2026-10-20T14-07-43`, words
60/10 `runs/2026-10-20T14-07-55`. Fresh runs A and B in step 3 gave identical numbers, so the
outputs are repeatable within this session. Note: page 03 whole-page produced 7 facts today versus
3 on the morning run, so LM Studio is *not* repeatable across sessions/reloads, even at temperature 0.

Baseline, old vs new scorer (ALL, 6 pages; replays `14-11-07`, `14-11-08`, `-2`, `-3`):

| setup | scorer | found | recall | grounded | failed | unsupp | trapped | useful |
|---|---|---|---|---|---|---|---|---|
| whole page | old | 30/62 | 0.484 | 0.90 | 2 | 0.05 | 1 | 0.95 |
| whole page | new | 30/62 | 0.484 | 0.95 | 1 | 0.0 | 1 | 0.95 |
| words 60/10 | old | 23/62 | 0.371 | 0.926 | 2 | 0.037 | 5 | 0.815 |
| words 60/10 | new | 23/62 | 0.371 | 0.963 | 1 | 0.0 | 5 | 0.815 |

The scorer change alone: quote-mark failures now pass (grounded up, unsupported to 0). It moved no
recall, because both rescued facts are traps or opinions, not key facts.

Runs A-D (new scorer): `runs/2026-10-20T14-15-48/round2-comparison.md`.

| run | setup | dev found | heldout found | ALL found | ALL trapped | ALL useful | calls | s/chunk |
|---|---|---|---|---|---|---|---|---|
| A | whole page | 12/30 (0.40) | 18/32 (0.56) | 30/62 (0.48) | 1 | 0.95 | 6 | 1.69 |
| B | words 60/10 | 12/30 (0.40) | 11/32 (0.34) | 23/62 (0.37) | 5 | 0.82 | 20 | 0.56 |
| C | sentences ≤60 words | 15/30 (0.50) | 14/32 (0.44) | 29/62 (0.47) | 3 | 0.90 | 15 | 0.82 |
| D | 1 sentence per call | 14/30 (0.47) | 22/32 (0.69) | 36/62 (0.58) | 5 | 0.81 | 47 | 0.35 |
## Local page (2026-10-20)

Asked for after round 2, replacing the "page's settings panel" item that was skipped. This
changes Phase 1's "no web UI" rule, at your request.

- `python -m slmresearch serve` starts `src/slmresearch/web.py` (standard library `http.server`,
  HTTP/1.1 keep-alive, `127.0.0.1:8765`). The page is `src/slmresearch/page.html`: plain HTML/CSS/JS,
  no libraries, light and dark colours.
- **Settings panel:** job, model (the list comes from LM Studio's `/v1/models`; if LM Studio is
  down, the config model is shown with a note), chunking mode **Whole page / Words / Sentences**
  (only that mode's fields are shown), words: size + overlap; sentences: sentences per chunk
  (0 = pack), word limit, overlap in sentences; votes, runs (1-10), match threshold, scorer
  (new/old), question.
- Settings apply **to that run only**. `config.yaml` is never written (it keeps your comments).
  Prompt and temperature are not on the page: they come from the job folder, and round 2 said
  not to touch them.
- **Run eval** calls the same code as the CLI (`evaluate.eval_and_report`), so a page run
  writes the same `runs/<ts>/calls.jsonl`, `report.md` and `report.json`. Only one eval runs at a
  time; a second click while one runs gets "an eval is already running". The request waits until
  the eval finishes (a timer shows the seconds).
- **Report view:** headline numbers (found/recall, dev and held-out recall, trapped, useful,
  grounded, call errors), the per-page table with dev / heldout / ALL subtotal rows, then for each
  page the missed key facts, facts that fell for a trap, "1 fact -> N key facts", unsupported
  facts, the trap notes, and the full `report.md`.
- **Past runs:** every `runs/` folder with a `report.json`, newest first, with setup and recall.
  Runs from before round 2 don't have `report.json`, so they aren't listed.
- Bad settings come back as a readable error (e.g. overlap ≥ chunk size), and no empty `runs/`
  folder is left behind. Run names are checked, so `/api/run` can't read outside `runs/`.

Checked: 65 pytest tests (page API with a fake model, a real HTTP round trip, bad input, the
one-at-a-time lock). In the browser with LM Studio: the page loaded 5 models and the past runs;
opening run D showed 36/62 with matching subtotals; a page run of "sentences ≤ 60 words" took
12 s and reproduced run C exactly (29/62, dev 15/30, held-out 14/32, 3 trapped); a bad overlap
showed the error. **Not checked:** the phone-width layout (the browser pane's mobile emulation
didn't apply while the window was hidden). The page switches to one column below 860 px.
## Round 3 (2026-10-20): one-to-one scorer, clause splitter, clause-label job

Done from `claude-code-round3-prompt.md`. Before starting I read the listed vault notes (Round 8, Round 6,
the two design notes, four technique notes, the scorer / Round 2 / dumb-baseline notes) and no other
vault note. `extract_facts` (prompt, schema, checks) was not changed. Nothing was tuned: the label
prompt, the splitter rules and every setting are the first versions.

### One-to-one scorer (`--scorer new-1to1`)
- Text matching is the round-2 `new` matching (quote marks unified, end-of-word punctuation ignored).
- **Crediting rule** (`evaluate.credit`): list every (produced fact, key fact) pair whose overlap is
  >= `match_threshold` (0.6 of the key quote's words). Sort by overlap, highest first; ties go to the
  earlier fact on the page, then the earlier key. Take pairs greedily, skipping any pair whose fact
  or key is already taken. So each fact credits at most one key, and each key is credited at most once.
- *found* = keys credited by kept facts. *useful* = produced facts that got a key. *trapped* = produced
  facts that got no key and cover >= 60% of a trap quote (same trap rule as round 2). Under 1-to-1, a
  second copy of an already-credited fact is neither useful nor (unless it matches a trap) trapped.
- `old` and `new` are still selectable. Every report now also has a "same outputs under every scorer"
  table: found / trapped / useful under old, new and new-1to1. The quote check and dedupe are redone
  with each scorer's text matching (`evaluate.score_variant`).
- `compare --by-scorer` prints found under new vs new-1to1.

**Round 2 runs replayed under new-1to1** (no model; `runs/2026-10-20T15-50-49/round2-under-1to1.md`):

| run | dev new -> 1to1 | heldout new -> 1to1 | ALL new -> 1to1 |
|---|---|---|---|
| A whole page | 12 -> 8 /30 | 18 -> 10 /32 | 30 -> **18** /62 |
| B words 60/10 | 12 -> 11 | 11 -> 9 | 23 -> 20 |
| C sentences packed 60 | 15 -> 13 | 14 -> 12 | 29 -> 25 |
| D 1 sentence per call | 14 -> 13 | 22 -> 20 | 36 -> **33** |

The `new` columns reproduce round 2 exactly, so the replays are faithful. Whole page lost the most,
because its long multi-sentence quotes had been crediting several keys each.

### Clause splitter (`chunker.split_clauses`, no model)
- Sentences come from the round-2 sentence splitter (same decimal / abbreviation / initial rules).
- Inside each sentence, cut **after** every `,` and `;`, except a comma with a digit on both sides
  (`1,840`, `60,000`). A comma followed by a space, as in `1902, 1903`, is a cut.
- Cut **before** each of these whole words, any case: and, but, which, who, though, while, because,
  after, before. The word starts the next clause.
- Each piece is trimmed of spaces, commas and semicolons at both ends. A piece with fewer than 2 words
  is dropped (it survives only inside its parent sentence).
- Each clause carries exact offsets, its parent sentence (an exact slice too) and the sentence number.
- No rule was added for any particular fact. Held-out misses were looked at for the report only.
- `python -m slmresearch clauses <files or folders>` prints each clause on its own line, grouped by
  sentence (for checking messy pages by eye).
- **Messy pages: `data/messy/` does not exist, so the splitter has not been tried on a real web page.**
  Put one or two saved pages there and run `python -m slmresearch clauses data/messy`.

**No-model baseline** (`eval label_clauses --baseline every-clause --scorer new-1to1`, run `15-53-23`):
88 clauses, found 60/62 (dev 30/30, held-out 30/32), useful 0.682, trapped 12. The prompt expected
about 86 clauses and 60/62, so I saw no sign of a splitter bug. The 2 misses are key facts with a comma
inside the fact, which the rules can't keep whole (expected).

### label_clauses job (`jobs/label_clauses/`)
- Same folder shape as `extract_facts`: `job.yaml` (new field `unit: clauses`), `prompt.md`,
  `schema.json`, `checks.py`. The pipeline gives jobs with `unit: clauses` one call per clause.
- Prompt slots: `{clause}` and `{sentence}` (the parent sentence). Temperature 0 (job.yaml).
- Schema: exactly `{"label": ...}` with enum `fact`, `opinion_or_hedge`, `not_a_claim`, sent as
  LM Studio `response_format` json_schema. `checks.py` re-checks it strictly (pydantic, extra fields
  rejected). A rejected output is an invalid output (schema validity) and that clause's label is "error".
- Prompt: the three label meanings from the round-3 prompt, then 5 invented examples on unrelated
  topics (a bridge, hiking trails, a leisure centre, site navigation, a library). Each label has at
  least one; the library example is a clause ("where it shares a building...") that only makes sense
  with its sentence. None of the example text appears in `data/pages/` (checked by search).
- Clauses labelled `fact` are kept as facts with `quote = claim = clause` (no rewriting), plus the
  parent `sentence`. `ingest --job label_clauses` writes them to `vault/inbox/` with
  `status: unreviewed`; clause facts get one extra line, `  - sentence: "<parent sentence>"`.
- Report additions: label counts; **real facts dropped** = clauses that cover >= 60% of a key quote
  but weren't labelled fact (listed with the label they got); **traps kept / removed** = trap clauses
  (cover >= 60% of a trap quote and no key) that were / weren't labelled fact.
- Votes work as for extract_facts (majority label is reported); not used this round.
- `eval --baseline every-clause` = the same job with a no-model client that labels every clause `fact`.
- Page: the job dropdown lists `label_clauses`, the scorer list has `new-1to1`, and the report shows the
  dropped / kept / removed lists. Chunk settings on the page don't apply to the clause job.
- **Known limit:** a trap quote that spans two clauses only counts the clause covering >= 60% of its
  words as a "trap clause". The other half isn't detected as a trap, so if it were labelled fact it
  would count as "not useful", not "trapped". It changes no number this round: every such half was
  labelled opinion_or_hedge.

### Round 3 results (all six pages, new-1to1, temperature 0)
`runs/2026-10-20T15-55-47/round3-comparison.md`:

| row | dev found | heldout found | ALL found | trapped | useful | produced | calls | seconds |
|---|---|---|---|---|---|---|---|---|
| Run D, replayed | 13/30 | 20/32 | 33/62 | 5 | 0.805 | 41 | 47 | 16.6 |
| Run A, replayed | 8/30 | 10/32 | 18/62 | 1 | 0.95 | 20 | 6 | 10.1 |
| Clauses, no model | 30/30 | 30/32 | 60/62 | 12 | 0.682 | 88 | 0 | 0 |
| Clauses + label job | 30/30 | 28/32 | **58/62** | **0** | 0.879 | 66 | 88 | 7.5 |

- Label job run `15-54-23` (CLI). A second, identical run from the page (`15-56-13`) gave the same numbers.
- Labels: fact 66, opinion_or_hedge 20, not_a_claim 2. All 12 trap clauses -> opinion_or_hedge.
- Real facts dropped: 2, both held-out Pellam, both labelled opinion_or_hedge (a "run ... with the name of a
  profile" instruction clause and a licence-price clause). The other 2 misses never became a clause.
- 8 of the 66 kept clauses match no key: fragments of the two comma-inside sentences, "and rebuilt",
  and one true statement that isn't in the key.
- Seconds are total model seconds per run; replays use the original runs' timings.

Not run / not checked: no messy page; no gold for clause quality (only key and trap matching); one
setting, two identical runs; qwen2.5-3b-instruct only; the six pages and their gold were written by the
same author as the method, so this is an optimistic test.
## Stage 2 (2026-10-21): chat page, project vault, approval, missed counts

Done from the Stage 2 prompt. Read first: NOTES.md and, in the research vault, Design - Approval Gate
for Facts, Design - Obsidian Vault Memory, Technique - Link Graph Verification, Memory Write Gating,
Exact Quote Verification, Closed Action Menu, Paper - A-MEM, Paper - Useful Memories Become Faulty,
Experiment - Clause Label Round ("Clause Label Ladder" does not exist). No other vault note was opened.
`extract_facts`, `data/` test files, the Stage 1 page's behaviour and the Phase 1 inbox format are unchanged.
No prompt tuning, no new splitter rules, no claim rewriting.

### Step 0: what existed

| item | exists | tests pass |
|---|---|---|
| `split_clauses` | yes (`chunker.py`) | yes |
| `new-1to1` scorer | yes (`evaluate.py`) | yes |
| one-sentence-per-call extract pipeline (run D) | yes (`chunk_mode: sentences`, `sentences_per_chunk: 1`) | yes |
| `jobs/label_clauses/` and `eval label_clauses` | yes | yes |
| round 3 report | yes, `runs/2026-10-20T15-55-47/round3-comparison.md` | - |
| round 4 report | **no** | - |
| vault folder | yes, `vault/inbox/` (3 Phase 1 notes) | yes |
| Stage 1 page and routes | yes (`/`, `/api/state`, `/api/runs`, `/api/run`, `/api/eval`) | yes |

88 tests passed before any change.

**Default method: label clauses.** Round 3 (new-1to1): 58/62 found, 0 traps kept, against run D at
33/62 with 5 traps. There is only one label prompt version (`label_clauses@7c68c3be`); no new runs were
made to decide.

### How to run

```
.venv\Scripts\python.exe -m slmresearch serve          # http://127.0.0.1:8765 (Stage 1) and /stage2
.venv\Scripts\python.exe -m slmresearch relink         # regenerate every auto block in vault/
.venv\Scripts\python.exe -m slmresearch check_vault    # exit code 1 when a problem is found
```

`serve` now refuses to start if the port is taken. Before, Windows let a second server bind the same
port and silently share requests with an old one; that is how an old server hid the new routes during
testing.

### Routes
| route | what |
|---|---|
| `GET /`, `GET /stage1` | Stage 1 page (unchanged file, sidebar added when served) |
| `GET /stage2` | chat page |
| `GET /api/stage2/state?host=` | methods, default and reason, models from LM Studio, vault path, status counts, feedback counts |
| `POST /api/stage2/message` | `{text, title, method, compare_all, expected[], model, host}` -> `{job}`; runs in a background thread |
| `GET /api/stage2/status?job=` | `{state: running/done/error, done, total, card, error}` (the page polls it) |
| `GET /api/stage2/history` | every saved message with its card (statuses refreshed from the notes) |
| `GET /api/stage2/note?title=` | one vault note's text (clicked links) |
| `POST /api/stage2/status` | `{title, status}` or `{message_id, status}` (approve all) |
| `POST /api/stage2/relink`, `GET /api/stage2/check` | relink / check_vault |
| `POST /api/stage2/mark` | `{message_id, clause, label, mark: missed/wrong}` |

The Stage 1 page file (`page.html`) is not changed by the sidebar: `nav.html` is inserted after `<body>`
when the page is served. A test checks that `/` and `/stage1` return the Stage 1 file plus only the nav.

Bug found and fixed: POST routes that ignored their body (relink) left it unread on a keep-alive
connection, so the next request failed with 501. Every POST body is now read first. No eval numbers depend on it.

### Methods (dropdown)
- **Label clauses** (default): `split_clauses` -> `label_clauses` job, one call per clause; keeps `fact`.
- **Sentence per call (run D)**: `extract_facts` with one sentence per call. A kept fact is the model's
  quote; "dropped" here only means facts that failed the quote check (there are no labels).
- **Clauses, no model**: every clause kept, no call.
- "Compare all methods" runs all three on the same text and shows kept, dropped, calls, seconds. The vault
  is written from the chosen method only.
- Settings on the page: model (from `GET /v1/models` at the server URL), server URL, method, compare, expected
  facts. They apply to that message only; `config.yaml` is never written.

### History
`runs/stage2/<message id>.json`: text, title, settings (method, compare, model, host, expected), prompt
version (job name + first 8 hex of the prompt's sha1), every call's prompt / raw output / error / seconds per
method, kept and dropped clauses, the result card. Calls are also in `runs/stage2/calls/<id>/calls.jsonl`,
which `eval --replay` style replays can read.

### Counting what was missed (three ways; the page says which)
1. **Test page:** if the pasted text, after the same tidying as Stage 1, equals a `data/pages/` page, the
   `new-1to1` scorer gives found / missed / trapped with a notice: test page, do not tune on it.
2. **Expected facts box:** one fact per line, matched to kept facts one-to-one (`evaluate.credit`, 60% of the
   expected fact's words). Each miss is put in one group: **dropped by the labeller** (covers 60% of a
   dropped clause, with its label), **only matches a kept fact already used** for another expected fact, or
   **no clause had it** (the splitter cut it apart, or it is not in the text).
3. **Your marks:** "this was a fact" on a greyed clause, "Not a fact" on a kept fact. Appended to
   `data/user-feedback.jsonl` (time, message_id, text, clause, label, mark). Nothing reads this file except
   the counts on the page; it is never fed into prompts, rules or tests. (It is the one new file in `data/`,
   as the prompt asked.)

### Project vault (`vault/`)
Open `vault/` in Obsidian with "Open folder as vault". `vault/inbox/` is untouched (Stage 1 / Phase 1).
- `sources/Source - <title, or first 6 words> <YYYY-MM-DD HHMM>.md`: `type: source`; the text in a fenced
  block (fence longer than any backtick run in it); `## Facts` (auto block: links + status); `## Not kept`
  (dropped clauses with labels, plain text).
- `facts/<first six words of the clause> (<source-slug> <nn>).md`: `type: fact`, `status: unreviewed`,
  `method`, `label`, `source` (link), `created`, `order`, `sentence_no`, `entities` (names found by code in
  that clause). Body: the quote as a blockquote, the parent sentence, the auto block.
- `entities/<Canonical Name>.md`: `type: entity`, `aliases`, auto block listing the fact notes.
- Every note: `title` (= file name), `type`, `tags`, `summary`, `status`, `date`, `sources`.
- Source slug = first 4 words of the title (or text), lowercased with hyphens, plus `YYYYMMDD-HHMM`.
- A name that is already taken anywhere in the vault gets " (2)", " (3)", ...

**Safe text.** Pasted text is data. In every note and frontmatter value, `[[` becomes `[ [`, `]]` becomes
`] ]`, and a line starting with `---` starts with `- - -` instead. File names drop `\ / : * ? " < > | # ^ [ ] { }`
and control characters, collapse spaces, are cut at 90-120 characters and avoid Windows reserved names.
Frontmatter strings are written as JSON strings. The model only ever sees one clause plus its sentence
and returns one label.

**Entities (code, no model).** Found once per message in the whole text, then each fact keeps the ones
inside its clause:
- A candidate is a run of words starting with a capital letter, separated by single spaces, with `of`,
  `the`, `de`, `von` allowed between two capitalised words. Punctuation ends a run. A trailing `'s` is removed.
- Leading stop words are stripped ("The", and also "In", "Some", "Many" and the rest of a short stop list:
  articles, pronouns, common prepositions and conjunctions). Trailing connectors are dropped.
- A run made only of stop words, months or weekdays is ignored; so is a lone month or weekday.
- A single capitalised word at the start of a sentence (or right after an opening quote) is ignored
  unless the same word appears capitalised elsewhere in the text, not at a sentence start.
- Merged case-insensitively. The note name is the most common surface form among live (not rejected)
  facts; on a tie, a form that is not all capitals wins, then the first seen. Other forms become `aliases`.
- An entity note is created only when the entity is in 2 or more live fact notes. Once created, a note is
  never renamed or deleted (text outside the markers is the user's).

**Links (code).** Only to notes that exist.
- `Entities`: entity notes for the fact's names.
- `Same sentence`: other live facts with the same source and `sentence_no`.
- `Related`: other live facts that share an entity note, up to 5, by number of shared entities, then page
  order (created time, then order). Facts already under Same sentence are not repeated here. Rejected facts
  get no Same sentence or Related links and are linked from nowhere except their source's list.
- Empty sections show `_none_`.

**relink** rebuilds every auto block (`<!-- auto:start -->` ... `<!-- auto:end -->`) from the notes'
frontmatter, writes a file only if its block changed (a second run changes nothing), and runs after every
message. Approve / reject do not relink by themselves (they change only the `status:` line); the next
message or the Relink button updates the links.

**check_vault**: every `[[link]]` in every note resolves to a note name; names are unique
(case-insensitive); frontmatter parses; every fact's `source` note exists; facts with no link in their
auto block are listed (a warning, not a failure).

### Stage 2 run with the real model (2026-10-21, qwen2.5-3b-instruct, LM Studio)
Pasted dev pages 01 (Halden, compare on) and 02 (Kestrel). `data/messy/` is still empty, so no real web
page was tried. (The test vault from an earlier try was deleted and these two messages were re-run with the
final code.)

| message | clauses | kept | dropped | calls | model s | key facts (test page) | trapped |
|---|---|---|---|---|---|---|---|
| Halden | 15 | 12 | 3 opinion_or_hedge | 15 | 1.6 | 11/11 | 0 |
| Kestrel | 9 | 7 | 2 opinion_or_hedge | 9 | 0.8 | 7/7 | 0 |

Compare on Halden: label clauses 12 kept / 3 dropped / 15 calls / 1.6 s; run D 6 kept / 7 calls / 2.6 s;
no model 15 kept / 0 calls.

Vault after both: 2 source notes, 19 fact notes, **1 entity note** (Kestrel Falls, alias KESTREL FALLS),
26 links, **0 Related links**, check_vault OK, 3 facts with no links (single-clause sentences with no
shared name). Approve, reject, "this was a fact", relink (4 files, then 0) and check were tried from the page.

### What is weak
- **Entities barely connect.** Pages name a thing once and then say "it", "the observatory", "the plant".
  Halden Ridge Observatory, Northern Sky Survey, Kestrel Grain Co-op each appear in one clause only, so no
  entity note and no Related link. Expected (pronouns, lost subjects); no rule was added for it.
- **Fragments become facts**: "and rebuilt", "who had spent six years...", "which the regional development
  fund paid 12 million." Without their sentence they are hard to read. The parent sentence is in every note.
- Approve / reject don't relink until the next message or the Relink button.
- Vault size: about one note per clause (12 facts for a 120-word page), so a long page makes many small notes.
- `history` reloads every saved message on each page load; fine for tens of messages, slow for thousands.
- Model time for the 15 Halden calls was 7 s in one earlier try and 1.6 s in the final run (LM Studio /
  local connection hiccups, see the LM Studio section).
- Not checked: the page layout at desktop and phone width (the browser pane was hidden while testing), a messy
  real page, other models.

### Stage 2 follow-up: fragments, inferred entities, instant relink

Display and linking only: no prompt, splitter, scorer or model change. A test (`test_pinned_numbers_unchanged`,
deterministic fake `Rule`) pins the numbers from before the change: Stage 1 label_clauses new-1to1 produced 74,
found 58, trapped 4, useful 58, calls 88, grounded 74; run D (sentences, 1 per chunk) 47 / 32 / 8 / 32 / 47 / 47;
Stage 2 on page 01: label clauses 15 units, 11 kept, 4 dropped (3 opinion_or_hedge, 1 not_a_claim), 15 calls,
test 11 found / 0 trapped; sentence per call 7 / 7 / 0 / 7 calls, 5 found / 1 trapped; no model 15 / 15 / 0 / 0 calls,
11 found / 3 trapped. All unchanged.

**Fragment rule** (`vaultgraph.readable`). The parent sentence is the `split_sentences` span of the message text
that holds the fact's `start` (clause methods: the clause start; run D: the start of the quote's span found in its
sentence, or the sentence start when the quote was not found). A kept fact is a fragment when its quote has fewer
than 4 words (whitespace split) OR its start is after the sentence start. If a fact has no start, the quote is
looked up in its `sentence` text instead (found after position 0 = mid-sentence).
- Fact note of a fragment: blockquote = the parent sentence on one line with the clause in `**bold**` at its
  offsets (each piece made safe separately), then `**Quote:** <clause>`. No `**Sentence:**` line (the blockquote
  is the sentence). Non-fragment notes are as before. Frontmatter `fragment: true|false` on every new fact note;
  `summary` stays the clause.
- Card: each fact has `display: {text, bold: [a, b] | null, fragment}`. Fragment: `text` = parent sentence,
  `bold` = clause offsets in it. Otherwise `text` = quote, `bold` = null. The page escapes the three slices and
  wraps the middle one in `<b>` (no HTML from data). `quote` and every count stay the clause.

**Title rule.** Non-fragment: `<first 6 words of clause> (<source-slug> <nn>)` (unchanged). A fragment cut from the
middle of its sentence: `<first 3 words of sentence> … <first 6 words of clause> (<source-slug> <nn>)`, through
`safe_name(…, 120)` and `unique_title`. A fragment only because it is short (< 4 words) but starting at the
sentence start keeps the plain title, since it already starts with the sentence's first words.

**Possible entities (inferred)**, computed at write time from the same `entity_candidates(text)` of the message
(`vaultgraph.inferred_entities`), never by a model:
- Pronoun start: if the clause's first word is `it`, `this`, `these`, `they` or `its` (any case), the clause's
  sentence has a previous sentence in the same text, and that previous sentence contains exactly one distinct
  candidate (case-insensitive), that candidate is inferred, via the pronoun as written. Two or more: nothing.
- Definite noun: every lowercase `the` followed by a lowercase word (`\bthe ([a-z][a-z-]*)`) in the clause
  resolves to the most recent candidate in the same text that ends at or before the clause start and whose last
  word equals that word (case-insensitive); via `the <word>`. Sentence-initial `The observatory` does not match
  (capital T), by design of the rule.
- A name the clause already has for certain (its `entities`) is not inferred; each name is inferred once per
  fact, first trigger wins (pronoun first, then definite nouns in text order).
- Stored in fact frontmatter: `inferred: [names]`, `inferred_via: [phrases]` (same order).
- Auto block of a fact: `## Entities`, then `## Possible entities (inferred)`, then `## Same sentence`,
  `## Related`. An inferred item is `- [[Entity note]] - via "the observatory"` when an entity note (title or
  alias, case-insensitive) exists, otherwise plain text `- Name (no note) - via "it"`; `- _none_` when empty.
  A link is never written to a note that does not exist.
- Inferred mentions never create entity notes (still: 2 or more live facts with the certain entity) and are not
  listed in the entity note's fact list.
- Setting `use_inferred_in_related` (config.yaml and `Config`, default `false`). Off: Related uses certain entity
  notes only. On: Related also uses inferred names that have entity notes. The inferred section is written
  either way. `Vault.relink(use_inferred=False)`, `Vault.write_message(..., use_inferred=False)`; Stage2, the
  web relink route, approve / reject and the CLI pass the config value; `relink --use-inferred` turns it on for
  one run (it cannot turn a `true` config off).
- `fact_links()` returns a `links["inferred"]` group (linked entity notes) and `inferred: [{name, via, note}]`
  (every inferred name; `note` null when there is no entity note). The page shows them as "possible (inferred)".

**Relink stats**: `files_changed`, `entity_notes_created`, `links` (total: certain entity + inferred entity links
+ same sentence + related items + their shared entities), `certain_entity_links`, `inferred_links` (inferred items
written as links), `inferred_mentions` (all inferred items, linked or not), `same_sentence_links`,
`related_links` (Related items), `entity_notes`, `use_inferred`. The card's vault line shows certain / inferred /
related counts; they are saved in the history JSON with the card. Relink is still idempotent and only rewrites
text between the auto markers.

**Instant relink.** `App.set_status` (approve, reject, approve all from a message) sets each status line with
`Vault.set_status` (which still changes only that line) and then runs `relink` with the config's
`use_inferred_in_related`; the response has `relink` stats. The page then re-fetches `/api/stage2/history` and
re-renders every card, keeping the scroll position, so a rejected fact disappears from every other note's
Related and Same sentence at once. The Relink button does the same refresh. Because of this, the existing route
test now expects the follow-up manual relink to change 0 files (the status change already relinked).

### Stage 2 real-page test (2026-10-21)
Pages: five raw HTML files in `data/messy/` (one `curl -L -A "Mozilla/5.0"` request each): four English Wikipedia
pages on one subject (Union Chain Bridge, Samuel Brown, Horncliffe, Paxton) and one Greatest Hits Radio news article on
the bridge's reopening (nav, "READ MORE" links and footer left in). URLs in `runs/stage2/messy-review.md`.

Run: each page loaded with `clean_page` and sent as a Stage 2 message with the default method (label clauses, from
`runs/2026-10-20T15-55-47/round3-comparison.md`), qwen2.5-3b-instruct, then relink and check_vault, then relink with
`use_inferred_in_related` on and off. Runner and review generator are scratch scripts (not part of the project); results
in `runs/stage2/messy-run.json`, review in `runs/stage2/messy-review.md`. No gold, nothing scored, nothing tuned.

| page | clauses | kept | dropped | calls | model s | errors |
|---|---|---|---|---|---|---|
| 01 Union Chain Bridge | 297 | 125 | 172 | 297 | 27.7 | 0 |
| 02 Samuel Brown | 238 | 127 | 111 | 238 | 22.0 | 0 |
| 03 Horncliffe | 55 | 18 | 37 | 55 | 5.4 | 0 |
| 04 Paxton | 84 | 27 | 57 | 84 | 21.2 | 1 (server) |
| 05 news article | 82 | 44 | 38 | 82 | 7.7 | 0 |

Vault: 418 notes (360 facts, 48 entity notes, 7 sources, 3 inbox), check_vault OK, relink idempotent.
Messy sources only: certain entity links 176, inferred links 10 (16 inferred mentions, 6 to names without a note),
Related 480 with the setting off and 525 with it on. The vault was left at the default (off).

What is weak (details and samples in the review):
- **Cleaner:** Wikipedia menus, infobox, reference list and category lines reach the text. Menus and categories are
  mostly dropped as not_a_claim, but reference lines ("Retrieved 1 September 2021.", ISBNs, a coordinates line) are
  kept as facts. Words run together where HTML blocks touch ("Opened26 July 1820", "Ally McGilvrayPublished").
  On the news page no cookie or advert text reached the text (it is inside scripts); 4 footer-promo lines were kept.
- **Labeller:** about half of every Wikipedia page is page furniture, so not_a_claim dominates (366 of 415 drops).
  Some real facts are dropped as opinion_or_hedge (e.g. "Brown was knighted by Queen Victoria.").
- **Entities:** 48 notes, about a third look wrong: coordinate letters (N, W), site words (Wikidata, Archived, Use British
  English, Commons), single words (Bridge, Co, Friends, Navy), adjectives (English, Scottish), reference titles. The same
  thing is split (Union Chain Bridge / Union Bridge, Samuel Brown / Brown, River Tweed / Tweed).
- **Inferred links:** "the bridge" mostly goes to Union Bridge, but some go to the wrong bridge (Norham Bridge) or to a
  junk name ("Seeing the Union Chain Bridge"); both pronoun links found are wrong (to "Scottish" and to the byline).
  Only 16 inferred mentions in 341 facts: a sentence-start "The bridge" never matches, and pronouns rarely start a clause.
- **Fragments:** 206 of 341 kept facts are fragments. Shown inside their sentence they read well; a few sentences are
  themselves huge because reference markers hide full stops ("...open in early 2022.[21] The bridge reopened...").
- **Vault size:** 341 fact notes for about 4,700 words of page; 750 same-sentence links in the whole vault.
- One LM Studio server error on page 04 (retries made that page slow).- **Page look (screenshots in `runs/stage2/screens/`):** both pages render at 1280 and 390 px without page overflow. The
  screenshots found two bugs, now fixed: Stage 2 history failed when another JSON file was in `runs/stage2/` (history
  now reads `<message id>.json` files with a card only), and at 390 px the phone top bar pushed the composer off screen
  (body is now a flex column). Left as is: Stage 1's scorer select is cut off (Stage 1 page unchanged by rule); chat
  cards are very long on a phone.
## Work round (2026-12-04): real documents, weak spots, one command

Done in the "work" session split from the research session (the research session decides the goal and its
test set; its recommendation was not in yet when this was written). Rules kept: no prompt tuning on
held-out pages, `data/answer-key.md` and the vault's test-data notes never read, numbers only from runs made.
The `label_clauses` prompt is unchanged (`label_clauses@7c68c3be`).

### One command
```
.venv\Scripts\python.exe -m slmresearch run <file or folder> [more ...]      # vault/ + runs/<ts>/run-report.md
.venv\Scripts\python.exe -m slmresearch run data/messy --vault vault-test     # write into another vault folder
.venv\Scripts\python.exe -m slmresearch serve --port 8766                     # page: /documents (same run), /stage2, /stage1
```
(8765 is taken on this machine by another project's PHP server.)
- Inputs: `.txt .md .html .htm .pdf`, files or folders (recursive). Anything else is listed as skipped.
- Per document: `cleaner.clean_page` -> Stage 2 `run_message` with the default method (label clauses) ->
  project vault notes (`sources/`, `facts/`, `entities/`), then relink + `check_vault` once at the end.
- Report: `runs/<ts>/run-report.md` (+ `.json`): one row per document (words, clauses, kept, dropped,
  claims written/tried, calls, model seconds, errors), vault check, the first facts of each document.
- One bad file (e.g. a broken PDF) is reported and does not stop the folder.
- If LM Studio is not reachable or the model is not loaded, `run` stops before doing anything and says so.
- Switches: `--claims/--no-claims`, `--method label_clauses|sentence_per_call|clauses_no_model`,
  `--basic-html`, `--vault <folder>`. New `config.yaml` keys: `html_extractor`, `clause_appositives`,
  `write_claims`, `vault_dir`.
- Page: `/documents` (sidebar "Documents"): paths box (one per line), vault folder, claims checkbox, Run;
  shows each document's line as it finishes and then the report. Background thread; one run (or Stage 1
  eval) at a time.

### Readers (cleaner.py)
- **HTML**: `trafilatura.extract(output_format="txt", include_comments=False, include_tables=True,
  include_links=False, include_images=False, favor_recall=True)` (trafilatura 2.4.0, docs checked via
  Context7). Falls back to the round-1 BeautifulSoup reader when it returns nothing. `html_extractor: basic`
  or `run --basic-html` forces the old reader. A line break becomes a paragraph break unless the line has no
  closing punctuation and the next line starts lowercase or with a digit (inline `<b>`, `<a>` otherwise split
  sentences).
- **PDF**: `pypdf.PdfReader(...).pages[i].extract_text()` (pypdf 7.2.0, docs checked via Context7), one
  paragraph per page, `word-\nword` joined when both sides are lowercase, empty-password decrypt tried.
  Scanned PDFs (no text layer) give no text and are reported as such; no OCR.
- **Furniture rules** (`strip_furniture`, all formats, general, no site names): drop lines that are only a
  short bracketed marker (`[edit]`); drop inline citation markers `[12]`, `[a]`, `[note 3]`,
  `[citation needed]` (so the full stop before them ends the sentence again); drop markdown table separator
  lines and turn table rows into `label: value`; cut the text at a back-matter heading (References,
  Bibliography, Works cited, Sources, Citations, Notes, Further reading, External links, See also,
  Footnotes; optionally numbered, optional colon) when it starts after the first 30% of the text (the
  30% was lowered from 50% because a paper's References sit before its appendix, at 48%). Appendices after
  References are lost; accepted.
- **Gold pages are byte-identical** under the new cleaner (test `test_gold_pages_unchanged_by_cleaner`).

Messy pages, no model (`data/messy/`, 5 HTML from the Stage 2 fork + 1 PDF added now: arXiv 2312.06648,
Dense X Retrieval, one `curl` request):

| document | old reader words / clauses | new reader words / clauses | menus, refs, run-together words left |
|---|---|---|---|
| 01 Union Chain Bridge | 1,880 / 297 | 976 / 115 | 0 (was 16 "Retrieved", 3 ISBN, 4 glued) |
| 02 Samuel Brown | 1,341 / 238 | 832 / 132 | 0 (was 4 / 2 / 3 archived) |
| 03 Horncliffe | 318 / 55 | 150 / 22 | 0 (was 6 glued) |
| 04 Paxton | 449 / 84 | 232 / 45 | 0 (was 7 glued) |
| 05 news article | 743 / 82 | 707 / 75 | 0 |
| 06 arXiv PDF | (no reader) | 5,617 / 520 (references cut; 11,272 words before the cut) | - |

Wikipedia infobox rows now read as `Opened: 26 July 1820`. Two coordinate strings are left on page 01.

### Splitter: appositive rule (`clause_appositives: true`)
An appositive is not cut off: text right after a comma that starts with a determiner (the, a, an, its,
his, her, their, our, this, that, these, those), has at most 8 words, contains no auxiliary verb (is, was,
has, will, can, ...) and is closed by the next comma stays with the clause before it (connector cuts inside
it are removed too). Not an appositive: a phrase that ends the sentence (it usually states its own fact), or
one after an introductory opener at the sentence start (first word in a list of adverbs / prepositions /
subordinators such as however, in, as, when, after, or ending in -ly / -ing; at most 6 words). A first
version treated any opener of 3 words or fewer as introductory; that wrongly blocked short subjects ("Its
first vessel,", "Two streams,") and was replaced.

Measured (no model, every clause = fact, new-1to1):

| splitter | dev found / clauses | held-out found / clauses | ALL found | useful |
|---|---|---|---|---|
| round 3 | 30/30 / 38 | 30/32 / 50 | 60/62 | 0.682 |
| + appositive rule | 30/30 / 38 | 32/32 / 45 | 62/62 | 0.747 |

**Caveat, plainly:** dev has no appositives, so dev gives no evidence for this rule (it only shows no harm).
The two held-out misses it fixes were already described in the vault notes read before this round (Round 8
note), so the held-out gain is not a clean test: held-out pages 04-06 are partly spent for this rule. The
real test was the messy pages, which have no gold: the final rule makes 6 merges there, 5 correct
appositives ("the son of William Brown of Borland", "a country house near Eyemouth in Berwickshire",
"a processed English Wikipedia dump", "the current angle", "the Leaning Tower of Pisa") and one harmless
list ("the four dense retrievers—SimCSE"). The first version made 11 merges, about half wrong.

### write_claims job (fragments with no subject)
- `jobs/write_claims/` (same folder shape). Input: a kept clause and its parent sentence; output exactly
  `{"claim": "..."}` (LM Studio json_schema). Called only for kept clauses that are not their whole
  sentence (`pipeline.is_fragment`). Prompt: 3 invented examples (a bridge, a library, a museum founder),
  none from `data/pages/` (checked by search). Temperature 0.
- **Code check** (`checks.py`), a claim is used only if: every word is in the parent sentence (except glue
  words the, a, is, was, it, of, ...); every number in the claim is in the sentence; at least half of the
  clause's non-glue words are in the claim (no drifting to another part of the sentence); **every number in
  the clause is still in the claim**; **every attribution / modality / negation word in the clause is still in
  the claim** (said, announced, reportedly, according, expected, planned, would, could, may, might, not, no,
  never, about, nearly, ...). Otherwise the claim stays the clause (`claim_error` says why).
- The last two rules were added after reading the first run's dev claims: two accepted claims were unfaithful
  ("An earlier announcement had said the plant would open in March" -> "The plant would open in March.";
  "In 2009 the observatory joined ..." -> the year dropped). Both are now rejected by the check.
- The quote stays the exact clause, so recall, traps and the quote check are unchanged by claims.
- Fact notes: `**Claim:**` line, `claim:` and `summary:` in frontmatter, title from the claim's first words.
- Measures (code): **standalone** = at least 4 words and not starting with a connector or pronoun (and, which,
  who, it, they, ...); **claim_match** = kept facts credited (new-1to1) to a key whose claim covers >= 60% of
  the gold claim's words.
- **On by default** in `config.yaml` (`write_claims: true`), so `run` and the pages use it.

Real model (qwen2.5-3b-instruct, LM Studio, temperature 0, new-1to1, 6 gold pages):

| run | dev found | held-out found | ALL found | trapped | useful | dev standalone | dev claim_match | claims written / tried (dev) |
|---|---|---|---|---|---|---|---|---|
| round-3 splitter `13-10-07` | 30/30 | 28/32 | 58/62 | 0 | 0.879 | - | - | - |
| + appositive rule `13-10-20` | 30/30 | 30/32 | 60/62 | 0 | 0.952 | 16 of 32 | 27 | - |
| + write_claims, final checks `13-11-37` | 30/30 | 30/32 | 60/62 | 0 | 0.952 | **24 of 32** | **30** | 23 / 28 (5 rejected) |

(run folders `runs/2026-12-04T13-...`). The round-3 setup reproduced 58/62 exactly a month later. Held-out
(total only): standalone 23 -> 28 of 31, claim_match 28 -> 28. The 5 dev rejections, all correct on reading:
a verb form not in the sentence ("searched"), a fragment "and rebuilt" rewritten to "after a fire", a wrong
subject ("KESTREL FALLS created 85 jobs"), the dropped attribution above, a rewrite that copied the wrong
clause. Still weak: claims keep "It" when the subject is in the previous sentence ("It employs 23 staff."),
since the job sees one sentence only. LM Studio output is not fully repeatable at temperature 0 for this job:
the same "In 2009" clause gave a claim without the year in one run and with it in the next.
### Intro-phrase rule (`clause_intros: true`), echo claims
- An introductory phrase at the sentence start ("In 1827,", "However,", "With the abolition of turnpike tolls
  in 1883,", "As the frequency of entities increases,"; same `is_intro` test as the appositive rule: first word
  an adverb / preposition / subordinator, or ending in -ly / -ing, at most 6 words) is no longer cut off from the
  clause after it, so the main clause keeps its date or condition. Found after the first messy run, where kept
  facts like "In 1827" and "In around 1817" stood alone.
- Gold, no model: **no change at all** (no gold sentence has an introductory comma): dev 30/30, 38 clauses.
  Messy pages: 51 merges; 12 sampled evenly, all correct.
- **Echo claims**: a write_claims output identical to its clause (ignoring case and end punctuation) is not
  counted as written (`claim_echo`), so "claims written" means real rewrites.

### Final numbers (all defaults on)
Gold, real model, new-1to1, `runs/2026-12-04T13-17-37`: dev 30/30, held-out 30/32, **ALL 60/62, trapped 0,
useful 0.952**, 83 calls; dev standalone 24 of 32 kept (16 without claims), claim_match 30 (27 without).
Claims on dev: 28 tried, **12 real rewrites**, 11 echoes, 5 rejected by the check.

Messy documents, `run data/messy --vault vault-messy-test` (`runs/2026-12-04T13-18-02/run-report.md` and
`messy-review.md`; vault left in `vault-messy-test/` for reading, 547 notes, check OK):

| document | words | clauses | kept | dropped | real claims | model s |
|---|---|---|---|---|---|---|
| 01 Union Chain Bridge (html) | 976 | 110 | 82 | 28 | 34 of 72 | 8.1 |
| 02 Samuel Brown (html) | 832 | 124 | 90 | 34 | 38 of 82 | 9.1 |
| 03 Horncliffe (html) | 150 | 22 | 11 | 11 | 3 of 6 | 1.9 |
| 04 Paxton (html) | 232 | 43 | 21 | 22 | 10 of 14 | 3.5 |
| 05 news article (html) | 707 | 75 | 40 | 35 | 24 of 39 | 6.2 |
| 06 arXiv paper (pdf) | 5,617 | 488 | 237 | 251 | 87 of 201 | 48.8 |
| all | 8,514 | 862 | 481 | 381 | 196 of 414 | 77.6 (194 s wall, with claim calls) |

Kept facts readable on their own (code rule): **249 of 481 (52%) as clauses -> 325 (68%) with claims**.
For comparison, the Stage 2 fork's run of the five HTML pages with the old reader: 756 clauses, 341 kept.

Page `/documents` checked in the browser with the real model (one page, 4 s): progress line, report table and
facts render; no sideways scroll at 375 px. The test vault and run were deleted afterwards.

### What is still weak (from reading the messy samples)
- **Labeller on infobox rows**: `label: value` lines such as "Designer: Captain Samuel Brown", "Sovereign state:
  United Kingdom" are mostly dropped as not_a_claim. Real facts lost. Prompt change needed (not done: no prompt
  tuning this round).
- **Labeller on research papers**: 148 of 275 drops on the PDF were opinion_or_hedge, many of them the paper's
  own findings ("our work generates propositions to improve queries ..."). Also an opinion kept as a fact on the
  news page ("It's a glorious structure").
- **Short fragments still kept**: 69 of 481 kept clauses have fewer than 4 words ("1823 (destroyed 1896)",
  "Joshi et al."), most of them in the Samuel Brown list section and the paper's citations.
- **Claims**: grounded but sometimes garbled ("and coal." -> "He established a company close to coal."); "It"/"He"
  kept when the subject is in the previous sentence (the job sees one sentence); the check cannot judge meaning.
- **PDF**: two-column layout is read line by line, which works for this paper; tables and equations come out as
  loose numbers; appendices after References are cut; no OCR for scanned PDFs.
- **Messy pages have no gold**, so precision and recall on real documents are not measured. The research session's
  test set (when it arrives) should fix that.
- Held-out pages 04-06 are partly spent for the appositive rule (see the caveat above).
## Requirements Finder (2026-12-04): test set, label job, baselines, first improvements

Main goal from research round 9 (vault: `02 Research Rounds/Round 9 - Where to Use the Fact Tool`): every
must / may / must-not in tenders, contracts, policies and regulations, as exact quotes with type, section,
deadline and amount. Plan items done: J0 (load/clean, partly), J1 (units), J2 (regex cue scan = baseline B0),
J3 (`label_requirements`), J6 code part (deadline/amount cue rules), J12 part (CSV matrix).

### Test set (`data/requirements/`)
- 8 documents, 4 dev + 4 held-out, about 1,000-1,900 words each (`pages/`). Dev: Tompkins County IFB (bidder
  instructions, public), Common Paper Mutual NDA (CC BY 4.0), Wittenberg IT acceptable-use policy, an invented
  tender with planted traps. Held-out: DOE RFP Section L (public), Bonterms Mutual NDA (CC BY 4.0), Georgetown
  computer-systems AUP, GDPR Art. 28/32/33 (official text via gdpr-info.eu; EUR-Lex refuses scripted requests).
  Raw downloads in `raw/` (one request each). `make_pages.py` builds the pages with the project cleaner; the two
  long tenders are cut to fixed excerpts (whole paragraphs to 1,800 words from a fixed start), a rule written
  before any model run.
- **Annotation rules first** (`GUIDELINES.md`): what a requirement is, the three types, "will" / "may" /
  "should" rules, six trap types, quote and splitting rules, fields, gold format. Then the gold was written by two
  separate annotator subagents (dev / held-out) that read only the rules and their pages, never any model output.
  `validate_gold.py` checks every quote is in its page and every label is from the closed lists: OK.
- Gold: **368 requirements, 109 traps** (dev 237 / 47, held-out 131 / 62). The dev annotator's biggest judgement
  call: binding disclaimers ("makes no warranties", "AS IS") are obligations. Ambiguous calls carry a `note`.

### What was built
- `jobs/label_requirements/`: 6 closed labels (obligation, permission, prohibition, information,
  opinion_or_hedge, not_a_claim); the first three are kept with their type. Prompt v1 kept as `prompt-v1.md`;
  `prompt.md` is v2 (see below). Examples are invented (hall hire, library, catering), none in the test pages.
- Units (`label_unit`): `sentences`, `clauses`, or `hybrid` (`chunker.requirement_units`): a sentence, cut
  before inline "(a) (b)" list markers when there are 2+, or into its clauses when 2+ clauses carry their own
  modal cue (a cue-less clause stays with its neighbour).
- Regex cue rule (`reqeval.regex_label`, fixed before any run): prohibition (shall/must/may/will/can not,
  cannot, prohibited, not permitted, no ... shall) > obligation (shall, must, is required, agrees to, is
  responsible for) > permission (may, entitled, reserves the right, permitted to) > will -> obligation.
- `cues.py`: deadline (relative deadline "within 30 days of receipt" first, then date/time joined, then
  duration with its anchor), amount (money > percent > counted items > "twelve (12)" style), section (nearest
  heading line above). Rules improved once on **dev gold quotes only**: deadline 9/20 -> 17/20, amount 3/10 -> 8/10.
- `python -m slmresearch reqeval [B0 B0c B1 B2 M1 M2 M3 M3t B0h B1h] [--replay calls.jsonl]` ->
  `runs/<ts>/req-comparison.md` + `req-results.json`. Scores: recall one-to-one (60% of gold quote words);
  precision = kept units covering a gold requirement / kept; type accuracy on credited pairs; traps kept =
  gold traps covered by a kept unit that covers no requirement / gold traps; per-category errors (dev).
- `run --method requirements` (and Stage 2 method "Requirements"): hybrid units, type from the cue rule when the
  unit has a cue (M3t), and a `requirements.csv` matrix (document, section, type, quote, claim, deadline, amount,
  sentence, vault note) next to the run report (UTF-8 with BOM for Excel).
- Cleaner/splitter rules added for formal documents (general, gold-neutral: fact gold numbers unchanged):
  repeated PDF header/footer lines dropped (a line on >= 3 pages and >= half of them, digits ignored); TOC
  lines with dot leaders dropped; a line starting with a list/section marker starts a new sentence; the comma in
  "August 13, 2026" and "before/after <number or noon>" are no longer clause cuts.
- **Bug fixed**: Stage 2 and `run` crashed on any project without `data/pages/` (the test-page lookup); now no
  test folder simply means no test page. Found by a new test.

### Results (qwen2.5-3b-instruct, temperature 0; held-out never used for a decision)
| run | ALL recall | ALL precision | type acc | traps kept | held-out recall / precision | units / calls | model s |
|---|---|---|---|---|---|---|---|
| B0 regex, sentences | 0.543 | 0.807 | 0.895 | 0.376 | 0.55 / 0.766 | 655 / 0 | 0 |
| B1 every sentence (ceiling) | 0.864 | 0.527 | 0.604 | 0.862 | 0.847 / 0.442 | 655 / 0 | 0 |
| B2 old extract_facts, sentence/call | 0.315 | 0.517 | - | 0.294 | 0.26 / 0.38 | 655 / 655 | 157 |
| M1 label v1, sentences | 0.652 | 0.886 | 0.821 | 0.248 | 0.588 / 0.821 | 655 / 655 | 67 |
| M2 label v1, clauses | 0.533 | 0.363 | 0.827 | 0.211 | 0.382 / 0.231 | 1322 / 1322 | 127 |
| M1 label v2, sentences | 0.745 | 0.877 | 0.770 | 0.266 | 0.649 / 0.807 | 655 / 655 | 63 |
| M3 label v2, hybrid units | 0.823 | 0.820 | 0.769 | 0.294 | 0.756 / 0.738 | 729 / 729 | 72 |
| **M3t** = M3 + type from cue rule | **0.823** | **0.820** | **0.848** | 0.294 | **0.756 / 0.738** (type 0.879, traps 0.355) | 729 / 729 | 72 |

Run folders: first comparison `runs/2026-12-04T13-42-06`, v2 `13-50-16`, M3t replay `13-53-18`. B1h (every hybrid
unit) ceiling: dev 0.928 (B1 sentences 0.873).
- Prompt v2 (dev decision, from dev errors only): it states the written annotation rules more plainly: rules
  without a modal (deadlines, commands, list items, disclaimers) are obligations; a right to reject/refuse and
  "may be extended" are permissions; prohibition only when the action is forbidden. Recall rose a lot (M1 0.652 ->
  0.745), but the over-prohibition got worse (dev: 31 obligations and 15 permissions labelled prohibition).
- So the **type** now comes from code when the unit has a cue (M3t): type accuracy 0.769 -> 0.848 (held-out
  0.879), recall and precision unchanged (the model only decides requirement or not).
- M2 (clauses) loses on precision because a clause covers too little of a sentence-length gold quote; the hybrid
  unit splits only where a sentence holds several requirements.
- Against the plan's targets (held-out, M3t): recall 0.756 (target 0.90), precision 0.738 (0.80), type 0.879
  (0.90), traps kept 0.355 (<= 0.05). M3t beats the regex on recall everywhere and on precision overall (0.82 vs
  0.807) but **not on held-out precision (0.738 vs 0.766)**: the hybrid units trade precision for recall there.
- Fields (code, on credited pairs): dev deadline 16/19, amount 7/9; **held-out deadline 2/18** (its formats, such
  as "4:30 p.m. local time" or "without undue delay", are not covered; not tuned, by rule).
- Demo: `run data/requirements/pages/01-tender-tompkins.txt --method requirements`: 1,800 words, 142 units,
  74 requirements in the CSV, 28 s wall. A 30-page tender would take about 4-5 minutes (target was 2).

### Still weak
- Traps kept: background "will" / process sentences and cover-page lines ("RFP RELEASE DATE: ...") are kept.
- Disclaimers without a cue ("does not assume any responsibility") stay typed prohibition by the model.
- Section finder sometimes takes a numbered sentence for a heading.
- Held-out pages: 04-06 of the fact set were already partly spent; the requirements held-out set (05-08) has now been
  looked at once, as totals and per page, for this report only.
### Stage 3 (same day): unit fixes, a second check job (negative), party by code
Dev-driven fixes (from reading M3t's 31 dev false positives; 21 were unit / rule problems, not labels):
- **Bug**: the inline-list splitter took the numbers in "twelve (12) Buoys ... sixteen (16) weeks" for list markers.
  A marker "(a)" now counts only after a sentence start, ":", ";", ",", "and" or "or".
- A list **lead-in** ("The Receiving Party shall:") is no longer kept (`label_requirements/checks.keep`): by the
  annotation rules the list items are the requirements. Shown as `lead_in` among the dropped units.
- A conditional "if/as/where/when/unless required" or "required by" is not a second modal cue for the hybrid split.

M3t after the fixes (`runs/2026-12-04T14-00-46`, live): dev recall 0.869 / precision **0.908** / type 0.83 / traps
0.213; held-out 0.725 / 0.752 / 0.895 / 0.355; ALL **0.818 / 0.850 / 0.850 / 0.294**. B1h ceiling ALL 0.924.
Held-out recall went down (0.756 -> 0.725): the held-out annotator counted some list lead-ins as requirements (its
notes say so for a DOE lead-in and GDPR Art. 32(1)), the dev annotator did not. The rule in GUIDELINES says a
lead-in is not an item unless it states a requirement of its own; the two annotators read that differently.

Second narrow job `check_requirement` (binding / not_binding, invented examples), tried on kept units:
| run | dev recall | dev precision | dev traps | ALL recall | ALL precision | ALL traps | calls |
|---|---|---|---|---|---|---|---|
| M3t (default) | 0.869 | 0.908 | 0.213 | 0.818 | 0.850 | 0.294 | 717 |
| M4 = M3t + check on every kept unit | 0.468 | 0.974 | 0.043 | 0.448 | 0.917 | 0.073 | 1,078 |
| M5 = M3t + check only where no strong cue | 0.633 | 0.943 | 0.128 | 0.625 | 0.881 | 0.183 | 871 |
Decision (dev): **not adopted**. The check drops half the real requirements; units without a strong cue are mostly
real requirements (commands, list items, rules without a modal), and the 3B model calls many of them not binding.
M4 could be a "strict mode" (near-zero traps, about half the requirements) if that is ever wanted.
(A first M4 attempt replayed a log that held a no-model run with the same prompts; its numbers were wrong and the
run was deleted. Every logged call now carries its run name, and `--replay` uses only that run's answers;
`--replay-run` picks another run's, as M5 did with M4's answers.)

J4 party by code (`cues.party`, subject before the first modal or main verb): on dev gold quotes 65 of 121 named
parties (54%). Misses are mostly list items whose party is in the lead-in or an earlier sentence. Not wired into the
matrix yet; the plan's model step (pick from the document's own list of parties) is the next thing to try.

Replay bookkeeping is now safe: a model run in reqeval can be rescored without LM Studio from its own tagged calls.
### Stage 4: J4 party (model picks from the document's party list)
- Code builds each document's party list (`reqeval.party_options`): capitalised subjects before a modal verb
  (`cues.party`) and defined terms in quotes ("Bidder"), seen at least twice, merged case-insensitively, at most 10.
- New job `jobs/pick_party/`: for each kept requirement the model picks one name from that list or "none". The JSON
  schema's enum is the document's list, so the answer can only be one of them (`checks.choice` checks it again).
  The prompt shows the unit, its sentence, and the list lead-in ("The Receiving Party shall:") when the unit is a
  list item on its own line (`lead_in_for`: nearest earlier unit ending in ":" within 3 sentences). Invented
  examples (hall hire), none in the test pages.
- Scored on credited pairs whose gold names a party (match: >= 60% of the gold party's words, plural ignored):

| | dev | held-out | ALL |
|---|---|---|---|
| party by code only (`cues.party`) | 64/106 (60%) | 39/69 (57%) | 103/175 (59%) |
| party picked by the model (M3tp) | **84/106 (79%)** | 41/69 (59%) | **125/175 (71%)** |

  (`runs/2026-12-04T14-07-45`; the label answers were replayed from M3t's own tagged calls and reproduced it
  exactly; only the 361 party picks were new calls.) Held-out gains little: its lists hold noise names.
- In the product: `run --method requirements` (and Stage 2 "Requirements") now pick the party, and the CSV
  matrix has a `party` column (document, section, type, party, quote, claim, deadline, amount, sentence, note).
  Demo on the invented tender: 49 requirements, parties Tenderer 19, Contractor 12, Commission 9, none 5, plus
  noise names from the list ("Tenders", "Buoy").
- Cost: one more call per kept requirement (about +50% calls).

### Where the Requirements Finder stands (2026-12-04, end of the work session)
Default = M3t + party: hybrid units, label_requirements v2, type by cue rule, party by model choice, deadline /
amount / section by code, CSV matrix + vault notes. All 8 documents: recall 0.818, precision 0.850, type 0.850,
traps kept 0.294, party 71%. Held-out: 0.725 / 0.752 / 0.895 / 0.355, party 59%, deadlines 2/17. 199 tests pass.
Next, in order: J5 category (closed list, same pattern as party); a clearer wording of the lead-in rule and a
second annotator on the same documents (agreement); better party lists (drop non-party names); speed (about 0.1 s
per unit plus one call per kept requirement for party, so a 30-page tender is about 6 minutes).
### Stage 5 rules: held-out frozen, caveats (2026-12-04)
- **Held-out frozen.** `reqeval` now scores dev only (`DEV_ONLY`). Held-out (05-08) and a new `final` split are
  scored once, at the end, with `reqeval ... --final`. Held-out numbers above are the last ones reported before the
  freeze; no change from here on is judged on them. Test: `test_heldout_frozen_unless_final`.
- **Caveat: deadline / amount cue rules were fitted to the dev gold quotes** (I read the dev quotes while writing
  `cues.py`). Their dev numbers (deadline 17/20, amount 8/10) are optimistic; held-out (2/17) is the honest number.
- **Gold v2.** `GUIDELINES.md` got "Clarifications v2" (lead-ins, disclaimers, legal-effect clauses, "no duty",
  cover-page dates, copied wording, consequences, "is expected to", headings, tie-break), written from the two
  annotators' disagreements, not from model output. A second independent annotator re-annotates dev into
  `data/requirements/gold_v2/`; agreement with gold v1 is reported below. `validate_gold.py [gold|gold_v2]`.
- `check_requirement` stays a negative result (M4/M5): it cuts traps but halves recall; not in the default.

### Inter-annotator agreement on dev (gold v1 vs gold_v2, `data/requirements/agreement.py`)
Second annotator: fresh agent, read only GUIDELINES.md (with Clarifications v2) and the 4 dev pages; never saw gold
v1, model output or dev errors. Match = one-to-one, each quote covers >= 60% of the other's words.

| page | req v1 | req v2 | matched | F1 | type agree | party | category | traps v1 / v2 / matched |
|---|---|---|---|---|---|---|---|---|
| 01 tender | 71 | 66 | 60 | 0.876 | 1.000 | 0.883 | 0.833 | 10 / 10 / 8 |
| 02 NDA | 35 | 35 | 34 | 0.971 | 0.941 | 1.000 | 0.618 | 9 / 13 / 7 |
| 03 policy | 87 | 82 | 79 | 0.935 | 1.000 | 0.937 | 0.975 | 9 / 6 / 5 |
| 04 invented | 44 | 44 | 44 | 1.000 | 1.000 | 0.977 | 0.977 | 19 / 19 / 19 |
| **all** | 237 | 227 | 217 | **0.935** | **0.991** (kappa 0.984) | 0.940 | 0.880 | 47 / 48 / 39 |

- Requirement F1 0.935 is a rough human ceiling for this task under these rules; model recall/precision above
  ~0.93 on dev would be within annotator noise. Page 04 agrees fully: it was written with planted, clear items.
- Disagreements are boundaries, not types: how to split "reserves the right to reject..., to waive..., and to
  ..." (v2 splits), list lead-ins of alternative grounds, cover-page template options, provisos. Category agrees
  least on the NDA (commercial vs other) -> category gold is the softest field (J5 will be judged on it).
- Open rule points the v2 annotator named: several rights in one sentence; "may be executed in counterparts"
  (rule 3) vs "may not be amended except in writing"; "will" in policies and payment terms.
- **From here on dev is scored on gold_v2** (written under the clarified rules): `reqeval ... --gold gold_v2`.

### Stage 5: trap rules by code (dev only, gold_v2)
`cues.trap_reason(unit, lead_in)` drops a kept unit when a GUIDELINES rule says it is not a requirement:
heading (short title-case / all-caps line, rule 9), info line (cover "LABEL: value" with no due/submit word, rule 5),
hedge (should / encouraged / recommended with no binding cue), consequence ("may be subject to / result in",
rule 7), process "will" ("The <Issuer> will publish / notify / hold / ..." with no binding cue), condition list
item (an item under a lead-in that starts with if / failure / is / it / X's default ... and has no cue of its own,
rule 1; "if X, do Y" stays). Run `M6` = M3tp + these rules; adopted in `run --method requirements` (dropped units
are shown as `trap: <reason>`), applied before party picks (fewer calls).

| dev, gold_v2 (replay of the same answers) | recall | precision | type | traps kept |
|---|---|---|---|---|
| B0 regex | 0.573 | 0.873 | 0.877 | 0.396 |
| M3tp (previous default) | 0.872 | 0.873 | 0.854 | 0.229 |
| **M6 = M3tp + trap rules** | **0.872** | **0.947** | 0.854 | **0.062** |

- The rules drop 0 of the 227 dev gold requirements even when every quote is treated as a list item.
- First version dropped one real item ("if requested by ..., confirm ...") -> conditional commands kept.
- Left: clause fragments of split sentences, a background sentence about prevailing wages, one tender intro line.
- Caveat: written while looking at dev false positives, so dev precision is optimistic; the final check decides.

### Stage 5: speed (LM Studio parallel requests)
- LM Studio serves the model with PARALLEL 4. Benchmark on 60 logged prompts: 1 thread 6.6 calls/s, 2 threads
  14.8, **4 threads 18.1**, 8 threads 18.1.
- `workers` setting (default 4; `run --workers N`): unit labels, party picks and claims are sent 4 at a time.
  Only clients marked `parallel_safe` (LMStudioClient: one keep-alive connection per thread) run in parallel;
  replay and test clients stay sequential. RunLog writes are locked.
- **Not bit-identical:** two sequential passes over the 414 dev prompts give 0 differences; 4 at a time changes
  6 / 414 labels (1.4%, batching changes the floating-point path). Dev quality with 4 workers (M6 live):
  recall 0.877 / precision 0.948 vs 0.872 / 0.943 with 1 -> no loss. `reqeval` defaults to 1 worker (repeatable,
  replayable); `reqeval --workers 4` measures product speed.
- Vault writing re-parsed every note's YAML for every fact (~7,000 parses, ~30% of a run). The parse is now
  cached by the frontmatter text itself (never stale).
- **30-page tender** (15,622 words, 1,070 units, 584 kept, one file): **105 s with 4 workers** (161 s with 1;
  about 6 minutes before this stage). Target (2 minutes) met on this machine.

### Stage 5: J5 category (dev only, gold_v2)
- `jobs/pick_category`: closed list in the schema (submission, eligibility, technical, commercial, schedule,
  penalties, other), definitions copied from GUIDELINES, invented hall-hire examples, section heading + sentence
  as context. Code baseline `cues.category` (keywords from the same definitions, first match wins). Run `M7`.
- Dev, on credited pairs: **code 120/198 (61%)**, model v1 133/198 (67%), model v2 **134/198 (68%)**. Human
  agreement on category is 0.88. v2 (one revision: conduct-of-use rules are technical; "other" only when nothing
  fits) is within noise of v1 -> stopped tuning. Errors are spread out: technical -> commercial / other on the
  policy, submission -> eligibility on the tender, "other" over-used.
- Product: the CSV matrix has a `category` column. Default = code rule (free); `category_model: true` in
  config.yaml uses the model (+1 call per requirement, ~+25 s on a 30-page tender, +7 points on dev).

### Stage 6: modality stress set, missed-section and P@R80 metrics, ReqExp dev (all dev only)
**Modality** (risk named by prior work: "shall be entitled" read as obligation, no-duty read as prohibition).
`data/requirements/stress/modality.json`: 32 invented sentences, types by GUIDELINES (12 permission incl. 6
no-duty forms, 8 obligation incl. 2 disclaimers and "is expected to", 6 prohibition, 6 none).
- Before: **22/32**. Permission 5/12 (3 rights -> obligation because the type rule saw "shall"; 4 no-duty ->
  prohibition), disclaimers -> prohibition, "is expected to" -> permission. Prohibition 6/6, none 6/6.
- Fix in code (`reqeval.modality_type`, run before the cue rule in `cue_type`; B0 baseline unchanged): no-duty
  -> permission (rule 4), disclaimers -> obligation (rule 2), a right outranks "shall", "is expected to" ->
  obligation (rule 8). After: **32/32** (fixed against this set, so not an independent number).
- Documents dev (gold_v2): type accuracy **0.854 -> 0.874**, recall / precision unchanged. Left: obligation ->
  prohibition 11 (obligations with a "not" inside).
- LexDeMod's six labels (obligation, entitlement, prohibition, permission, no-obligation, no-entitlement): noted
  only; the no-duty -> permission rule covers no-obligation for now. No schema change without a dev reason.

**New metrics** (in `req-comparison.md`): *P at 80% recall* (CUAD style; units ranked in tiers: kept with a cue,
kept without, cue but not kept, rest; precision at the first tier cut reaching 80% recall) and *sections missed*
(ContractEval "said none but there was one": sections holding a gold requirement where nothing was found).
Dev: B0 P@R80 0.535, sections missed 2/28; M3tp 0.873, 0/28; M6 0.947, 0/28.

**ReqExp** (second test set, `data/reqexp/`, CC BY 4.0, Zenodo 4630687; sentence -> requirement or not).
Dev = PURE_valid (905 sentences, 255 requirements):

| run | P | R | F1 |
|---|---|---|---|
| B0 regex | 0.703 | 0.882 | 0.783 |
| M3t | 0.782 | 0.800 | 0.791 |
| M6 (trap rules) | 0.800 | 0.800 | 0.800 |
| **M6s** (+ keep shall/must units the model dropped, not definitions) | **0.801** | **0.851** | **0.825** |

- "+hedge" mapping (count should-sentences as requirements, ReqExp's reading) changed nothing on dev -> strict.
- Errors are partly label disagreements: ReqExp marks some plain "shall" sentences not-requirement and some
  descriptions/examples requirement. 13 of 51 misses had shall/must while only 3 of 599 true negatives did ->
  M6s. On the documents the model almost never drops a shall/must unit, so M6s = M6 there (neutral).
- Published BERT (trained on PURE): P 0.92 / R 0.80 on PURE test. Ours is zero-shot, 3B, no training.
- **M6s is the new default** (`run --method requirements` keeps rescued units, typed by cue_type).

### FINAL CHECK (run once, 2026-12-04, `reqeval B0 M3tp M6 M6s M7 --final --gold gold_v2`, live, 1 worker)
Report: `runs/2026-12-04T14-50-03/req-comparison.md`. Held-out (05-08) re-annotated under v2 by a fresh annotator;
final (09-12) new documents, gold by another fresh annotator; neither used for any decision.

| run | split | recall | precision | type | traps kept | P@R80 | sections missed |
|---|---|---|---|---|---|---|---|
| B0 regex | dev | 0.573 | 0.873 | 0.877 | 0.396 | 0.535 | 2/28 |
| B0 regex | held-out | 0.529 | 0.802 | 0.863 | 0.375 | 0.445 | 0/7 |
| B0 regex | final | 0.509 | 0.858 | 0.899 | 0.312 | 0.532 | 1/9 |
| M3tp (old default) | dev | 0.872 | 0.873 | 0.874 | 0.250 | 0.873 | 0/28 |
| M3tp | held-out | 0.725 | 0.784 | 0.860 | 0.354 | 0.446 | 0/7 |
| M3tp | final | 0.682 | 0.803 | 0.897 | 0.396 | 0.530 | 1/9 |
| **M6s (new default)** | dev | 0.872 | 0.943 | 0.874 | 0.083 | 0.943 | 0/28 |
| **M6s** | held-out | 0.725 | 0.820 | 0.860 | 0.250 | 0.446 | 0/7 |
| **M6s** | final | 0.664 | 0.826 | 0.908 | 0.271 | 0.530 | 1/9 |
| **M6s** | all 12 | 0.760 | 0.873 | 0.882 | 0.201 | 0.802 | 1/44 |

(M6 = M6s within one item everywhere; M7 = M6 + model category.)

What the final check says:
- **Dev is optimistic, clearly.** Recall 0.87 dev -> 0.73 held-out -> 0.66 final. Precision 0.94 -> 0.82 -> 0.83.
  The dev documents were looked at a lot; the held-out/final numbers are the honest ones.
- **Trap rules generalise in part:** traps kept 0.35 -> 0.25 (held-out) and 0.40 -> 0.27 (final), precision
  +3.6 / +2.3 points. But on final they also dropped 5 real requirements (recall 0.682 -> 0.659; M6s gets 1 back).
- **The model beats the regex on recall everywhere (+15 to +20 points), not on precision** out of dev: final
  precision 0.826 vs regex 0.858.
- **Regulations are the weak type:** GDPR recall 0.53, 16 CFR 314.4 recall 0.47 (precision 0.93). Long nested
  lists "(1) ... (i) ..." with requirements carried by the lead-in; units do not inherit the lead-in's modal.
- Type accuracy holds (0.86-0.91). Sections missed: 1 of 44 sections with requirements got nothing.
- P@R80 is only 0.45-0.53 out of dev: the tier ranking cannot reach 80% recall without taking every unit.
- **Fields out of dev:** party model 33/69 held-out, 61/104 final (code 28/69, 50/104). **Category: model
  58/100 and 89/141 vs code 54/100 and 66/141** -> the model generalises better than the keyword rule (on dev
  the gap was small). Not switched here: that would be a decision made on held-out data; it needs a new set. Deadline cue rule 2/13 held-out, 6/18 final
  (fitted on dev, as warned).

### ReqExp held-out (scored once, `reqexp B0 M6s --final`, `runs/2026-12-04T15-03-23/`)
| run | file | strict P | strict R | strict F1 | +hedge P | +hedge R | +hedge F1 |
|---|---|---|---|---|---|---|---|
| B0 regex | PURE_test (1,534) | 0.839 | 0.697 | 0.761 | 0.835 | 0.716 | 0.771 |
| **M6s** | PURE_test | **0.945** | 0.669 | **0.784** | 0.939 | 0.675 | 0.785 |
| B0 regex | RFIs (380) | 0.690 | 0.376 | 0.487 | 0.775 | 0.620 | 0.689 |
| **M6s** | RFIs | 0.761 | 0.323 | 0.454 | 0.789 | 0.395 | 0.526 |
| published BERT (trained on PURE) | PURE / RFIs | 0.92 / 0.90 | 0.80 / 0.71 | | | | |

- PURE (formal "shall" specs): zero-shot 3B + code is **more precise than the trained BERT (0.945 vs 0.92) but
  recalls less (0.67 vs 0.80)**.
- RFIs: recall 0.32. Most RFI "requirements" are "should" sentences or bare feature phrases ("Generate document
  from process diagrams"), which our GUIDELINES call hedges / not requirements: a definition mismatch, not
  something to tune away. The "+hedge" mapping (chosen against on dev, where it made no difference) would only
  partly close it. A product for wish-lists/RFIs would need its own definition.

### Stage 7: miss analysis and recall fixes (dev only; the final set now counts as held-out too)
Dev misses of M6s (29) sorted by cause (`scratchpad misses.py`: best-covering unit, then why it was not kept):
9 sentence holds 2+ requirements (unit credited to one gold item), 9 no modal cue (legal-effect clauses,
imperatives), 11 a cue but the model said no (incl. 2 lead-ins of alternatives). Dev has no regulation, so the
"nested regulation list" cause cannot be measured on dev yet (-> add regulation dev documents).

Fixes (each general, each restating a GUIDELINES rule):
1. `chunker.split_coordinated`: a grant/duty with several infinitives ("reserves the right to A, to B, and to C")
   and "..., nor shall ..." -> one unit each. Dev recall 0.872 -> 0.885.
2. `reqeval.type_context` + `cue_type(..., context)`: a unit with no cue of its own takes its type from the start
   of its sentence or its list lead-in (also: list items inherit the lead-in's modal). Type 0.861 -> 0.876.
3. `rescue_strong` also keeps rule-3 legal-effect clauses (governed by, entire agreement, commences/expires,
   void, survives, counterparts, no licence, supersedes, severable). Recall 0.885 -> 0.903.
4. No duplicate merge for label_requirements (a requirement repeated in two places is two items). 0.903 -> 0.907.
5. Bug: the month "May" ("3 May 2027") matched the modal "may" in the regex rule, the type rule and the unit
   splitter. Fixed (no number right before / after). B0 dev 0.573 -> 0.577.

Dev now: **M6s recall 0.907, precision 0.949, type 0.874, traps 0.062**. ReqExp dev unchanged (P 0.801 R 0.851).
Left on dev (21): scattered one-offs (imperatives without a cue, odd model labels, alternatives lead-ins).

### Stage 7: review aid (`requirements-review.csv`)
`run --method requirements` now also writes `requirements-review.csv`: per document, the units NOT kept that
carry a modal, legal-effect or deadline cue (columns document, section, cue, why_not_kept, text), and the run
report says to check it. On dev: **36 of 417 units (9%) are listed; they show 9 of the 21 remaining misses ->
recall after a quick review 0.947** (B0 regex would need 21 units for 17 of 96 misses -> 0.652). Metric fields
`review_size`, `review_caught`, `recall_with_review` in reqeval.

### Stage 8: dev regulations, nested-list rescue (M8), fresh set
New documents (`make_pages.py`, GUIDELINES table): **dev 13-14** = 45 CFR 164.308, 29 CFR 1910.38 (regulations,
so the regulation gap seen on held-out/final can be worked on in dev); **fresh 15-18** = San Diego RFP (tender),
Common Paper PSA (contract), UF acceptable use (policy), 29 CFR 1910.157 (regulation). Gold for each written by a
fresh annotator agent that read only GUIDELINES (+ new Clarifications v3) and its own pages. gold_v2 now 18 files,
836 requirements. `fresh` is frozen: scored only with `reqeval --fresh` (once).

Dev with 13-14 (M6s): recall 0.848 (13: 0.68, 14: 0.38) -> the regulation gap reproduces on dev.
Misses on 13-14 (21): 14 list items / imperatives whose modal is only in a lead-in ("must:" ... "(A) ... Implement
procedures ...", "must include ...: Procedures for ...;"); 5 coordinated duties in one unit ("must be in writing,
kept ..., and available ..."); 2 other.

Fix: `reqeval.rescue_lists` (run **M8** = M6s + this; GUIDELINES v3 nested-list rule): a unit the model dropped is
kept when its nearest lead-in has shall/must (or is itself an imperative, "Implement:"), or it opens with an
imperative verb under an earlier shall/must lead-in on the page; never label lines ("Risk analysis (Required).",
"Standard: X."), headings, definitions or lead-ins. Dev (replayed answers): **recall 0.848 -> 0.881, precision
0.922 -> 0.914**, type 0.885, traps unchanged (13: 0.68 -> 0.85, 14: 0.38 -> 0.56; tender 01 precision -0.03).
The product path (`run --method requirements`) now uses it. Left: "must be A, B, and C" chains (one unit, several
gold items) - not split, risk of over-splitting.

**FRESH CHECK (once; `runs/2026-12-04T15-29-50`, `reqeval B0 M6s M8 M7 --fresh --gold gold_v2`).** Fresh 15-18:

| run | recall | precision | type | traps kept | P@R80 |
|---|---|---|---|---|---|
| B0 | 0.652 | 0.888 | 0.926 | 0.415 | 0.452 |
| M6s | 0.739 | 0.871 | 0.935 | 0.122 | 0.826 |
| **M8** | **0.783** | 0.859 | 0.938 | 0.146 | 0.799 |
| M7 | 0.729 | 0.874 | 0.934 | 0.098 | 0.83 |

Per page M8: tender 0.71, contract 0.75, policy 0.78, regulation 0.86 (M6s 0.48 / 0.75 / 0.78 / 0.83).
The list rescue (decided on dev) carries over: +0.044 recall for -0.012 precision. Dev -> unseen gap now
0.881 -> 0.783 (was 0.87 -> 0.66 on the final set). Regulation on unseen data: 0.86 (final set: ~0.5).
Category (J5), model vs code rule: dev 163 vs 138 of 232, fresh 107 vs 102 of 151 (held-out/final earlier: model
ahead too). Decision: **`category_model` default -> true** (dev shows the reason; fresh confirms). Cost ~+25% calls.
The fresh set is now used: treat it like held-out (no decisions). A new unseen set is needed for the next check.
LexDeMod six labels: no dev reason seen yet (dev type confusion of M8 is mostly obligation->prohibition, 14 of
~250 matched; not checked whether a finer label set would fix these) -> still a note only.

**Review aid on fresh (measured once, same run).** M8: the review list shows 30 of 435 units (6.9%) and contains
15 of the 45 misses -> recall after a quick review **0.855** (0.783 without). A person reads the kept list (192
items) plus 30 review lines. Dev for comparison: 41 lines, 11 of 33 misses, 0.881 -> 0.921. M6s fresh: 34 lines,
19 of 54, 0.739 -> 0.831. The other 30 unseen misses are not on the list (no cue, or a kept unit already credited
to another gold item); causes not analysed, since fresh is not for decisions.

### Stage 9: speed with model category, requirements page, chain split, next unseen set
**Speed (30-page tender, 15,622 words, 4 workers, `category_model` on).** First run 296 s. By phase: labels 92 s
(1,079 calls), write_claims 19 s, pick_party 63 s (582), pick_category 51 s (582), then ~59 s of non-model work.
Profile (answers replayed, `scratchpad/prof_req.py`): vault writing was quadratic - `fact_links` reloaded every
entity note for each fact (93k file reads, 24 s in `open` on Windows), `unique_title` listed the vault for every
new note, `_is_abbreviation` ran a regex over the whole text before every dot. Fixed (entity map loaded once per
message, running title set, walk back to the previous space): non-model part 80 s -> 30 s under the profiler.
Requirements mode no longer writes claims by default (the matrix shows the quote). **Now 189 s end to end**
(target 120 s not met). What is left is model time: labels ~90 s + party ~60 s + category ~50 s at ~10 calls/s.
Next levers: one combined party+category call per requirement (needs a dev check), or category by code
(`category_model: false`, ~140 s).

**Requirements page** (`serve`, then `/requirements`; `.claude/launch.json` entry `slmresearch-req` on 8766):
pick files (uploaded to `uploads/<stamp>/`) or type paths/folders, run, compliance matrix (type, quote, section,
party, category, deadline, amount; document column when several files) with filters (text, document, type,
party, category, has deadline, has amount), the review list beside it, CSV / Markdown export of the filtered rows.
Checked in the browser on dev tender 01: 69 requirements, 12 to check, filters and both exports work, no console
errors, no sideways scroll in a 450 px window.

**Chain split** (dev only): `chunker.split_coordinated(chains=True)` also cuts "must/shall be A, B, and C"
(participle/adjective items) and "...; mitigate ...; and document ..." (imperatives after semicolons). On dev it
changes exactly 2 sentences (pages 13, 14). M8 dev (replayed): **recall 0.881 -> 0.895, precision 0.914 -> 0.915**
-> kept.

**Next unseen set** (split `next`, pages 19-24; `raw_next/SOURCES.md`): Florence SC RFP (tender), Common Paper DPA
(contract), UT Austin AUP (policy), 40 CFR 112.7 (regulation, eCFR XML), Chino Hills janitorial RFP (long messy
PDF, 4,000-word excerpt), UC Berkeley MSSND (policy): 482 requirements, 108 traps. make_pages reads eCFR XML and strips inline tags from
Markdown. Gold by two fresh annotators. Frozen until its one-time check.

### Stage 10: speed to ~2 minutes, review aid v2, next check, README
**Combined party+category call (M9, dev, `runs/2026-12-04T16-08-20`): rejected.** One `pick_fields` call with
both closed lists: party 81/139 (M8c 79), category 171/248 (M8c 176, -2 points) and saves only ~18 s of call time
per dev pass (70 s vs 46 + 42 s). The 3B model picks the category worse when it also has to pick the party.

**LM Studio slots.** Loaded with `--parallel 8 -c 16384` (was 4 / 8192). Throughput: 4 threads 10.5, 6 threads
13.9, 8 threads 14.3 calls/s; no errors, memory fine (2.1 GB model). Shall/must units are now labelled by code
with no call (`prelabel_strong`; same facts as the call path, tested).

**30-page tender, end to end, 8 workers, fresh vault each** (`scratchpad/time_req.py`):

| Setup | Wall | labels (858 calls) | party | category | rest |
|---|---|---|---|---|---|
| vault notes on, model category | 154 s | 55 s | 39 s | 33 s | ~27 s (mostly vault) |
| **vault notes off, model category (new default)** | **122 s** | 51 s | 33 s | 31 s | ~7 s |
| vault notes off, category by code | 98 s | 52 s | 35 s | - | ~11 s |

Defaults now `workers: 8`, `requirements_vault: false` (the matrix is the product; notes are one switch away).
Category by code would reach 98 s but costs ~10 points of category accuracy on dev (152 vs 176 of 248), so it
stays a setting, not the default. 122 s is at the target, not under it.

**Review aid v2 (dev only).** Dev misses the list did not show were imperatives without a modal ("Respect...",
"Notify..."), legal effects ("becomes the property of", "is deemed", "waives"), and list items far below their
"shall:" lead-in. Added an imperative cue, more legal-effect phrases, a lead-in look-back of 12 units, and dropped
"following" as a lead cue (too many hits). Dev M8c (`runs/2026-12-04T16-36-01`, replayed): **list 52 of 523 units
(9.9%), catches 20 of 29 misses (was 11 in 41 units); recall after review 0.968** (0.895 without).

### NEXT CHECK (run once, 2026-12-04, `reqeval B0 M8c --gold gold_v2 --next --workers 8`, live, `runs/2026-12-04T16-36-32`)
Product settings: M8 + chain split + model party + model category + prelabel_strong + review aid v2.

| Run | Next recall | Precision | Type | Traps kept | Review list | Misses caught | Recall after review |
|---|---|---|---|---|---|---|---|
| B0 regex | 0.535 (258/482) | 0.864 | 0.86 | 0.361 (39/108) | 73 / 776 | - | - |
| **M8c** | **0.732 (353/482)** | **0.845** | **0.918** | **0.269 (29/108)** | 88 / 837 (10.5%) | 38 / 129 | **0.811** |

By document (M8c recall / precision): Florence SC tender 0.40 / 0.87; Common Paper DPA 0.67 / 0.85 (below regex
0.68 on recall); UT Austin AUP 0.84 / 0.72 (18 of 31 traps kept); 40 CFR 112.7 0.69 / 0.84; Chino Hills messy
PDF 0.90 / 0.90; UC Berkeley MSSND 0.76 / 0.83. Fields: party (model) 115/147 = 78%, category (model) 236/353
= 67% vs code 231/353; deadlines 12/37. Dev in the same run 0.895 / 0.919 (workers 8; review 0.964).
Time: 30-page tender 122 s at 8 workers, i.e. ~41 s per 10 pages.

Reading: the current honest number is **recall 0.73, precision 0.85, traps kept 27%, recall after review 0.81**,
lower than fresh (0.78 / 0.86). The dev-to-unseen gap is back to 0.16. The review list holds only 29% of next
misses (dev 69%), so its cues were tuned to dev. Weak spots to study next on a NEW dev addition (not on next):
the Florence tender (recall 0.40) and policy traps (UT Austin). The next set is now used; a new unseen set is
needed before another check.

LM Studio stays loaded at `--parallel 8 -c 16384` (README says how to load it). To go back to the old setting:
`lms unload qwen2.5-3b-instruct; lms load qwen2.5-3b-instruct --parallel 4 -c 8192 -y --identifier qwen2.5-3b-instruct`
and set `workers: 4` in config.yaml.

**README.md** written: a user guide (what it does, the page, the command line, the matrix and review list,
the numbers above, limits, settings).

### Stage 11: one pool of 24 documents, document-level cross-validation
**Why.** Every rule fitted on the 6 dev documents gained on dev and lost 10-15 points on each new unseen set.
Held-out, final, fresh and next are all used up, so they are now merged with dev into one pool (24 documents:
7 tenders, 5 contracts, 6 policies, 6 regulations; 1,318 requirements, 304 traps).

**Method** (`reqeval ... --pool [--base RUN]`; code `cv_folds`, `cv_summary`, `cv_compare`):
- 4 folds by document, stratified by doc type (dealt round-robin per type: 6 documents a fold, every type in every
  fold). Fold scores are micro over the fold's documents; reported as mean ± sd [min-max] over folds, plus the
  per-document spread (leave-one-document-out = each document alone).
- No rule has fitted parameters, so a "fold" is a held-out slice to see how stable an effect is, not a refit.
  Every change is compared paired, fold by fold and doc type by doc type. **Keep = mean F1 effect > 0 and no doc
  type loses more than 0.005 F1.** F1 is the decision number (rules trade recall and precision).
- Ablations replay the baseline's logged model answers (`--replay ... --replay-run M8c`), so only the rule changes.
- Caveat: the pool still contains the 6 documents the rules were written on, so these numbers flatter the rules
  a little; the next unseen check stays the honest test.

**New baseline** (`runs/2026-12-04T16-45-17`, live, workers 8):

| Run | F1 folds | Recall | Precision | Traps kept | Recall after review | Review list | F1 per document |
|---|---|---|---|---|---|---|---|
| B0 regex | 0.662 ± 0.052 [0.58-0.72] | 0.540 | 0.863 | 0.354 | 0.721 | 13.0% | 0.633 ± 0.152 |
| M8c | 0.818 ± 0.033 [0.78-0.86] | 0.782 | 0.860 | 0.210 | 0.870 | 10.3% | 0.808 ± 0.091 |

By doc type (F1): M8c contract 0.816, policy 0.834, regulation 0.823, tender 0.811 (B0 0.74 / 0.64 / 0.57 / 0.69).

**Rule families under cross-validation** (`runs/2026-12-04T16-51-35`; effect of the rule = M8c - M8c without it):

| Rule family | F1 effect (folds) | Recall | Precision | By doc type (F1) | Verdict |
|---|---|---|---|---|---|
| Trap rules | +0.008 ± 0.007 [+0.002..+0.019] | -0.008 | +0.027 | contract +0.002, policy +0.019, regulation +0.006, tender +0.005 | keep |
| Keep shall/must units (rescue_strong) | +0.005 ± 0.002 [+0.003..+0.008] | +0.010 | -0.001 | contract +0.021, policy -0.001, regulation +0.002, tender 0 | keep |
| List rescue (rescue_lists) | +0.021 ± 0.018 [+0.001..+0.050] | +0.041 | -0.004 | contract 0, policy -0.005, regulation +0.097, tender +0.011 | keep (policy at the limit) |
| Chain split | -0.001 ± 0.005 [-0.007..+0.004] | +0.002 | -0.004 | regulation -0.002, tender -0.002, others 0 | **drop** |
| Review list v2 (vs v1) | 0 (list only) | recall after review +0.028 ± 0.019 [+0.010..+0.059] | list +2.4 points (8.0% -> 10.3%) | after review: contract +0.014, policy +0.018, regulation +0.077, tender +0.012 | keep |

- The chain split was the one dev-fitted rule: +0.014 recall on dev, nothing across the pool. It is now off
  (`chunker.CHAIN_SPLIT = False`; run `M8c+chains` turns it on). Product baseline after the drop:
  **F1 0.819 ± 0.032, recall 0.780, precision 0.864** (from the ablation run).
- The other families hold up across folds (every fold positive) and doc types, but their gains are small
  (+0.5 to +2 points), apart from the list rescue on regulations (+9.7 points).
- Review v2 is worth it on every doc type; the list is now 10.3% of units on average (regulations 16%).

**Model lever (Round 6 lever 5).** Memory first (`lms load --estimate-only`): the machine has 31.6 GB RAM (about
1.5 GB free with WSL and another llama-server running) and an RTX 4080 laptop GPU with 12 GB. GLM-4.7-flash
(17.6 GiB) and the 27B Qwen (18.2 GiB) do not fit and were not loaded. The one candidate that fits is
qwen3.5-2b (2.2 GiB, a newer thinking model); it ran the label job only (party and category stay on qwen2.5-3b),
loaded with `-c 49152 --parallel 8` (8,192 over 8 slots failed on context), then unloaded.

| Label model | F1 folds | Recall | Precision | Type | Traps kept | Effect on F1 vs M8c | Label call (median, 8 at once) | Pool wall (24 docs) |
|---|---|---|---|---|---|---|---|---|
| qwen2.5-3b (M8c, default) | 0.818 ± 0.033 | 0.782 | 0.860 | 0.91 | 0.210 | - | 0.5 s | 5.6 min |
| qwen3.5-2b, thinking off (`reasoning_effort: none`) | 0.792 ± 0.038 | 0.724 | 0.877 | 0.937 | 0.194 | **-0.026** (contract -0.075, tender -0.033, regulation +0.010) | 1.1 s | 7.9 min |
| qwen3.5-2b, thinking on | 0.778 | 0.688 | 0.895 | 0.946 | 0.145 | **-0.043** ± 0.010, every fold negative (contract -0.116) | **52 s** | **6 h 43 min** |

Runs: `runs/2026-12-04T17-36-28` (thinking off, 0 errors), `runs/2026-12-04T17-52-55` (thinking on). The
thinking run is not fully clean: 394 of 2,080 label calls failed ("Context size has been exceeded": the reasoning
outgrew the 6,144 tokens per slot), and a failed unit is dropped, so part of its recall loss is failures. Even
so it is no candidate: at 52 s per call a 30-page tender (858 label calls, 8 at a time) would take about 1.5
hours of labelling against the 2-minute target. What it shows is useful: the newer model is more careful
(precision +3.5 points, traps kept -7 points, type +4 points) but says "not a requirement" much more often.
**Decision: keep qwen2.5-3b.** A stronger model that fits (e.g. a 7-8B instruct at about 5 GB) is the next
model to try if the user frees memory or wants it; the bigger local models need about 18 GB.
(Bug found on the way: the thinking setting leaked from one run to the next in one process; now reset per run.)

**Check set (step 4; split `check`, pages 25-28, `raw_check/SOURCES.md`): frozen for the next one-time check.**
Collected and annotated after steps 1-3, before any model run on it. A tender from the Minnesota Department of
Health (rural telehealth needs assessment RFP); the EU standard contractual clauses between controller and
processor (Decision 2021/915; the excerpt starts at "SECTION I", after the Commission's decision text); the
University of Technology Sydney acceptable-use policy; 42 CFR 482.13 (hospital patients' rights, eCFR XML).
Same excerpt rule (1,800 words each). Gold by two fresh annotators who read only GUIDELINES and their own pages:
**215 requirements, 61 traps** (25: 44 / 29, 26: 47 / 10, 27: 59 / 9, 28: 65 / 13); `validate_gold.py gold_v2` OK.
Score once with `reqeval B0 M8c --gold gold_v2 --check` (the pool never includes `check`).
Rule points the annotators found open (for a Clarifications v4 after the check, not before):
- "should" with a date (questions due) and "should" content lists in the tender, recorded as hedges;
- splitting "must not A or B or C" when the verbs differ;
- "may only" / "is only permitted if", typed as prohibitions;
- vague timing ("as soon as possible") in the deadline field;
- placeholder deadlines ("[SPECIFY TIME PERIOD]");
- interpretation clauses in the contract;
- patients' rights, typed as permissions.
Process note: both annotators shared one scratch folder; the 27-28 annotator's run re-ran the 25-26
annotator's own script once (same files, counts match its report). Give parallel annotators separate folders.

### Stage 12: the check set, Clarifications v4, a trained classifier
**Check set, scored once** (`reqeval B0 M8c --gold gold_v2 --check`, live, `runs/2026-12-05T00-48-00`; the report
crashed on a missing dev group, fixed, report rebuilt from the saved results). After Clarifications v4 changed its
gold (below), the same logged answers were re-scored (`runs/2026-12-05T00-55-11`, replay, no model change):

| Run | Recall | Precision | F1 | Type | Traps kept | Recall after review | Review list |
|---|---|---|---|---|---|---|---|
| B0 regex | 0.505 | 0.889 | 0.644 | 0.90 | 24.6% | 0.804 | - |
| **M8c (product)** | **0.730** | **0.893** | **0.803** | **0.94** | 15.4% | **0.907** | 16% of units |
| (pool CV for comparison) | 0.782 | 0.864 | 0.819 ± 0.032 | 0.91 | 21% | 0.869 | 10% |

- Per document recall / precision: MDH tender 0.45 / 0.91, EU SCC 0.88 / 0.89, UTS policy 0.87 / 0.87, 42 CFR
  482.13 0.71 / 0.92. F1 0.80 sits inside the pool's fold range (0.78-0.86): the cross-validated number predicted the
  unseen one well, unlike the dev numbers before Stage 11. The tender is again the weak document: its "should"
  content lists are hedges by our rules.
- **Party is the regression:** model 20 of 107 right, code rule 56 of 107. The model answered "none" on most items
  because the document party lists (built by code) miss lowercase role nouns ("processor", "hospital",
  "patient"). Category 54%. Deadlines 2 of 25. Party lists need the role nouns: a follow-up.

**Clarifications v4** (GUIDELINES.md, from the check annotators' open points). Each rule follows what most existing
gold already did:
- "should" with a due date stays a hedge.
- One "must not" sentence listing several acts is one item.
- "may only" / "only permitted if" is a permission.
- `deadline` holds any timing phrase (vague ones too), but not "always" / "at all times" / a bare "at any time".
- Clauses about reading the document itself are definition traps.
- "has the right to" is a permission.

Gold changes:
- Pool: 3 "may only" items in 02, 07 and 10 changed type to permission. This is type only, so F1 is unchanged.
  Pool re-score (`runs/2026-12-05T00-51-58`, replay): F1 0.819, recall 0.782, precision 0.864, type 0.911 -> 0.913.
- Check: 5 "may only" types in 28. A fresh annotator revised 26 and 27 under v4: 26 moved 4 interpretation
  clauses to traps (47 -> 43 requirements); 27 merged split "must not" lists (59 -> 52 requirements). Deadlines
  were filled per v4, and "always" / "at all times" / "at any time" were set back to null.
- Gold v2 now: 1,522 requirements, 369 traps, 28 files; the validator passes.

**Trained classifier** (`reqclf.py`; runs C1-C2andp; pooled 4-fold CV, each fold's model trained only on the other
folds' documents; `runs/2026-12-05T00-55-06`):
- Each hybrid unit is embedded with nomic-embed-text v1.5 in LM Studio ("classification: " prefix, 768 dimensions).
- An L2 logistic regression with balanced classes (scikit-learn) learns "unit matches a gold requirement".
- Thresholds were fixed before any result: 0.5 for the classifier alone; for combining with the 3B label job,
  "or" at P >= 0.8 and "and" (veto) at P < 0.2.
- PURE_train (ReqExp, CC BY 4.0, 5,306 sentences) was downloaded to `data/reqexp/raw/` and added to training in the
  "p" variants.

| Run | F1 folds | Recall | Precision | Traps kept | F1 effect vs M8c (by type) | Keep? |
|---|---|---|---|---|---|---|
| M8c | 0.819 ± 0.032 | 0.780 | 0.864 | 21.0% | - | - |
| C1 classifier alone | 0.807 ± 0.030 | 0.804 | 0.812 | 40.6% | -0.011 (contract +0.049, policy -0.071, regulation +0.059, tender -0.053) | no |
| C1p alone + PURE | 0.801 ± 0.031 | 0.757 | 0.852 | 24.9% | -0.018 | no |
| **C2or: label job OR P >= 0.8** | **0.836 ± 0.027** | **0.811** | **0.865** | 21.9% | **+0.018 ± 0.013, every fold > 0** (contract +0.044, policy +0.007, regulation +0.026, tender +0.001) | **yes** |
| C2orp or + PURE | 0.829 ± 0.029 | 0.799 | 0.863 | 21.9% | +0.010 | yes, but below C2or |
| C2and veto P < 0.2 | 0.817 ± 0.031 | 0.777 | 0.865 | 21.0% | -0.002 (policy -0.009) | no |
| C2andp veto + PURE | 0.813 ± 0.032 | 0.767 | 0.869 | 19.4% | -0.005 | no |

- **Reading:**
  - The classifier alone catches as many requirements as the 3B model but keeps twice the traps.
  - As a second opinion that only adds units it is sure of, it adds 3 points of recall at no precision cost. The
    units it adds were mostly already on the review list, so "recall after review" does not move; the list
    shrinks (10.4% -> 8.8%).
  - PURE_train (software "shall/should" sentences) pulls the classifier toward its own definition and helps less.
- **Unseen check:** a model trained on all 24 pool documents (run `C2or-train`; the check set was never used for
  training or the threshold; `runs/2026-12-05T00-59-25`) gives recall 0.730 -> **0.760**, precision 0.893 ->
  0.892, F1 0.803 -> **0.821**. No check document got worse (tender 0.45 -> 0.50, contract 0.88 -> 0.93,
  regulation 0.71 -> 0.74, policy same).
- **Speed:**
  - Embedding all 2,491 pool units took 16 s.
  - 30-page tender end to end: 126 s with the classifier, 122 s without (`runs/2026-12-05T01-02-36` / `01-05-32`).
    The extra time is about 500 embeddings plus party/category calls for the 4 added rows.
- **Product (default on):**
  - `config.req_classifier: true`, `run --no-classifier`, and a page checkbox.
  - Model file: `models/req-classifier.json` (coefficients as JSON, scored with numpy).
  - Training: `slmresearch reqclf-train` on all 28 gold documents (2,870 units, 1,477 positive). Retrain after
    gold changes.
  - If the embedding model is missing, the run goes on without the classifier.
  - Added `numpy` and `scikit-learn` to the dependencies.
- Also: the LM Studio pre-check timeout went from 5 s to 15 s. With the embedding model loaded, `/v1/models` took
  about 5.4 s and runs refused to start.
- The next unseen check needs a new set: the check set's documents are now in the classifier's training data.

### Stage 13: party lists, "should", deadlines, category, housekeeping
All decisions use the pool (24 documents, 4-fold CV by document). The check set is not used for decisions. Keep
rule: the field's accuracy rises on average, and no doc type loses more than 0.5 points. Party, category and
deadline do not change F1, which stays 0.819 for M8c.

**Party list** (`reqeval.party_options`; runs `runs/2026-12-05T01-13-19` M8c v2 / M8c-p1 v1, `01-27-53` M8c-p2a).
v1 kept only capitalised subjects, so lowercase roles never reached the list ("the processor shall" ->
nothing). The new rule also takes a lowercase subject when its last word names a role: an agent noun
(-er/-or/-ee/-ant/-ent/-ist) or an institution/group word ("hospital", "staff", "university" ...), minus common
non-roles ("order", "number", "payment" ...). Lowercase defined terms ("hereinafter the "processor"") count too.

| Party list | Model | Code rule | Model, else code | Folds (model) | By type (model): contract / policy / regulation / tender |
|---|---|---|---|---|---|
| v1 (before) | 0.606 | 0.581 | 0.713 | .651 / .547 / .627 / .601 | .787 / .559 / .115 / .778 |
| v2 = v2a + noise clean-up | 0.680 | 0.582 | 0.722 | .635 / .531 / .675 / .809 | .782 / **.527** / .492 / .784 |
| **v2a = role nouns (kept)** | **0.691** | 0.582 | **0.724** | .659 / .562 / .651 / .819 (all up) | .782 / .559 / .525 / .778 |

- v2's clean-up ("If the Offeror" -> "Offeror", dropping "It", "This NDA", "Under no circumstances") cost policies
  3 points. Almost all of that was one page whose list changed, which the 3B model answered differently. Not kept.
- v2a gives regulations +41 points (they name roles in lowercase: "the employer", "a covered entity").
  Contracts move -0.5 (at the limit); policies and tenders are unchanged.
- **Product:** the model's pick, else the code rule's subject when the model says "none" (0.691 -> 0.724; higher
  on every doc type).
- Check set, indicative only (the gap was found there; `runs/2026-12-05T01-32-22`): party 20 -> 74 of 107
  (model), 78 with the code fallback.

**"should"** (pool gold): every advisory "should" is a hedge trap: 13 in tenders, 18 in policies, 1 in contracts.
The only "should" items kept as requirements are conditionals ("should such bidder be in default"). The gold is
consistent with the rule, so behaviour is unchanged. In tenders, though, "should" often states real
submission instructions ("Proposals should be limited to 15 pages", "This section should include ..."), and
these are on neither the matrix nor the review list. This is now a stated limit in the README.

**Deadline v2** (`cues.deadline`, `DEADLINE_VERSION`). Scored on the pool's gold quotes; a code rule with no fitted
part, checked per fold and per type. Misses had three general causes:
- relative phrases cut off before their anchor ("within three days" | "after opening");
- a date and its time not joined across a weekday ("2:00 PM ON THURSDAY, MARCH 27, 2025");
- no timing words at all ("immediately", "promptly after ...", "without undue delay", "at least annually",
  "before award", "upon receipt ...").

v2 fixes all three. Two guards: "the Contractor's monthly payment" (adjective) and "Fees accrued prior to
termination" are not deadlines.

| | Hits / gold | False deadlines on requirements without one |
|---|---|---|
| v1 | 55 / 132 (42%) | 7 |
| **v2** | **96 / 132 (73%)** | 24 |

- Every fold is up (7->19, 9->14, 18->22, 21->41) and every type is up (contract 12->18, policy 2->8,
  regulation 9->20, tender 32->50). Kept.
- Most new "false" deadlines are timing phrases that pre-v4 gold left empty ("promptly notify",
  "immediately", "after installation").
- Check set (indicative): 2 -> 8 of 25.

**Category prompt v2** (`jobs/pick_category_v2`, now the default; runs `01-13-19` M8c v1 vs `01-28-17` M8c-cat2,
same kept rows). Pool misses: 87 technical -> commercial (IT-policy conduct rules), 35 commercial -> other
(disclaimers), 15 penalties -> commercial (rights to reject bids). v2 adds three tie-break lines and three
invented examples (hall-hire, not from any test document):

| | Accuracy | Folds | contract / policy / regulation / tender |
|---|---|---|---|
| v1 | 0.670 | .634 / .679 / .720 / .653 | .595 / .735 / .751 / .631 |
| **v2** | **0.710** | .656 / .732 / .756 / .697 (all up) | .678 / .752 / .756 / .678 (all up) |

- Kept. Check set (indicative): 54% -> 62%.

**Housekeeping:**
- New `slmresearch/.gitignore`: `cache/`, `.venv/`, `.pytest_cache/`, `__pycache__/`, `*.pyc`. Some `.pyc` files
  were committed before; they stay tracked until removed from the index.
- `runs/` (710 MB) is partly tracked and was left as it is.
- Test fix: one web round-trip test timed out once while LM Studio was busy, and passed alone.

**New unseen set "check2"** (Stage 13 step 5; `data/requirements/raw_check2/SOURCES.md`, pages 29-32, `--check2`).
Built and annotated before any model run on it. It is not in the pool, and the classifier is not trained on it.
It is frozen for the next one-time check.

| Page | Document | Requirements | Traps |
|---|---|---|---|
| 29 | UK parish council building tender (Contracts Finder) | 40 | 37 |
| 30 | Australian university purchase-order terms | 71 | 3 |
| 31 | Australian university research data management policy | 35 | 21 |
| 32 | US 49 CFR 395.8, driver's record of duty status | 63 | 8 |

- Two annotators each did two pages from GUIDELINES (v1-v4), and validate_gold passes. The gold now has
  32 files, 1,731 requirements and 438 traps.
- Annotators' open calls:
  - a roles table in the policy counted as 10 duties;
  - a few sentence splits in the contract;
  - "Fees are stated as exclusive of GST" made a definition trap;
  - "The Authority will reject late bids" counted as an obligation (v2.7).

## Stage 14: check2 scored once, real-use test, demo

### Check2 (4 unseen documents, pages 29-32; scored once, `runs/2026-12-05T01-42-17`)
P13 is the product as shipped:
- the classifier trained on all 28 earlier gold documents;
- party v2a with the code fallback;
- deadline v2;
- category v2.

| | Recall | Precision | F1 | Traps kept | Recall after review | Type | Party (combined) | Category | Deadline |
|---|---|---|---|---|---|---|---|---|---|
| Pool CV (24 docs, for comparison) | 0.81 ± 0.05 | 0.87 ± 0.01 | 0.84 ± 0.03 | 22% | 0.87 | 0.91 | 0.72 | 0.71 | 73% (gold quotes) |
| B0 regex | 0.550 | 0.859 | 0.671 | 29% | 0.789 | 0.939 | 0.71 (code) | 0.63 (code) | 8/19 |
| M8c (no classifier) | 0.703 | 0.820 | 0.757 | 16% | 0.833 | 0.932 | 0.70 | 0.75 | 9/26 |
| **P13 product** | **0.732** | **0.821** | **0.774** | **17%** | **0.842** | **0.935** | **0.69** | **0.75** | **9/27** |

- **Per page (P13), recall / precision:**
  - tender 0.625 / 0.78;
  - contract 0.803 / 0.98;
  - policy 0.629 / 0.65;
  - regulation 0.778 / 0.79.
- **Below the pool's predicted range** (F1 about 0.78-0.86); the first check was inside it at 0.82.
- **Misses:** 38 of the 56 missed requirements have no modal verb: title-block dates, a "Read, complete and
  submit" checklist, a roles table, legal-effect clauses and regulation list items.
- **Classifier:** +2.9 recall points at the same precision; it helps again on unseen documents.
- **Speed:** model time was 85 s for 7,300 words. Measured end to end on real full documents: Kempsey (14 pages,
  4,074 words) 31-37 s, San Diego RFP (45 pages, 7,954 words) 54-55 s. That is 12-25 s per 10 pages for
  form-heavy tenders, against 42 s per 10 dense pages.

### Real-use test (no gold, read like a bidder)
Two full documents (not excerpts) were run through `run --method requirements`: the full Kempsey tender PDF and
the 45-page San Diego Starlight Bowl RFP.

**Problems found, all general:**
1. **Section column wrong for most rows.** A running page header ("...VENUE IN BALBOA PARK", repeated on every page)
   was taken as the heading for 99 of 131 rows. Numbered clause sentences that wrap in the PDF ("5.16.6 Bids or offers
   by Bidders are made ...") and lead-ins ("5.8 The Authority and its Advisers:") were taken as headings, and so was a
   street address ("1200 Third Avenue ...").
2. **Amount column garbage:** clause numbers read as counts ("2.4 Bids", "16.1 a Bid"), and a year read as a count
   ("2026 Submit Proposals").
3. **Deadlines cut or broken:** "4:00" without "P.S.T. on November 20, 2026" (time zone not known), and line breaks
   inside values ("as\nsoon as practicable").
4. **List items under "The Authority reserves the right at any time:"** were typed as prohibitions ("not to award a
   contract", "to cancel or withdraw"). They are rights, so permissions.
5. **Party fragments from the code fallback:** "and", "or", "If the RFP", "Proposals that".
6. **Not fixed:**
   - The tender's closing date ("Tender closes at 12 noon on 2 March 2026") is only on the review list (title-block
     line, no modal).
   - "should" instructions are missing (known limit).
   - Fragments split at "and" ("and shall include the Supplier's successors", from a definition).
   - Issuer-process "will" sentences are kept ("the Authority will undertake due diligence").
   - One San Diego PDF line extracts as garbage characters ("Exhibits B Yȷå C").

**Fixes** (`cues.section_of`, `cues.COUNT`/`INT`, `cues.TIME`, `cues.deadline`/`amount`, `reqeval.cue_type` +
`parent_lead_in`):
- section skips lines repeated 3+ times, and numbered lines that are sentences, lead-ins (end with ":") or not
  1-2 digit clause numbers;
- a count is a whole number that is not a clause number or a year;
- time zones (P.S.T., EST, GMT ...) are part of a time;
- deadline and amount values are one line;
- an item with no modal of its own under a "reserves the right ...:" lead-in (found by position, or by clause number
  "5.13.6" -> "5.13") is a permission.

**Pool CV check** (replay of the same model answers, `runs/2026-12-05T01-48-48` before, `01-58-21` after):
- recall, precision, type, party, category and deadline are unchanged in every fold and type;
- false amounts 7 -> 5;
- sections missed 12 -> 10.

All kept. The code-party fragment filter (fix 5) cost one correct regulation party, so it is **not kept**
(`reqeval.PARTY_FILTER = False`).

After the fixes:
- Kempsey sections are the real ones ("1 INTRODUCTION", "2 PROCESS", "5 IMPORTANT NOTICES" ...).
- All 5.13.x and 5.16.x items are permissions, and no amounts are false.
- San Diego deadlines read "4:00 P.S.T. on November 20, 2026".

Tests: 255 pass, including 2 new Stage 14 tests.

### Demo
`DEMO.md` gives:
- the one command;
- the full Kempsey tender's output (time, the first 10 matrix rows with what is right and wrong in them, the review
  list, where the closing date sits);
- the honest accuracy table.

## Stage 15: what a bidder notices most (no-modal facts, recommendations, unreadable lines)

Every rule was decided by the pool CV keep-rule: mean F1 effect > 0, and no doc type loses more than 0.005.
The rules were checked with 4-fold CV on the 24 pool documents, paired against `M8c`, with the same model answers
replayed. Check and check2 are used now; nothing was decided on them.

### Rules and effects (pool CV, F1 effect of the rule)

| Rule | What it does | Effect | Decision |
|---|---|---|---|
| List runs (`rescue_list_runs`, spec flag `list_runs`) | keeps leaf items of a numbered or bulleted run under a must/shall lead-in (bare markers, short item titles, nested runs with an open-kinds stack) | **+0.016** (recall +0.03) | kept |
| Issuer "will" process (`cues.process_v2`, flag `process2`) | "the Authority/County/Panel will evaluate/assess/...", passive "bids ... will be evaluated" become traps | +0.001, every fold >= 0, precision +0.002 | kept |
| Key-date rows (`rescue_key_dates`, flag `key_dates`) | adds closing date, questions deadline, site visit, award and contract start lines as rows | 0.000 | **not kept as rows**; shown as a separate code-only Key dates block |
| "and" fragment (`AND_FRAGMENT`) | drops an and/or fragment whose head is not kept or is a trap | -0.000, recall -0.002 | not kept |
| Checklist/form items | "Read, complete and submit", tick lists, "Required documents" | covered by list runs (same structure); no separate rule | - |
| Roles tables (row = party, cells = duties) | - | the pool has no such table | no rule; a known gap |

Altogether, M8c (Stage 15) vs M8c-s14 is **+0.017 F1, recall +0.034** (tender +0.039, regulation +0.01).

**Product numbers** (pool CV, with the classifier): F1 **0.851 ± 0.010**, recall 0.842, precision 0.861, traps kept
22%, recall after review 0.889, review list 8.4%. B0 is F1 0.662. M8c without the classifier is F1 0.835. Stage 14
was F1 0.84 / R 0.81 / P 0.87.

### Recommendations
"Should" sentences stay out of the requirements count (gold rule). The dropped units with a recommendation cue
(`cues.recommendation`) and no review cue go to `requirements-recommendations.csv`, the run report and a
"Recommendations" box on the page. This is output only: the pool scores are unchanged (the list is built after
scoring decisions).

### Unreadable text
`cues.unreadable`: a replacement character, or any letter outside Latin, Greek and Cyrillic (PDF font garbage).
Kept facts with such quotes leave the matrix and go to the review list with `why="unreadable text"` and
cue "check the PDF". The 36 gold pages give 0 flags. Garbled lines are flagged only in the San Diego, Chino Hills
and Erie PDFs.

### Real runs
- Kempsey (30 s): 94 rows, 40 to check, 6 recommendations. Key dates: "noon on 2 March 2026 · Tender closes at 12
  noon on 2 March 2026". The closing date now shows at the top. In Stage 14 it was only on the review list.
- San Diego RFP (49 s): 128 rows. The 2 garbled rows moved to review as "check the PDF". 9 recommendations, 5 key
  dates, some of them line fragments. "Site Visit November 6-12" is missed because ranges are not read.
- The page was checked in the browser: the Key dates panel and Recommendations (6) are shown.

### check3: the next unseen set (frozen, not scored)
Pages 33-36, from `raw_check3/` (see SOURCES.md):

| Page | Type | Requirements | Traps |
|---|---|---|---|
| 33 | tender (Erie County RFP) | 74 | 12 |
| 34 | contract (UMass purchase-order terms) | 51 | 7 |
| 35 | policy (Nottingham information security) | 57 | 16 |
| 36 | regulation (34 CFR 99.31) | 29 | 6 |

That is 211 requirements and 41 traps. `validate_gold.py gold_v2` is OK, with 1,942 requirements and 479 traps
in 36 files. Open annotation call: "may be amended only by written agreement" was typed as an obligation (v2.3)
rather than a permission (v4 "may only"). Score this set once with `--check3` after the next changes; never tune
on it.

Tests: 258 pass, including 3 new Stage 15 tests.

## Stage 16: check3 scored once, dates, roles tables, a bigger pool

### check3 (4 unseen documents, pages 33-36; scored once, `runs/2026-12-05T02-27-13`)
First, the annotator's one open call was settled by the written rule alone, without seeing any model output. Under v4
"may only" is a permission, so on page 34 "may be amended only by written agreement" and "can be waived only by
written agreement" changed from obligation to permission. A scan of all four files found no other case. Then
`reqeval B0 P15 --check3`. P15 is the exact product as shipped: M8c with the Stage 15 rules, and the classifier
`models/req-classifier.json` trained on 28 documents.

| | Recall | Precision | F1 | Traps kept | Recall after review | Review list | Type | Party (combined) | Category (model) | Deadline |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 | 0.536 | 0.904 | 0.673 | 29% | 0.654 | 9% | 0.90 | - | - | 2/13 |
| **P15** | **0.640** | **0.860** | **0.734** | 24% | **0.839** | 13% | 0.88 | 0.58 | 0.67 | 3/16 |

Per page (P15 recall): Erie tender 0.49, UMass PO 0.90, Nottingham policy 0.65, 34 CFR 99.31 0.55. 52 of the 76
misses have no modal verb. **The pool estimate (0.85) is about 0.1 F1 above the newest unseen set.** check3 is now
used and must not be scored again as a test.

### Key dates and deadline v3 (`cues.DEADLINE_VERSION = "v3"`, the default)
- What v3 adds: date ranges ("November 6-12, 2026", "6–12 Nov 2026", "April 6 through April 10"), dates without a
  year when the month is Capitalised or in CAPITALS ("March 19 at 5:00 PM"), and a weekday in front of a date.
- Effect on the pool gold:
  - 2 of 1,318 requirement quotes get a different deadline, and both now equal the gold ("19 to 25 July 2027",
    "Thursday, March 27, 2025 Time: 2:00 P.M.").
  - Paired replay CV: no change to F1 or deadline hits (`runs/2026-12-05T02-28-52`). The two pairs are not credited
    pairs.
- Effect on the full raw tenders, by eye (key-dates block v2 vs v3):
  - San Diego gains the site visit "November 6 through November 12".
  - Chino Hills keeps the weekday.
  - Nothing is lost in any of the 8 tenders.
- Kept.

### Pool grown to 27 documents (split `pool2`, pages 37-39; `raw_pool2/SOURCES.md`)
- **The three documents:**
  - 29 CFR 1910.1030(d): nested (d)(3)(ix)(D)(4)(i) lists; 85 requirements, 5 traps.
  - GOV.UK Data ownership model: roles table and RACI matrix; 89 requirements, 9 traps.
  - NSF 25-518 sections IV-V: "should"-worded instructions; 30 requirements, 31 traps.
- **Sources:** text read in the browser from public-domain and OGL pages. No files were downloaded.
- **The SLA contract was not collected.** Every example found is a PDF or Word attachment or has unclear copyright,
  so getting one needs a file download.
- **Annotation:**
  - GUIDELINES gained Clarifications v5 (roles tables, RACI rows, no repeated quotes) before any annotation or run.
  - Two fresh annotators did the gold; neither saw any model output.

### Pool CV, 27 documents (`runs/2026-12-05T02-48-27`, replay; the three new pages run live once in `02-41-12`)

| run | F1 | Recall | Precision | Recall after review | Review list |
|---|---|---|---|---|---|
| B0 | 0.651 ± 0.055 | 0.525 | 0.864 | 0.688 | 13% |
| M8c without the roles rule | 0.802 ± 0.070 | 0.757 | 0.859 | 0.879 | 10% |
| M8c (with the roles rule) | 0.844 ± 0.014 | 0.821 | 0.870 | 0.893 | 10% |
| **C2or = product** | **0.859 ± 0.013** | **0.848** | **0.870** | **0.895** | **9%** |

**Roles-table rule** (`reqeval.roles_tables`, `roles_table_facts`; spec flag `roles_table`, ablation `M8c-rt`):
- **What it detects:** lines with " | " cells, 3 or more rows, and a header of short party names. "roles" when the
  body cells are duty phrases; "raci" when they are only R/A/C/I letters.
- **What it does:** each duty cell becomes one obligation, quoted as the cell, with the column's party. Cells
  starting "Not / Typically / Focus is" are skipped. Each RACI row becomes one obligation of the parties marked R
  or A. Kept unit fragments inside the table are replaced.
- **Effect:** F1 +0.043; the only type affected is policy (+0.128). Page 38 recall goes from 0.06 to 0.91.
- **Kept**, under the keep rule.
- **Caveats:**
  - It was measured on one document.
  - That document's gold follows v5, written together with the rule.
  - It fires on no other page of the 39.
- **In the product:**
  - stage2 drops the sentence splitter's fragments of table rows (label "table row") and adds one matrix row per
    cell, with its party.
  - On the roles document: 84 rows (Data owner 39, IAO 36, both 3).
  - "Ownership scope" cells (scope, not duty) are still listed.

Tests: 260 pass, including 2 new Stage 16 tests. An old test now restores the deadline version to the default
instead of a hard-coded "v2".

## Stage 17: pool miss analysis, two small rules, how many documents each rule rests on

### Miss analysis (27-document pool only, product C2or, `runs/2026-12-05T02-48-27`; check sets not used)
The 230 misses, sorted by structure (`scripts/miss_classes.py` rules: modal word, "Label: value", legal-effect
verbs, leading condition, leading command verb, length):

| Class | Misses | Where |
|---|---|---|
| other sentence with no modal ("grants no license", "reserves the right ... should such bidder", "consent to disclose") | 86 | spread over all types |
| has a modal (model label, type or splitting miss; many list lead-ins "Bids shall remain valid until:") | 72 | spread |
| short fragment (the gold quote is part of a unit: "are exclusive of taxes.") | 36 | spread |
| command verb at the start ("Provide proof of application.", "Mark each sheet ...") | 22 | tender 8, roles page 6, policy 5, regulation 3 |
| leading condition ("If you experience difficulty ..., contact ...") | 9 | |
| legal-effect clause ("become the property of", "are deemed delivered") | 4 | |
| label line with a date (title block) | 1 | |

The pool has almost none of the title blocks and form checklists that dominate the check3 misses (Erie). Those
patterns cannot be measured on the pool until it holds such documents, so no rule for them was tried.
No cue phrase covers more than a few misses ("prior to / before / within" 34, all others ≤ 6).

### Rules tried (pool CV, paired against M8c, replay)
| Rule | Effect | Fires on | Decision |
|---|---|---|---|
| Command-verb units (`rescue_imperatives`, flag `imperative`): a unit starting Submit / Provide / Include / Mark / ... / Do not / Never is an obligation (prohibition for the negative ones), except lead-ins, headings, < 3 words and how-to steps (click / tab / link / page) | F1 +0.004 (every fold ≥ 0; policy +0.004, regulation +0.008, tender +0.005, contract 0), recall +0.007, precision 0.000 | 8 docs | kept |
| "Do not / Never / Avoid / Refrain from" at the start types a unit as a prohibition (`NEG_IMPERATIVE`, ablation `M8c-ni`) | type accuracy 0.922 -> 0.923, F1 0 | 1 doc | kept (it restates the annotation rule), **weakly supported** |

**Product (C2or), 27 documents:** F1 **0.860 ± 0.013**, recall 0.851, precision 0.870, recall after review 0.896,
review list 8.6% (`runs/2026-12-05T17-18-45`).

### How many pool documents each kept rule fires on
A rule "fires" on a document when switching it off changes that document's output: kept set, misses, false
positives, types, fields or review list (`scripts/fire_count.py`, ablations replayed in
`runs/2026-12-05T15-34-33` and `17-18-45`).

| Rule (ablation) | Fires on | Kept set changes on | Support |
|---|---|---|---|
| keep shall/must units the model dropped (`M8c-strong`) | 27 | 27 | broad |
| classifier OR (`C2or` vs M8c) | 27 | 19 | broad |
| trap rules (`M8c-traps`) | 19 | 19 | broad |
| review list v2 (`M8c-rv1`) | 15 | 0 (review list only) | broad |
| party list v2a (`M8c-p1`) | 12 | 0 (party only) | broad |
| list runs (`M8c-lr`) | 11 | 11 | broad |
| list-item rescue (`M8c-lists`) | 10 | 10 | broad |
| command-verb units (`M8c-imp`) | 8 | 8 | moderate |
| issuer "will" process traps (`M8c-pw`) | 3 | 3 | thin |
| **roles tables (`M8c-rt`)** | **1** | 1 | **weakly supported** |
| **"Do not" -> prohibition (`M8c-ni`)** | **1** | 0 (type only) | **weakly supported** |
| **deadline v3 (`M8c-dl2`)** | **0** scored outputs | 0 | **weakly supported**: rests on 2 gold deadlines and a by-eye check of 8 raw tenders |

Not measured by ablation (no switch, or not scored): the Stage 14 "reserves the right:" permission typing, the key
dates block, recommendations, the unreadable-text check (0 pool documents have unreadable text).

Rules on ≤ 2 documents may be fitting one document; they are kept only because they restate a written annotation
rule and cannot change other documents. Treat their gains as unproven until an unseen set exercises them.

Tests: 261 pass, including 1 new Stage 17 test.

## Stage 18: sub-causes of the modal and fragment misses, full-duty lead-ins, title-block pool page, check4 (2026-12-05)

### Sub-causes of the misses (C2or, 27 pool documents, `runs/2026-12-05T17-18-45`, `scripts/miss_subcauses.py`)
The script re-sorts the misses with its own tests, so its groups differ a little from Stage 17's (it finds 71
modal misses, not 72, and counts every no-modal miss of ≤ 8 words as a fragment: 43, not 36).

| Sub-cause (in test order) | modal misses | fragments |
|---|---|---|
| boundary: a false positive covers ≥ 50% of the gold words (our unit is split or cut differently) | 14 | 6 |
| lead-in ending ":" ("Bids shall remain valid until:") | 11 | 1 |
| mid-sentence piece (starts lower case or with and / or / which / that / to ...) | 13 | 22 |
| a code trap rule drops it (consequence, heading) | 2 | 3 |
| the unit is dropped by the model label (no structural reason) | 31 | 11 |
| **total** | **71** | **43** |

- **Mid-sentence pieces** are mostly a second clause of a sentence whose first clause *was* found: of the 96
  lowercase / joiner-start misses, 74 share their sentence with a found gold quote, 12 are the only gold quote in
  the sentence, 2 share it with another miss, and 8 had no matching sentence. One kept unit credits only one gold quote, so
  the second clause counts as missed. The fix would be a clause split; the one we have (`chunker.CHAIN_SPLIT`,
  run `M8c+chains`) was dropped in Stage 11 (F1 -0.001 on 24 docs). A re-test on 27 documents needs new model
  labels for the new units, and **LM Studio was not running** this stage, so it was not re-tested.
- **Lead-ins:** the pool's gold is split on modal lead-ins. Of 38 lead-ins with shall/must ending ":", 17 are gold
  requirements and 21 are not (18 neither, 3 traps), so "keep every shall/must lead-in" would be roughly neutral.
  The gold ones state a whole duty before the list ("Contaminated sharps shall be discarded immediately ... in
  containers that are:"); the others are bare ("These containers shall be:", "Your organisation must:", "The notice
  shall include the following:").
- **Model-label drops** (31 modal) have no shared structure: "will" statements read as background, conditional
  "may", "It is expected that users will ...". No general rule found.

### Rule tried (pool CV, paired against M8c, replay of `runs/2026-12-05T17-18-45/calls.jsonl`; `runs/2026-12-05T17-29-14`)
| Rule | Effect | Fires on | Decision |
|---|---|---|---|
| Full-duty lead-in (`reqeval.full_lead_in`, flag `lead_keep`, ablation `M8c-lk`): `rescue_strong` also keeps a shall/must unit ending ":" when 5+ words follow the last shall/must, not counting "the following", "at (a) minimum", "at least", "in particular", "also" | F1 +0.003 ± 0.002 (every fold ≥ 0; policy +0.004, regulation +0.010, tender -0.001, contract 0), recall +0.007, precision -0.002, review list -0.5 pt | 11 docs | **kept** |

**Product (C2or), 27 documents:** F1 **0.862 ± 0.011** (was 0.860), recall 0.856, precision 0.868, recall after
review 0.896, review list 8.2%. M8c 0.849.

### Pool gap: title blocks (page 40, split `pool3`)
A UK "Find a Tender" UK4 tender notice is an HTML notice form: labelled fields with the deadlines, dates and values
on their own lines, which is the title-block pattern the pool lacked. Page 40 (North Northamptonshire Council,
void-property cleaning, ~0.5k words, OGL v3; `raw_pool3/SOURCES.md`) is now in the pool (`POOL` has `pool3`),
with gold from a fresh annotator. **It is not yet scored:** pool CV with page 40 needs model labels for its units,
and LM Studio was not running. The rules were not tuned on it.

### check4 (pages 41-44): HTML-only unseen set, frozen
Collected after the pool changes above, from HTML pages read in the built-in browser (no downloads, no Firecrawl);
`raw_check4/SOURCES.md`:

| page | type | source | licence |
|---|---|---|---|
| 41 | regulation | UK Public Contracts Regulations 2015, regs 84 and 86 (legislation.gov.uk) | OGL v3 |
| 42 | policy | GOV.UK Government Security Classifications, Guidance 1.1 Working at OFFICIAL | OGL v3 |
| 43 | contract | FAR 52.212-4 commercial contract terms, (a)-(m) (acquisition.gov) | public domain |
| 44 | tender | Find a Tender UK4 notice, standby generators and UPS maintenance (West Yorkshire Combined Authority) | OGL v3 |

An HTML tender was found, so the set has 4 documents. The tender is a short notice form (its tender pack is an
attachment, not read), from the same site as page 40, so the two share a layout. Gold by two fresh annotators who
read only GUIDELINES.md and their own pages. Score once with `reqeval P15 ... --gold gold_v2 --check4` (P15 or
the product of that day), never tune on it. Not scored yet (LM Studio not running).

The SLA document stays parked (no real SLA found as HTML; no file downloads).

### Gold for pages 40-44, and Clarifications v6
Three fresh annotators (page 40; pages 41-42; pages 43-44) read only GUIDELINES and their pages. Two of them read
the same notice-form field ("Tenders may be submitted electronically" / "Yes") two ways: a permission on page 40,
a heading trap on page 44. Before any model run on these pages, **Clarifications v6** settled it in GUIDELINES:
- a form field is read as "label: value" and quoted as label + value; deadline fields are schedule obligations,
  cue-word fields are typed by the cue, informational fields are neither requirement nor trap, a cue-word label
  with no value of its own is a heading trap;
- a quote appears only once per gold file (prose, list items and cells too), replacing the old "repeated
  requirement -> two items" line.
A fourth annotator applied v6 by rule to pages 40-44. Only page 44 changed: two permissions added, two heading traps
and one estimated-dates trap removed, a heading trap added, the "See Tender Pack" fields requoted with their labels.
Pool page 23 had one repeated quote; its second copy was removed. (check2's page 32 has 3 repeats and stays as
scored.)

| page | split | requirements (obl / perm / proh) | traps |
|---|---|---|---|
| 40 | pool3 | 6 (4 / 2 / 0) | 7 |
| 41 | check4 | 31 (27 / 4 / 0) | 12 |
| 42 | check4 | 56 (38 / 14 / 4) | 22 |
| 43 | check4 | 56 (44 / 10 / 2) | 3 |
| 44 | check4 | 16 (11 / 5 / 0) | 8 |

gold_v2: 44 files, 2,310 requirements, 576 traps. **check4 is frozen from here.**

Re-scored after the page 23 change (replay, `--pool27` = the 27 documents with logged answers,
`runs/2026-12-05T17-40-25`): B0 0.651, M8c 0.849, **C2or 0.862 ± 0.011**, unchanged to three decimals.

Rule points the annotators left open (for a later clarification, not applied): a lead-in that is also a duty
(84(1)); very short quotes from alternative sub-items ("the name of the tenderer"); "such as" lists under a lead-in;
imperative bullets in a table the page calls "recommended"; "can only" / "is at the discretion of" typing; deadlines
taken from a list item; retention periods as deadlines; categories for statutory reporting duties.

Tests: 262 pass (1 new Stage 18 test).

## Stage 18b: page 40 in the pool CV, the chain split re-tested, check4 scored once (2026-12-05, LM Studio back)
LM Studio: qwen2.5-3b-instruct, 8 parallel, context 8,192 (each prompt is one unit, so this is enough).

### Pool CV, 28 documents (page 40 added), `runs/2026-12-05T17-43-18`
Replay of `runs/2026-12-05T17-40-25/calls.jsonl` (M8c answers); page 40 and the chain-split units ran live.

| run | F1 (4 folds) | recall | precision | recall after review | review list |
|---|---|---|---|---|---|
| B0 (regex) | 0.650 ± 0.056 | 0.525 | 0.861 | 0.682 | 12.7% |
| M8c | 0.847 ± 0.013 | 0.831 | 0.866 | 0.892 | 9.5% |
| **C2or (product)** | **0.860 ± 0.012** | 0.856 | 0.865 | 0.897 | 8.4% |

Page 40 (title-block notice form): M8c and C2or recall 5/6, precision 0.64 / 0.58. They miss the "Languages that
may be used for submission / English" field and keep the Council's own scope sentences ("The Council requires a
specialist contractor ...", background traps), 3-4 of its 7 traps.

### Chain split re-tested on 28 documents (`M8c+chains`, same run)
Target: the 74 second-clause misses. Effect against M8c: F1 **-0.002 ± 0.004** (folds -0.008..+0.004), recall
+0.002, precision -0.005; regulation -0.006, tender -0.003, contract and policy 0. **Dropped again**: the newer rules
do not change the Stage 11 result. The split cuts many sentences whose pieces the gold does not list separately, and
recovers only a few second clauses.

### check4 scored once (`runs/2026-12-05T17-45-23`; `reqeval B0 P18 --gold gold_v2 --check4`)
P18 = the product on the day: P15 settings (classifier as shipped, trained on pages 01-28) with the Stage 16-18
code defaults.

| run | recall | precision | F1 | type right | traps kept | recall after review | review list | party | category | deadlines |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 (regex) | 0.421 | 0.848 | 0.563 | 0.94 | 17.8% | 0.491 | - | - | - | 3/5 |
| **P18** | **0.730** | **0.840** | **0.781** | 0.888 | 8.9% | 0.761 | 18 of 393 units (4.6%) | 71% | 60% | 7/10 |

| page | P18 recall | precision | F1 | misses (no modal) | false positives |
|---|---|---|---|---|---|
| 41 regulation (UK PCR 2015) | 0.677 | 0.688 | 0.682 | 10 (10) | 10 |
| 42 policy (GOV.UK OFFICIAL) | 0.589 | 0.921 | 0.719 | 23 (21) | 3 |
| 43 contract (FAR 52.212-4) | 0.839 | 0.828 | 0.833 | 9 (7) | 10 |
| 44 tender (Find a Tender notice) | 0.938 | 0.955 | 0.946 | 1 (0) | 1 |

What the misses are (read after scoring; nothing below was used to change the product):
- **Dash lead-ins** (pages 41, 43): UK statutory and FAR lists open with "...shall include at least the
  following:—" or "An invoice must include-". The list rules look for a lead-in ending ":", so the noun-phrase list
  items ("the criteria for the award of the contract;", "Name and address of the Contractor;") are missed: 16
  of the 43 misses. The lead-ins themselves, and alternative / exemption items, show up as false positives.
- **The policy's two-column handling table** (page 42): clauses inside cells ("can be discussed freely", "but be
  aware of whether you can be overheard ...", "Only discuss on corporate devices ...", "Risk assess before ...").
  21 misses; the review list caught 2.
- **Paragraph label lines** kept as rows (page 43: "(k) Taxes.", "(1) Items accepted.", "(l) Termination for the
  Government's convenience.").
- "will" process statements by the issuer ("The Government will make payment ...") and a legal-effect clause
  ("The contract price includes all applicable ... taxes") missed.

Compared with check3 (F1 0.73), check4 is a little higher, mostly from the tender notice (0.95). The pool estimate
(0.86) is still about 0.08 above the unseen result.

Candidate for next work (pool first, never check4): treat a line ending in ":—", "—" or "-" after a shall/must
lead-in like ":" in the list rules. The pool's 29 CFR pages use "—" too, so the pool can test it.

## Stage 19: the check4 ideas decided on the pool, two pool pages, check5 (2026-12-05)
Guard from the parent: the ideas below came from reading the check4 misses, so check4 cannot confirm them. Each is
decided on the pool CV keep rule with fire counts, marked **idea from check4**, and check5 (collected after the
decisions) is their first real test.

### What the 28-document pool had (looked before writing any rule)
- **Dash lead-ins** (":—", "—", "-" after shall / must): only 3 lines, all definition lead-ins. The pool could not
  test the idea, so two pool pages with dash lists were added (**pool4**, `raw_pool4/SOURCES.md`, fresh-annotator
  gold, not from the check4 documents): 45 UK Management of Health and Safety at Work Regulations 1999 (regs 3, 5, 8,
  10; 30 requirements / 3 traps) and 46 FAR 52.222-50 (b)-(g)(1) (27 / 10).
- **Paragraph label lines** ("(k) Taxes.": a short title-case label + period, no verb): 20 in the pool, none gold, 2
  kept as false positives (page 22).
- **Issuer scope sentences** ("requires a specialist contractor", "is seeking"): 6 sentences in the pool, **4 of
  them gold requirements**. Not safe to widen the issuer-"will" trap to them: **not implemented**.
- **Two-column label | text table cells**: no such table in the pool and no pool page was found for it. **Not
  implemented, untested** (the roles-table reader stays as it is).

### Rules (both on by default; `dash_lead` / `label_heading` flags; ablations M8c-dash, M8c-lbl)
- `ends_lead()` (reqeval.py): a unit ending ":—", "—" or "-" (after a lowercase letter or ")") that has a duty cue
  (shall, must, required, the following, includ-, agree to) and is not a definition counts as a lead-in, the same as
  ":". All the list rules call it instead of `endswith(":")`.
- `cues.is_para_label()`: "(k) Taxes." style lines (label ≤ 4 characters, ≤ 5 title words, period, no verb) are
  heading traps, but only outside a list (inside a list "(a) Submit two copies." stays a list item).

### 30-document pool CV (`runs/2026-12-05T17-55-02`; replay of the M8c log, pool4 live)

| run | F1 (4 folds) | recall | precision |
|---|---|---|---|
| B0 | 0.634 ± 0.064 | 0.512 | 0.842 |
| M8c | 0.843 ± 0.018 | 0.836 | 0.852 |
| **C2or (product)** | **0.855 ± 0.015** | 0.859 | 0.853 |

| rule (idea from check4) | F1 effect (folds) | by type | fires on | keep? |
|---|---|---|---|---|
| dash lead-ins | +0.006 ± 0.009 [0.000..0.022] | regulation +0.019, tender +0.003, contract +0.001, policy 0 | 3 of 30 docs (05, 45, 46) | yes, **thin**: 2 of the 3 docs were added for it; page 45 recall 11/30 -> 24/30 |
| paragraph labels | +0.001 ± 0.000 | regulation +0.005, others ≤ +0.001 | 6 of 30 docs (05, 12, 14, 22, 45, 46) | yes (precision +0.003, small) |

The pool estimate drops from 0.860 (28 docs) to 0.855: pool4 is hard for the product (M8c precision 0.66 there:
dash-list alternatives and exemptions kept as requirements).

### check5 (pages 47-50): HTML-only unseen set, frozen before scoring
`raw_check5/SOURCES.md`: 47 EU GPSR 2023/988 Arts 9 and 11 (regulation), 48 the Civil Service code (policy), 49
DFARS 252.204-7012 (b)-(l) (contract), 50 a Find a Tender UK4 notice, Homes England Moorfoot development partner
(tender; mostly issuer process text, a precision test). Read in the built-in browser; no download, no Firecrawl.
The NIH NOFO tried first sat behind a bot challenge and was skipped. Gold by two fresh annotators (GUIDELINES.md and
their own two pages only). Scored once with P19 (= P18 + the two Stage 19 rules, classifier as shipped) and B0.

Gold (frozen before scoring; sha256 kept in the session scratchpad): 47 = 50 requirements (48 obligation / 1
prohibition / 1 permission) / 2 traps; 48 = 37 (26 / 10 / 1) / 19; 49 = 30 (25 obligation / 1 prohibition / 4
permission) / 4; 50 = 13 (6 obligation / 7 permission) / 21. gold_v2: 50 files. Points the annotators found unclear
(no rule changed, recorded for a later Clarifications pass): one modal with two "that" objects or two verbs
(obligations split by v3, prohibitions kept whole by v4); exemption sentences ("That requirement shall not apply
where ...") typed as permissions; retention periods anchored to an event as deadlines; an informational notice field
with "will" listed as a background trap although v6 says neither; "The Commission shall ensure ..." (issuer
"shall") kept as an obligation.

### check5 scored once (`runs/2026-12-05T18-07-34`; `reqeval B0 P19 --gold gold_v2 --check5`)

| run | recall | precision | F1 | type right | traps kept | recall after review | review list | party | category | deadlines |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 (regex) | 0.531 | 0.753 | 0.623 | 0.96 | 47.8% | 0.762 | 15% | 70% | 59% | 6/19 |
| **P19** | **0.738** | **0.879** | **0.802** | 0.96 | 15.2% | 0.777 | 42 of 273 units (15%) | 76% | 66% | 10/29 |

| page | P19 recall | precision | F1 | misses (no modal) | false positives |
|---|---|---|---|---|---|
| 47 regulation (EU GPSR) | 0.900 | 0.980 | 0.938 | 5 (4) | 1 |
| 48 policy (Civil Service code) | 0.378 | 0.737 | 0.500 | 23 (21) | 5 |
| 49 contract (DFARS 252.204-7012) | 0.867 | 0.879 | 0.873 | 4 (1) | 4 |
| 50 tender (Find a Tender notice) | 0.846 | 0.733 | 0.785 | 2 (1) | 4 |

The two check4 ideas on check5: the dash lead-in rule fired on 2 lines (DFARS "the Contractor shall—" and "is
authorized to be released outside of DoD—"); DFARS recall 0.87 with one dash-list item missed and the bare lead-in
fragment "and shall include, at a minimum" kept as a false positive. The paragraph-label rule fired on 1 line
("(c) Cyber incident reporting requirement."). Too few firings to confirm or refute either rule; they did no visible
harm.

What the misses are (read after scoring; nothing was changed):
- **Unbulleted list items** (page 48, 21 of 23 misses): the Civil Service code's "You must:" / "You must not:" lists
  lost their bullets in the HTML text, so each item is a bare line with no end punctuation. The lines run together
  into long units, and the gold also splits items like "keep accurate official records and handle information ..."
  into two (v3). This is the same family as the check4 policy table: list structure the text does not mark.
- EU GPSR (page 47): second clauses after "and" in a list item ("draw up ... and make that documentation available
  ..."), the known second-clause miss.
- Tender (page 50): issuer process sentences ("Homes England will proceed with ...", "Suppliers ... will be issued
  with ...") kept, and the "Languages that may be used for submission: English" field missed again (as on page 40).

Compared with check4 (0.78) and check3 (0.73), check5 is 0.80; the pool estimate (0.855) is again about 0.05-0.08
above the unseen result. Without page 48, check5 would be about 0.89 (recall 0.88, precision 0.91): one document type with unmarked lists decides most
of the gap.

Candidate for next work (pool first, never check5): bare-line lists after a "You must:" style lead-in (each
following non-empty line up to the next blank or heading as an item). The pool's policies need checking for such
lists before any rule.

## Stage 20 (2026-12-05): list structure kept at cleaning, rule budget, consolidation, check6

### 1. List markers kept by the cleaner (idea from check5)

Page 48's bare-line lists were an extraction loss, not a missing list rule. Fixed at the source in `cleaner.py`
(`KEEP_LISTS = True`; `False` restores the old readers):
- basic HTML reader: each `<li>` becomes its own line starting "- ", nested items indented two spaces per level;
- trafilatura: already wrote each `<li>` as a "- " line (checked); unchanged;
- PDFs: a line-start bullet glyph (Symbol/Wingdings private-use bullets, hollow/square bullets, arrows, ticks)
  becomes "•", so the existing list rules see it;
- `tidy` keeps the indent of a nested list mark.

Finding: the product cleaner was not what lost page 48's bullets. The check sets and pool2 were collected as
browser innerText (no markers), so the raw files themselves had none. I re-collected the list markers for the two
pool docs whose source HTML has `<li>` lists (pool 38 GOV.UK data ownership model: 31 items; pool 39 NSF 25-518:
4 items) and rebuilt all pages. check4/check5 raw files stay as frozen. From check6 on, collection keeps `<li>` as
"- " lines.

Gold check after re-cleaning all 50 pages: validator OK, **0 gold quotes broke**. Pages that changed: 15 (PDF
glyphs), 38, 39.

Pool CV (paired, same folds, replayed model calls; `runs/2026-12-05T18-15-49` against `runs/2026-12-05T17-55-02`):

| run | before | after |
|---|---|---|
| C2or (product) | 0.855 ± 0.015 | 0.857 ± 0.013 (+0.002) |
| M8c | 0.843 | 0.844 |

By type: policy +0.007, tender −0.001, contract and regulation 0. Page 38 recall 0.91 → 0.97; page 15 precision
0.72 → 0.68 (one more trap kept). Fires on 3 docs, two of them through the re-collection: **kept, weakly
supported**; the real test is check6, whose sources were collected with markers.

### 2. Rule budget (README)

README now has a "Rule budget" table: unseen F1 per check set (product and regex) next to the pool F1 at the time.
Pool F1 rose 0.82 → 0.86 across check..check5 while unseen F1 stayed in 0.73-0.80; product minus regex on unseen
sets moved +0.16, +0.10, +0.06, +0.22, +0.18. The recent rules (each on 1-3 docs) are not visible in unseen
numbers yet; the gap between pool and unseen (0.05-0.12) is the honest error bar.

### 3. Consolidation (no new rules)

Removed experiment switches for rules that were dropped: chain split (`CHAIN_SPLIT`, `BE_CHAIN`, `BE_ITEM`,
`SEMI_VERB`, `chains=`), the and-fragment trap filter (`AND_FRAGMENT`), the party filter (`PARTY_FILTER`), review
cue v1 (`REVIEW_VERSION`) and their specs (`M8c-af`, `M8c+chains`, `M8c-rv1`). Deadline v2/v3 and party_list v1
stay (they are documented ablations).

Product vs scored spec: `run`/the page wrote rows through `job.checks.keep`, which drops lead-ins the classifier OR
step had kept, so the product had one row fewer than P19 on page 47 ("Where a manufacturer considers ... shall
immediately:"). Now in `stage2.run_method` the requirements rows are exactly the facts the scored spec keeps.
Replaying P19's model answers through `runner.run_documents`: page 47 49 rows, page 50 15 rows, both equal to P19
(before: 48 on page 47). Run/page defaults checked against README's settings table (`config.py`): workers 8,
classifier on, category model on, vault off, prelabel strong on. pytest 264 passed.

### 4. check6 (HTML sources with list markers; `raw_check6/SOURCES.md`)

Collected after items 1-3 were done, from HTML through the built-in browser, with each `<li>` saved as a "- " line:
21 CFR Part 11 (Cornell LII), GOV.UK Supplier Code of Conduct, FAR 52.203-13 (acquisition.gov), Innovate UK
competition 2624 brief, Eligibility tab. NSF showed a bot check (not used). Two fresh annotators (51-52, 53-54) read
only GUIDELINES.md and their pages: 190 requirements and 44 traps. Validator OK (54 files). Frozen before scoring
(sha256 of the 4 gold files and 4 pages in scratchpad `check6_gold_freeze.sha256`).

Scored once (`runs/2026-12-05T18-32-25`; `reqeval B0 P20 --gold gold_v2 --check6`):

| run | recall | precision | F1 | type right | traps kept | recall after review | review list | party | category | deadlines |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 (regex) | 0.411 | 0.848 | 0.554 | 0.92 | 25.0% | 0.658 | 64 of 296 (22%) | 58% | 22% | 0/10 |
| **P20** | **0.732** | **0.795** | **0.762** | 0.90 | 20.5% | 0.811 | 31 of 311 (10%) | 50% | 56% | 5/21 |

| page | P20 recall | precision | F1 | misses (no modal) |
|---|---|---|---|---|
| 51 regulation (21 CFR 11) | 0.907 | 0.951 | 0.928 | 4 (4) |
| 52 policy (GOV.UK supplier code) | 0.549 | 0.875 | 0.675 | 23 (15) |
| 53 contract (FAR 52.203-13) | 0.903 | 0.674 | 0.772 | 3 (3) |
| 54 tender (Innovate UK brief) | 0.677 | 0.733 | 0.704 | 21 (14) |

What the errors are (read after scoring; nothing was changed):
- **Policy prose without modals** (page 52): "We expect suppliers to ...", "We will work constructively ...", series
  continuations ("establish trust with ..."). Same policy weak spot as check4/check5, now without any list problem:
  the policy simply states duties as expectations.
- **Carve-out lists and bare lead-ins** (page 53 precision 0.67): the items under "It does not require-" were kept
  as prohibitions, and bare dash lead-ins ("(2) The Contractor shall-") were kept as rows; the gold counts the
  items, not the lead-in fragment. Same as check5's "and shall include, at a minimum". The dash lead-in rule
  (idea from check4) makes the items visible but leaves the fragment row.
- **List markers on check6** fired on one document (page 54, 20 "- " lines; the regulation and contract use
  lettered paragraphs, the policy has no lists). Dated and funding-cap items were found; lists of organisation
  types (alternatives after "must be a UK registered:" and a second similar list) were partly missed and partly
  over-listed. No net verdict on the rule from one document.
- Party right 50% (check5 76%): the annotators gave list items the lead-in's party and named "you" as "Applicant";
  the product leaves many of these empty. A guideline gap as much as a product gap (annotator notes list it).

Rule budget: check6 0.76 (regex 0.55, +0.21) against pool 0.86. The unseen range stays 0.73-0.80 over six checks;
the product-minus-regex gap stays large (+0.06 to +0.22). Candidates for later (pool first, never check6): drop a
bare dash lead-in fragment as its own row when its items are kept; "we expect X to" in policies as an obligation cue
(needs the pool's policies checked first).

## Stage 21 (2026-12-05): the classifier on 50 documents (data instead of hand rules)

Hand rules are paused: six unseen checks sit at 0.73-0.80 whichever small rules were added (README rule budget).
**Parked candidates** (not built; pool first if ever): (1) drop a bare dash lead-in fragment ("(2) The Contractor
shall-") as its own row when its items are kept (check5/check6 contract false positives); (2) "we expect X to ..."
in policies as an obligation cue (check6 page 52).

Setup: `--all50` = every gold document except check6 (pages 01-50; the earlier check sets were scored once each
and are now training data too), 5 folds stratified by doc type (`reqeval.CV_K` = 5 for ALL50). Model label answers
replayed from earlier runs (pool, check..check5), missing prompts sent live. Unit-level experiments without the LLM:
`python -m slmresearch.clfexp` (learning curve, input variants, type / category heads).

Runs: `runs/2026-12-05T18-39-10` (M8c, C2or, C1, C2orF), `runs/2026-12-05T18-43-14` (variants and learning curve,
paired against C2or; `clfexp-unit-level.md` there is the unit-level report). 50 documents, 4,893 units, 2,398 of
them match a gold requirement.

### 1. The classifier on 50 documents (5-fold CV)

| run | F1 folds | recall | precision | traps kept | effect vs M8c (F1, by type) |
|---|---|---|---|---|---|
| M8c (label job + rules, no classifier) | 0.818 ± 0.036 | 0.795 | 0.843 | 20.7% | - |
| **C2or (product: + classifier "or", P >= 0.8)** | **0.832 ± 0.028** | 0.824 | 0.843 | 22.3% | +0.015 (contract +0.030, policy +0.013, regulation +0.013, tender −0.001); keep |
| C1 (classifier alone, no label job) | 0.806 ± 0.034 | 0.830 | 0.786 | 37.6% | −0.012 (tender −0.067, policy −0.033) |

The Stage 12 decision holds on 50 documents: "or" adds recall at no precision cost; the classifier alone keeps
too many traps.

**Learning curve** (each fold's classifier trained on n of the 40 other documents):

| training docs | unit AUC | unit AP | recall at P >= 0.8 (unit) | C2or F1 (end to end) | C2or minus M8c | C1 F1 |
|---|---|---|---|---|---|---|
| 5 | 0.821 | 0.790 | 0.06 | - | - | - |
| 10 | 0.834 | 0.808 | 0.15 | 0.824 | +0.007 | 0.793 |
| 20 | 0.847 | 0.828 | 0.25 | 0.828 | +0.011 | 0.801 |
| 30 | 0.855 | 0.837 | 0.31 | 0.830 | +0.013 | 0.806 |
| 40 | 0.857 | 0.840 | 0.33 | 0.832 | +0.015 | 0.806 |

(Unit columns: mean of 5 document draws, sd ≤ 0.01; end-to-end: one draw.) The curve still rises but flattens:
+0.004 F1 from 10 to 20 documents, +0.002 per 10 after that; unit AP +0.003 from 30 to 40. Extrapolating
(roughly log-linear), another 40 labelled documents (to ~90) would add about +0.003 to +0.005 F1 to C2or. **More
labelled documents are not the big lever** for this classifier: worth it only as a by-product (each new check set
adds 4), not as an annotation campaign. The classifier alone (C1) is flat from 30 to 40.

### 2. Two cheap upgrades (not kept)

| variant | unit AUC | unit AP | recall at P >= 0.8 | C2or F1 effect | C1 F1 effect |
|---|---|---|---|---|---|
| ctx: + previous unit and lead-in embeddings | 0.862 | 0.844 | 0.36 | +0.000 (contract −0.003) | +0.004 |
| feats: + 0/1 features (modal, deadline, list item, lead-in modal, section type, ...) | 0.892 | 0.881 | 0.52 | −0.007 (all types lose) | +0.003 |
| both | 0.897 | 0.886 | 0.53 | −0.004 (contract −0.007, policy −0.007) | +0.009 |

The features make the classifier much better on its own units (AP +0.04), but in the product the classifier only
adds units the label job did not keep. What the features add is the units with a modal or a lead-in the label job
already judged (and dropped on purpose): traps kept rise 22% → 25%. The gain is in redundant signal, not in the
units the "or" step needs. Neither variant is CV-positive for C2or, so neither is kept (keep rule: mean > 0, no
type loses > 0.005).

### 3. Type and category classifiers (not kept)

On the credited pairs of C2orF (2,064 found requirements, same 5 folds; heads trained on the units that match a
gold requirement in the other folds):

| field | code / rule | model (pick_category_v2) | classifier head | hybrid |
|---|---|---|---|---|
| type | **0.918** (cue_type) | - | 0.797 | 0.887 (cue when a modal, else head) |
| category | 0.638 (cues.category) | **0.683** | 0.663 | - |

By doc type, category: contract code 0.56 / model 0.67 / head 0.64; policy 0.76 / 0.70 / 0.75; regulation 0.73 /
0.71 / 0.66; tender 0.51 / 0.66 / 0.60. The cue rules stay for type; the model stays for category. (On check6,
category 56% and party 50% were low partly because of annotator choices for list items and "you"; on the 50
documents category is 68% and party 64% with the model, 56% without.) A party head was not tried: party is free
text.

Conclusion: nothing adopted in Stage 21, so there is no change for check7 to test. The product's classifier is
already near the top of its curve; the remaining errors are units without a modal that the classifier is not
sure of (and gold calls on lists and policy "we expect" prose).

## Stage 22 plan (prepared, NOT run): a stronger base model for the label job

Waiting for the user's OK to download a model. Nothing below has been run; no model has been downloaded.

**Why:** hand rules (six unseen checks at 0.73-0.80) and more labels (+0.002 F1 per 10 documents) are flat. The
label job ("requirement or not?") decides most of recall and precision. qwen3.5-2b was worse (Stage 12), and the
27B / 30B models already in LM Studio (`qwen3.8-27b-obliterated`, `glm-4.7-flash`) need about 18 GB, more than the
GPU has.

**Machine:** RTX 4080 Laptop, 12 GB VRAM (nvidia-smi: 12,282 MiB, about 2.8 GB in use at idle with the 3B and
the embedder loaded).

**Candidates** (4-bit GGUF; sizes are typical published Q4_K_M sizes, to be checked on the download page before
asking):

| order | model | quant | file size | VRAM at 8 parallel, 16k context | why |
|---|---|---|---|---|---|
| 1 | Qwen2.5-7B-Instruct | Q4_K_M | ~4.7 GB | ~6 GB (KV cache ~0.9 GB: 28 layers, 4 KV heads) | same family and chat template as the 3B, so the prompts carry over; cleanest comparison |
| 2 | Llama-3.1-8B-Instruct | Q4_K_M | ~4.9 GB | ~7 GB (KV cache ~2 GB: 32 layers, 8 KV heads) | a different family, to see whether any gain is model size or Qwen-specific |

One download first (candidate 1). The second only if candidate 1 passes or comes close (within one fold sd). The
3B stays loaded for party and category (both fit together: ~6 + ~2.5 GB). Thinking models are out (Stage 12:
thinking made calls about 100 times slower).

**Load (after download):**
`lms load qwen2.5-7b-instruct --parallel 8 -c 16384 -y --identifier qwen2.5-7b-instruct`

**What to measure** (no check set; same 50 documents and folds as Stage 21):
1. `reqeval M8c M8c-q7 C2or C2or-q7 --all50 --gold gold_v2 --base C2or --workers 8 --replay
   runs/2026-12-05T18-39-10/calls.jsonl`, with no `--replay-run`. Each run replays only its own tagged answers,
   so M8c and C2or replay the 3B answers and the `-q7` runs call the 7B live for every label prompt (replay off
   for the label job). About 4,900 label calls.
2. F1, recall, precision, traps kept, recall after review, review-list size, type accuracy: fold mean ± sd,
   paired effect per fold and per doc type against M8c / C2or.
3. Speed: model seconds per 10 pages on the 50 documents, and wall time on the 30-page tender used for the
   README speed line (3B: about 40 s per 10 dense pages, 2 minutes for the tender). Peak VRAM from nvidia-smi
   during the run.
4. Repeatability: the dev documents run twice, to get the share of labels that change.
5. Does the classifier "or" step still help on top of the 7B (C2or-q7 minus M8c-q7)? If it does not, simplify.

**Keep rule** (fixed before any result):
- C2or-q7 minus C2or: mean F1 effect over the 5 folds **> 0**, and **no doc type loses more than 0.005**.
- Effect at least **+0.01** (about one fold sd), so a gain smaller than the noise between documents does not
  justify a 4.7 GB model.
- Speed at most **2x** the 3B (≤ about 80 s per 10 dense pages at 8 parallel), and it must fit in VRAM with the
  3B and the embedder loaded.
- If kept: check7 (4 new HTML documents, gold frozen first) is scored once with the 7B product. Prompts are not
  tuned to the new model before that test; prompt changes would be a separate step, decided by the same CV.

## Link input (2026-12-07; user request "update the ui so i can give it websites and test it like that")

`fetcher.py` fetches the http(s) links the user types (page and CLI). The saved copy goes under
`data/fetched/<date>/` with a `.json` (url, final_url, fetched_at, status, content_type, bytes), then through the
usual reader (`cleaner.clean_page`: trafilatura for HTML, pypdf for PDF). A `source_url` column is added to the
requirements, review and recommendations CSVs and to the key dates, and `source_url` goes into the vault source /
fact frontmatter when notes are written.
- Rules: user links only (no link following); http/https only; localhost / private / link-local / reserved
  addresses refused, checked again on every redirect; 30 s, 20 MB; one cookie jar per fetch (UC's policy site
  loops without it); two DNS retries, because this machine's name lookups failed now and then during the test.
- Errors in plain words: download failed (HTTP code, host not found, timeout), blocked by a bot check, almost no
  text (< 40 words: JavaScript page), wrong content type.
- Fetching uses urllib, not trafilatura's `fetch_url`, so the private-address check runs on each redirect hop.
  The trafilatura reader is still used on the saved HTML.
- The Firecrawl fallback was not built (optional; it would send the user's links to an outside service).
- Tests: `tests/test_fetcher.py` (16, no network; fetch is faked). pytest 281 passed.

Real test in the built-in browser (page on port 8767; the port 8766 server belongs to the parent session and
could not be restarted from here):

| link | result |
|---|---|
| legislation.gov.uk PCR 2015 reg 57 | ok, 644 words, 3 requirements. The regulation is revoked, so the latest version is empty; use `/made` |
| GOV.UK supplier code of conduct | ok, 3,323 words, 49 requirements |
| law.cornell.edu 21 CFR 11.10 | ok, 403 words, 14 requirements |
| UC BFB-IS-3 (redirects to a PDF) | ok, PDF, 11,436 words, 385 requirements, 168 s model |
| Sebastopol RFP (PDF) | ok, 3,068 words, 94 requirements |
| ecfr.gov 21 CFR 11.10 | refused: bot check |
| http://localhost:8767/ | refused: local address |

The first run also showed "host not found" for UC and eCFR, from flaky DNS; that is fixed by the retry. The CLI
with a link (`run https://www.law.cornell.edu/cfr/text/21/11.10 --method requirements`) writes `source_url` to
requirements.csv.

## All facts on the Documents page (2026-12-07; user request "instead of the first 5 facts, list everything it found")

- Every run now writes `facts.csv`, `facts.md` and `facts.json` into the run folder: every kept fact of every
  document, in page order (columns: document, n, label, quote, claim, note, source_url). The claim column is empty
  when no claim was written or the claim equals the quote. `run-report.md` keeps its short summary with the first
  5 facts per document and points to the two files.
- The Documents page shows a "Facts found (N)" panel after a run, one table per document: #, exact quote, claim, label and a link to the
  fact's vault note (`/documents/note?job=…&i=…`, which serves only notes that run wrote). It has a search box with a
  count and "Download all facts (CSV)" / "(Markdown)" buttons. A "Max facts to show" field in the run panel
  (default 20, 1-1000; changing it redraws without a new run) limits each document's table, with a line like
  "showing 20 of 669". The downloads always hold every fact. On the page the report leaves out its first-5 lists.
- API: `GET /api/documents/facts?job=` returns the facts without file paths.

### Open quality issues for article-type documents (noted, not tuned)

Seen on PMC7910963 ("Creatine in Health and Disease", run `runs/2026-12-07T13-15-10`, 669 kept / 657 notes;
counts are from that run's all-facts.md, 657 facts):

1. **Bare list items and keyword lists kept as facts.** 131 of 657 facts have 3 words or fewer once citations are
   removed ("muscle atrophy", "cellular metabolism", "osteoporosis [2,14]"). They come from keyword blocks and from
   the article's inline lists ("conditions such as diabetes, sarcopenia [..], osteoporosis [..]"), which the
   clause splitter cuts at commas. They have no subject, so they say nothing alone. 333 facts start with a
   joining word (and, or, which, because, particularly, leading …), i.e. they are tails of a split sentence. On
   regulations these fragments are rarer, because a clause there is usually a whole requirement.
2. **Citation brackets stay in quotes.** 76 facts contain reference brackets like "[4,6,12,13]". The quote must stay
   exact, so a fix belongs in the claim or the display (strip brackets there), or in the cleaner as an
   article-only option.
3. **"�" for an apostrophe: not reproduced.** The saved HTML (`data/fetched/2026-12-07/131359-…PMC7910963.html`,
   UTF-8), the 761 creatine vault notes and all-facts.md contain no U+FFFD; they read "creatine’s" correctly. The
   "�" was most likely a display problem (a cp1252 console printing UTF-8). Worth checking where it was seen
   before changing the cleaner.
4. Five facts start with a leftover list marker "- " (also in their note titles).

Possible fixes, later: for articles, merge comma-split list items back into their sentence before labelling;
drop keyword blocks; show quotes without citation brackets on the page.

## Chat test page (2026-12-15; user request "change the ui, it needs to look like a nice chat system that shows us the data extracted from the provided message. this is just for testing.")

- `/chat` (also `/`, first in the nav; the other pages keep their routes, Stage 1 is at `/stage1`). One message =
  pasted text, an https link or one local file path (detected by `web.chat_input_kind`: a single line that is a
  link or starts like a path; a missing path, a folder or another file type is an error, not text). Mode switch:
  Facts (`label_clauses`) or Requirements; "Max facts to show" (default 20) with "show more" / "show all".
- Each message runs the normal `run_documents` pipeline (pasted text is saved as `uploads/<stamp>-chatN/pasted.txt`),
  so it writes runs/ and the vault as the Documents page does. `run_documents` got two optional hooks:
  `unit_progress(done, total)` (model calls, for the "working" reply) and `on_card(doc, card)` (the Stage 2 card).
- API: `POST /api/chat/send {input, mode}` -> `{job, kind, mode}`; `GET /api/chat/status?job=` -> state, progress,
  seconds, error, and when done the reply: summary numbers, every kept fact (claim, exact quote, label, entities from
  the note's frontmatter plus linked ones, inferred entities, note title; for requirements also party, category,
  section, deadline, amount), segments for "Show text", key dates, review list, recommendations, run folder.
- The conversation is kept in browser storage (`slm-chat-v1`); "Clear chat" only clears the page.
- Seen while testing: right after LM Studio (re)loads the model, parallel calls can get HTTP 500 (5 of 6 calls in
  the first message); the reply shows "5 model errors". A second send worked.

## Connect vault (2026-12-15; user request "add a button partially hidden that goes over the vault and connects data within eachother. anything that has to do with eachother ( matching )")

- Chat page: a tab half hidden at the right edge ("Connect vault"); hover slides it out, a click opens a drawer and
  runs `vaultmatch.connect` over the whole vault. API: `POST /api/vault/connect` -> `{job}`,
  `GET /api/vault/connect/status?job=`. Shares the page's one-run-at-a-time lock with chat / eval / documents.
- Steps: (1) the usual relink by names; (2) every live, whole fact (not rejected, not a fragment, 4+ words, not page
  furniture like "Retrieved 19 September 2010" or coordinates) is embedded with nomic ("clustering: " prefix, cached);
  identical claims are grouped first (mostly the same document read again) and only one per group is compared;
  (3) each fact proposes its 3 closest facts with similarity >= 0.88 (same sentence of the same source skipped);
  (4) the new job `match_facts` labels each pair: same / adds_detail / contradicts / related / unrelated
  (json_schema enum, temperature 0); code check: "same" with different numbers becomes "related". Answers are cached
  per pair (`cache/matches-<model>.json`), so a second click makes no model calls.
- Output: a `## Matches (by meaning)` block in each fact note between `<!-- match:start -->` and `<!-- match:end -->`
  (outside relink's auto block, so neither overwrites the other; a rejected fact loses its block), and
  `vault/Connections.md` (contradictions first, then same, adds detail, related, then "same text more than once").
- Why embeddings only pick candidates: on this vault (mostly one topic, creatine) 5,597 pairs score >= 0.9, so a
  similarity cut-off alone would link nearly everything; the model decides the relation.
- First real run: 551 facts (360 different; 191 duplicate notes in 81 groups), 373 pairs, 14 contradicts (1 across
  sources), 2 same, 96 adds detail, 97 related; ~20 s first time, 3.9 s cached; vault check ok, 0 broken links.
- Good finds: "Brown took out a patent in 1816 ..." (Union Chain Bridge page) = "He took out a patent for chain-making
  in 1816" (Samuel Brown page); "About 95% of creatine is stored in muscle" adds detail to "Most creatine goes to your
  skeletal muscles". Weak spot: the 3B model over-calls "contradicts" inside one document (e.g. "Bids must be made on
  the Bid Form" vs "The County may reject vague Bids"), so contradictions are a review list, not a verdict.
- Tests: tests/test_vaultmatch.py (6). Full suite 290 passed.
- Clean-up (same day, user: "Yes, clean them up"): `vaultmatch.archive_rereads` keeps the newest read of each
  document and MOVES older reads (source note + all its fact notes) to `vault-archive/<date>-rereads/` - only when
  every claim of the older read is also in the newest read. Moved 313 files: 6 older sources (tender 1555/1556,
  test.txt 1321/1323/1327/1331) and 307 fact notes; no read had a unique fact. Vault now 1,174 fact notes, 13
  sources, check ok, 0 broken links. `manifest.json` in the archive lists every from/to path (undo = move back,
  then Connect). `source_key` no longer merges chat pastes: every paste is `pasted.txt`, so its stamp is kept.

## Ask mode (2026-12-16; user request "give the chat an option to talk to the user too. use the knowledge in that vault.")

- Chat page: a third mode button, Ask. The message is a question; the reply is a short answer with numbered
  citations, the facts it used (with their source and a note button), the other facts the model was given, and any
  sentences the check removed. Ask only reads the vault; each question is logged to `runs/ask/<time>.json`.
  API: `POST /api/chat/send {input, mode: "ask", previous}`; status as for the other modes.
- Method (`src/slmresearch/ask.py`, job `answer_question`), the usual pattern:
  1. Facts (code): every live fact note once - a whole clause, a fragment's checked claim, or (fragment without a
     claim) its full sentence; rejected notes, page furniture and repeated texts skipped (943 facts today).
  2. Search (code + embeddings): nomic with its retrieval prefixes ("search_query: " / "search_document: ") ranked
     by cosine, and BM25 over word stems; merged by reciprocal rank fusion (sum of 1/(60+rank)); top 8 go to the
     model. Embeddings fail -> keywords only (shown). A follow-up with a pronoun / "there" / leading "and", or with
     one content word, is searched together with the previous question.
  3. Answer (model): 1-4 short sentences using only the numbered facts, each listing the facts it uses
     (schema: the fact numbers are an enum of the given numbers), or answerable=false. Each fact is shown with its
     document ("(from: Samuel Brown (Royal Navy officer)) It opened ...").
  4. Check (code): every number of a sentence in its cited facts; no added meaning words (not, may, said, about,
     only, all ...); at most one new word in six (word forms count as known; words from the question do not, so
     "Is the gym deadly?" cannot put "deadly" in an answer). Failing sentences are removed and listed. If all fail,
     one retry with the reasons.
- Tried on the way: (a) facts without their document: "When did the Marrow Lake Research Station open?" got "The
  Marrow Lake Research Station opened on 26 July 1820" from "It opened on 26 July 1820" (Union Chain Bridge page);
  the check removed it, the retry repeated it. Showing each fact's document plus a prompt rule ("It/He/They is about
  something in its own document") fixed it. (b) a follow-up rule "2 content words or fewer" joined "What does
  creatine do for strength?" to an earlier bridge question; now only pronouns / leading "and" / 1 word.
  (c) two Embedder objects re-read the 228 MB embedding cache per question (~5 s); now one per process: ~7 s per
  answer (mostly generation), under 1 s when LM Studio has the prompt cached.
- Spot checks (live, 943 facts): station opening year, 2023 pike count, weather mast, who repairs the docks, Union
  Chain Bridge opening and builder, creatine and strength, creatine stored in muscle, Samuel Brown and the "what else
  did he build?" follow-up all answered from the right facts; "Is going to the gym deadly for college students?" and
  "What is the capital of France?" -> no fact answers this. Not measured on a question set yet.
- Tests: tests/test_ask.py (13). Full suite: 301 passed, 3 failed - all three from the 2026-12-15 list/series
  splitter change (test_clause_comma_between_digits_only, test_intro_phrase_stays_with_its_clause,
  test_pinned_numbers_unchanged), not from Ask.
- Splitter fix (same day, user: "Fix the splitter"): the 2026-12-15 comma-series rule treated a sentence opener as
  a list item ("In 1827, Brown purchased Netherbyres, and he built a pier." became one clause). `series_cuts` now
  skips an opener at the sentence start (is_intro) and a part after and/or that starts with its own subject
  pronoun (he, she, it, they, we, I, you, there). Pins updated for the intended changes only: no-appositive pins
  74/58/4/58/88/74 -> 71/59/4/59/83/71 ("two boats, the Alder and the Hollis" on 04, "three feeder streams, the
  Lowe and the Pennick" on 05: one clause each instead of three); default pins 71/60/4/60/83/71 -> 70/60/4/60/82/70
  ("To start a backup, run pellam run ..." on 06, from "to" joining the opener words). The digits test now uses
  "Built in 1902, it held 60,000 tonnes." (a year list stays whole). Full suite: 304 passed.

## Web pages: page change log and repeated boxes (2026-12-18; user request "we need to change a few things on the webstite link side. after giving it https://www.gov.uk/government/publications/supplier-code-of-conduct it returned these things too")

- Seen: the GOV.UK publication page gave 21 kept facts; 10 were the page's own change log ("Updates to this page":
  "- 20 June 2023", "- Updated attachment", ...) and 2 were the same "If you use assistive technology ... please
  email" box, printed once per attachment.
- `cleaner.BACK_MATTER` + "updates to this page", "page history", "change history", "revision history",
  "version history", "document history" (same 30% rule as References).
- `cleaner.remove_repeated_blocks` (web pages only, `strip_furniture(drop_repeated_blocks=True)` from `clean_page`
  for .html/.htm): a later copy of two or more consecutive, different paragraphs that also stood together earlier
  is removed when one of them has >= 8 words. A first try that removed any repeated paragraph of >= 8 words also
  hit .txt requirement pages (02, 15, 19, 23, 32, 37, 38, 40, 44, 45: repeated clauses such as "(ii) Constructed
  to contain ..." and "must have a free ProContract account"), so it was narrowed: one repeated paragraph alone is
  kept, list items never count, and .txt / PDF input is untouched.
- Cleaned text compared before/after on 67 pages (data/pages, data/requirements/pages, data/fetched): 3 change -
  the two saved copies of this GOV.UK page and requirements page 03 (its closing REVISION HISTORY table is cut).
  No facts test page changes. Requirements F1 on the pool not re-run (page 03 is the only scored page touched).
- Not fixed here (clause splitter, not the web reader): "These codes outline the standards | and behaviours
  expected from suppliers | and grant recipients" - "and" between two nouns with no comma still cuts.
- Tests: test_cleaner_drops_page_change_log_and_repeated_boxes. Full suite: 305 passed.

## Splitter: "and" between two nouns (2026-12-18; user request "Fix the splitter", after the GOV.UK page split "the standards | and behaviours expected from suppliers | and grant recipients")

- `chunker.noun_join`: a bare "and" (no comma or ";" before it) is not a cut when it joins two nouns. No
  part-of-speech tagger in the project, so code reads the word on each side: the word before is a word (not a
  number), not an auxiliary, not -ed / -ing; the word after is not an auxiliary, pronoun, determiner, quantifier
  ("all", "each", ...), "not"/"also"/"then"..., not -ed / -ing; a word after ending in -s stays only when the word
  before ends in -s too ("standards and behaviours"; "opened in May and employs 85 staff" is still cut).
  Switch: `chunker.NOUN_JOIN` (False = old cuts); `split_clauses(noun_joins=...)`.
- Facts only: `requirement_units` passes noun_joins=False. Applied there it changed units on 25 of the
  requirements pages (e.g. "Bids and any other required documents shall be submitted" kept whole), and the
  requirements keep rule needs a cross-validated F1 run first. Not run.
- Clauses compared before/after (no model): facts test pages 01-06 - no change (the two cuts there,
  "installed in 1958 and rebuilt" and "is made of stainless steel and is rated IP67", are still cut on
  purpose); GOV.UK page 17 -> 12 clauses ("These codes outline the standards and behaviours expected from
  suppliers and grant recipients" is one clause); requirements units unchanged on all pages.
- Known misses (word rules, no tagger): a noun ending in -ed/-ing ("the building and the yard" after a
  determiner is still cut, since "the" starts a new phrase); a verb that does not end in -s/-ed/-ing after
  "and" ("they left and go home") would be kept joined. Not seen on the pages above.
- Tests: test_and_between_two_nouns_is_not_a_cut. Full suite: 306 passed. Pins unchanged.

## Ask: one-word questions and name prefixes (2026-12-18; user request "Fix it", after "what is afyon?" answered from one fact)

- Seen (runs/ask/2026-12-18T16-33-06-761205.json): "what is afyon?" has one search word, so it was treated as a
  follow-up and searched as "what is The Islamic world separated from the Arab world. what is afyon?"; 7 of the
  8 facts given to the model were about the Islamic world. The vault's other Afyon facts say "Afyonkarahisar",
  which the word search did not match to "afyon".
- `ask.search_text`: a one-word question is still a follow-up ("how tall?", "what year?", "how many floors?"),
  unless it names its own subject (`NAMES_SUBJECT`: "what/who is/are/was/were X", "what's X", "about X", "X?").
  Pronoun and "and/what about" follow-ups and zero-word questions ("when?") are unchanged.
- `ask.BM25.scores`: a query word of >= 5 letters (`PREFIX_MIN`) also matches longer words starting with it, at
  half weight (`PREFIX_WEIGHT`), with its own document frequency. Exact matches still rank first.
- Checked on the vault (search only, no model): "what is afyon?" after the same previous question now gives the
  model 4 Afyon facts (the opium-name fact and 3 Afyonkarahisar facts) in places 1-4, found by meaning + words.
  Not measured on a question set.
- Tests: tests/test_ask.py +2. Full suite: 308 passed.

## Ask: best-effort answer when no fact answers directly (2026-12-18; user request "it doesnt write anything. at least try...")

- Seen: "explain to me why i should traver there?" (after "what is afyon?") -> "The vault has no fact that
  answers this." The word search matched "should" and "explained" in creatine and tender facts (4 of 8 given).
- `ask.STOP` + question-frame words (should, would, will, shall, explain, describe, please, give, know, need,
  want, us, am, really). With that alone the same question is answered directly from the two Afyonkarahisar
  transport facts.
- `ask.related_answer` (prompt jobs/answer_question/related.md): when the direct answer has no sentence, one
  more call. The model must name the question's subject and write 1-3 sentences from the given facts about it
  (schema minItems 1). A first version that let the model give no sentences answered nothing on every test
  question, even with only on-topic facts given, so the model is made to try and code decides:
  usual check_answer, the subject must be a word of the question (or previous question for a follow-up), and
  every cited fact must contain the subject (`mentions`, `same_word`: equal or prefix of >= 5 letters).
  Result `partial: true`; Chat shows "No fact answers this directly. Here is what the vault does say about it:"
  with a bar on the left.
- Real model, vault: "is afyon a nice place to live?" -> partial, subject Afyonkarahisar (fortress and Ulu Cami;
  railway junction); "How long is the Union Chain Bridge?" -> partial (spans the Tweed; built by Brown, 1820);
  "What is the capital of France?" -> nothing (its sentence "The facts do not provide information..." fails the
  check); "is creatine safe for children?" -> direct. Not measured on a question set.
- Tests: tests/test_ask.py +4. Full suite: 312 passed.

## Experiment: GLM 4.7 Flash as the final step of Ask (2026-12-18; user request "Try GLM 4.7 Flash", then "i was talking about using the glm model as a final thinker to put together the facts")

Nothing in the project changed; scratch scripts only. 8 questions (afyon x3 incl. the "traver there" follow-up,
Union Chain Bridge x2, creatine x2, capital of France); the same 8 retrieved facts per question for every model.

- Load: `lms load zai-org/glm-4.7-flash -c 16384 --parallel 1` with the 3B unloaded: 21 s; 9.3 GB on the GPU,
  the rest in RAM, 0.6-0.8 GB RAM left free. Thinking off works with `reasoning_effort: "none"` (1.8 s vs 9.8 s
  for a one-line answer).
- GLM in the current Ask prompt and checks: answers like the 3B (near-copies of facts), 3-17 s per question
  vs 1-8 s. Nothing gained: the copy check is the limit, not the model.
- GLM as a "final thinker" (prompt: rephrase, combine and order the facts, skip off-topic ones, say what the
  notes do not cover in a "gap" line; lighter check: every sentence cites a fact, no number, name or
  negation/"all/only" word that is not in its cited facts; no new-word limit), thinking off, 2-12 s:
  - combines facts: "Retired naval captain Samuel Brown built the Union Chain Bridge, which opened in 1820."
    [1,2,3]; "what is afyon?" -> name origin + transport links + fortress and Ulu Cami in 3 sentences;
  - says what is missing: "The notes do not say how long the Union Chain Bridge is." then what they do say;
    "capital of France" -> only "The notes do not mention France or its capital.";
  - slips seen: expanded "Cr and PCr" to "creatine and phosphocreatine" (outside knowledge, lower-case so the
    name check missed it); "has neuroprotective benefits" -> "may have"; one gap line overreached (said the
    notes do not mention fibromyalgia while citing a fact that does); wrote "[1,2,3]" into sentence text (the
    check must strip citation markers before the number check).
- Thinking on: the first question had not finished after 10 minutes (long thinking trace with the model half
  in RAM); stopped. Not usable on this machine for chat.
- Restored: GLM unloaded, qwen2.5-3b-instruct reloaded (-c 8192 --parallel 4).
- Not built in. To use it: GLM and the 3B do not fit together comfortably (extraction needs the 3B), so the
  final step would load GLM on demand (~20 s the first time) or run only when it is already loaded.

## Ask final step: GLM 4.7 Flash puts the facts together (2026-12-18; user request "Build it in", after the experiment above)

- Chat, Ask mode: checkbox "Final step: GLM 4.7 Flash" (remembered in the browser). Off = Ask as before.
- On: search as before (embeddings + words, 8 facts); then job `compose_answer` (jobs/compose_answer: the tested
  prompt, `model_settings` model zai-org/glm-4.7-flash, temperature 0, reasoning_effort none) writes 1-5
  sentences citing their facts plus a "gap" line; the 3B answer passes are skipped. A follow-up shows the model
  the previous question.
- Checks (`check_compose`, looser than answer_question: rephrasing allowed): citation marks in the text removed
  first; every sentence cites a given fact; no number, no not/no/never/all/only/..., no name (capitalised word
  after the first) and no long term (12+ letters) that the facts or the question (incl. the previous one) do
  not have; the gap line is dropped when it has a new number or names 2+ things a given fact covers. Replayed
  on the experiment's answers: catches "phosphocreatine" and both overreaching gap lines; keeps the rest.
- Models (`slmresearch/models.py`, via `lms`): GLM and the 3B do not fit together, so the final step unloads
  the 3B and loads GLM (`lms load ... -c 16384 --parallel 1 --ttl 600`: unloads itself after 10 idle minutes).
  Before any 3B run started from the page server (Chat Facts/Requirements/Ask without the step, Documents,
  Connect vault, Eval lab), `App.default_model_ready` puts the 3B back (`-c 8192 --parallel 4`) if GLM is
  loaded; otherwise it changes nothing. Method compare page and the CLI do not swap (LM Studio loads the 3B on
  demand; GLM unloads itself after 10 minutes). With a fake client (tests) lms is never called.
- If the final step fails (load error, LM Studio error) Ask answers with the 3B as before and says why.
- Checked live: "what is afyon? why should i travel there?" with the step on -> 3B unloaded, GLM loaded (18 s),
  3 sentences citing all 4 Afyon facts, 39 s in all; a later question with the step off swapped the 3B back
  (8 s), 10.8 s in all. Direct models.use / restore round trip: 20 s in, 7 s back.
- Tests: tests/test_compose.py (15). Full suite: 327 passed.
