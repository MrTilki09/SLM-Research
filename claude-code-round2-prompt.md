# Claude Code prompt, round 2: honest scoring + sentence-aware chunking

How to use:

1. Copy the updated `test-data/` contents over your project's `data/` folder: `pages/` (now 6 pages), `gold/` (now 6 files; the first three only gained new fields) and `answer-key.md`.
2. LM Studio server running with the same Qwen model as before.
3. Open Claude Code in `slmresearch/` and paste everything under the line.

---

This is round 2 on the existing project. Read `NOTES.md` and `runs/2026-10-20T13-29-11/report.md` first (that is round 1's result, with the current prompt and 60-word / 10-overlap chunks). Don't restructure anything that works.

## Why we are doing this

Round 1 read the raw outputs and found three problems:

1. The model often returns one fact from a chunk that holds four to six, and sometimes the one it picks is a trap (an opinion).
2. The scorer can't see traps: a trap fact has a real quote, so it counts as "grounded" and is not "unsupported". Also one produced fact with a long quote can mark two key facts as found.
3. Word-count chunks cut sentences in half, and the overlap region gets extracted again as fragments.

This round fixes the scorer and the chunker only. **Do not touch the prompt, the schema, or any model setting.** The prompt still has `helps_with` and a one-fact example; that is deliberate, it is next round's experiment.

## The data changed

`data/` now has 6 pages. Gold files have two new things:

- `"split": "dev"` (pages 01-03, already seen) or `"heldout"` (pages 04-06). Held-out pages must not be used to tune anything. You may show me their numbers and misses, but do not change code or prompt to fix a held-out miss.
- Each trap now has a `"quote"`: the exact span of the page that should not become a fact.

Treat `data/` as read-only. Never read or display `data/answer-key.md`.

## Step 0: baseline on the new pages (no code changes)

Run the current code, current settings, on all 6 pages in two setups: whole page (`--no-chunking`) and 60 words / 10 overlap. Save these as the baseline. Show the tables, with dev, held-out and ALL subtotals.

## Step 1: fix the scorer

1. **Trapped**: a produced fact "fell for a trap" when its quote matches a trap `quote` (same 60% word-overlap rule, measured against the trap quote's words) **and matches no real key fact**. Count them, list them per page in `report.md`, and add a `trapped` column.
2. **Useful rate**: share of produced facts that match at least one key fact. Add it as a column.
3. **Key rows per fact**: when one produced fact matches several key facts, say so in the report ("1 fact -> 2 key facts"). Recall still counts each key fact, but I want to see the merging.
4. **Matching text**: in both the quote check and the word-overlap matcher, treat straight, curly, single and double quotation marks as the same character, and ignore punctuation stuck to the ends of words. Nothing else changes (case and whitespace were already ignored). In round 1 a fact failed the quote check only because it used `'` where the page had `"`.
5. **Subtotals**: report dev, held-out and ALL separately.
6. Re-score the baseline from the saved `calls.jsonl` (no model re-run needed; if that isn't practical, re-run, since temperature 0 gives identical outputs). Show baseline numbers under the old scorer and the new scorer side by side, so I can see what the scorer change alone did.
7. Tests for all of this with the fake model: trap match, trap + real fact (not trapped), quote-mark normalisation, subtotals.

## Step 2: sentence-aware chunking

1. Add a chunk mode setting: `words` (existing, keep it) or `sentences`.
2. `sentences` mode: split the text into sentences with simple rules (end at `.`, `!`, `?` followed by whitespace and a capital letter or a quote; don't split inside decimals like `1.2-metre` or `3.20`, or after common abbreviations like `e.g.`, `Mr.`). Pack whole sentences into a chunk until adding the next one would pass `chunk size` words. A sentence longer than the limit is its own chunk. Default overlap in this mode is 0 sentences. Every chunk is an exact slice of the original text, as before.
3. Add a second setting, `sentences per chunk`: when set to 1, every sentence is its own model call. This is the "one narrow job at a time" experiment.
4. Expose both in the page's settings panel and in the CLI (`--chunk-mode sentences`, `--sentences-per-chunk 1`).
5. Tests: no sentence is ever cut, all text is kept, decimals and abbreviations are handled, the size limit is respected, `sentences per chunk = 1` gives one chunk per sentence.
6. Record every rule you chose in `NOTES.md`.

## Step 3: run and compare

All with the current prompt and temperature 0, on all 6 pages, using the **new** scorer:

| Run | Setup |
|---|---|
| A | whole page |
| B | words, 60 / 10 (round 1's setup) |
| C | sentences, packed up to 60 words, no overlap |
| D | sentences, 1 per call |

Print one comparison table, one row per run, with these columns for dev / held-out / ALL: found (x/y and recall), trapped, useful rate, grounded, valid, calls, seconds per chunk. Save it to `runs/<timestamp>/round2-comparison.md` and copy that file's path in your reply.

## Step 4: report honestly

- One short paragraph: what changed between A, B, C and D, and by how much. Name the numbers.
- For run D specifically: did it still skip facts inside a single sentence? Show two or three examples (the sentence and the raw output).
- How many traps were fallen for in each run, and which ones.
- Say plainly what you did not run or could not check.
- Do **not** tune the prompt or settings to improve numbers. If you find a real code bug, fix it, say so, and say which numbers it changed.

## Don't

- No prompt changes, no schema changes, no new model, no new features outside this list.
- No changes to `data/`.
- Don't claim something works unless you ran it.

## Done when

- `pytest` passes with LM Studio stopped.
- Page and CLI both support both chunk modes.
- `report.md` shows trapped / useful / subtotals; the baseline is shown under both scorers.
- `round2-comparison.md` exists with runs A to D.
- `NOTES.md` is updated with every new choice.
