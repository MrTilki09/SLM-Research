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