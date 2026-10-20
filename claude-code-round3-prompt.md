# Claude Code prompt, round 3: one-to-one scorer + clause splitter + clause-label job

How to use:

1. LM Studio server running with `qwen2.5-3b-instruct` (same as before).
2. Open Claude Code in the `slmresearch/` project folder.
3. The knowledge vault is at `D:\Github\Vaults\slm - project` (Obsidian vault, plain markdown). If Claude Code cannot see that path, add it as an extra working directory first.
4. Paste everything under the line.

---

This is round 3 on the existing `slmresearch` project. Don't restructure anything that works. Read `NOTES.md` first.

## The vault (our knowledge base)

Our research notes live in an Obsidian vault at `D:\Github\Vaults\slm - project`. It is plain markdown; notes link with `[[Exact Title]]` and the filename is the title. Treat it as **read-only, with one exception at the end** (you add one new note).

Read these notes first, in this order (folder / title):

1. `02 Research Rounds/Round 8 - Extraction Ceiling and Clause Candidates` (this round's plan and why)
2. `02 Research Rounds/Round 6 - Fact Extraction Levers`
3. `06 Design/Design - Extract Facts Job` and `06 Design/Design - Fixed Pipeline of Narrow Jobs`
4. `03 Techniques/Technique - Closed Action Menu`, `Technique - Constrained Decoding`, `Technique - Exact Quote Verification`, `Technique - Sentence-Level Extraction`
5. `07 Testing and Experiments/Experiment - Scorer Fixes Traps and Useful Rate`, `Experiment - Round 2 Comparison A to D`, `Testing - Dumb Baselines`

**Do not open** any note whose title contains "Test Data", "Answer Key" or "Gold", or `Experiment - Test Data Set`, `Experiment - Round 1 Raw Output Diagnosis`, or the chat notes in `10 Conversation Log`. They contain the held-out facts and traps. Also never read `data/answer-key.md`. If you are unsure whether a note is safe, don't open it. If the vault path is unreachable, say so and continue from `NOTES.md` and this prompt.

## Why we are doing this

Rounds 1 and 2 changed chunk size, overlap and sentences per chunk, and every setting landed at 27 to 36 of 62 facts. A no-model analysis found the cause:

- The model writes about 1 fact per call, and about half of all sentences hold 2 or 3 facts. Run D (one sentence per call) got 36; "every sentence counts as one fact" with one-to-one crediting gets 37. Smaller chunks cannot beat that.
- The scorer lets one long quote credit several key facts, so recall can be inflated.
- Splitting sentences into clauses with simple rules (commas, `;`, `and`, `but`, `which`, `who`, `though`, `while`, `because`, `after`, `before`) put 60 of 62 key facts into a clause, with one-to-one crediting, but also 11 trap clauses and 86 clauses in total.

New approach: **code proposes, the model labels.** Code splits the page into clauses; the model sees one clause plus its sentence and picks a label from a closed list; code keeps the clauses labelled `fact`. The clause is the quote, so the quote check passes by construction.

This is a hypothesis. The splitter was tested only on our six clean pages. Nothing has been run with the 3B model yet.

## Step 1: one-to-one scorer

1. Add a scorer mode `new-1to1`. A produced fact can credit **at most one** key fact, and a key fact can be credited by at most one produced fact. Match with the existing 60% word-overlap rule and quote-mark normalisation. Assign greedily by best overlap score, highest first; break ties by page order. Write the rule in `NOTES.md`.
2. Keep the existing scorers (`old`, `new`) selectable. Reports show found, trapped and useful for the scorers side by side.
3. Replay the saved round 2 runs A to D from their `calls.jsonl` under `new-1to1` (no model re-run) and print one table: run, found dev / held-out / ALL under `new` versus `new-1to1`. This is the honest baseline for everything below.
4. Trapped under `new-1to1`: a produced fact whose quote matches a trap quote and is not assigned to a key fact.
5. Tests with the fake model: one long quote credits only one key; two produced facts for one key credit it once; trap rules unchanged.

## Step 2: clause splitter (no model)

1. New function `split_clauses(text)` returning clauses with character offsets and the parent sentence. Every clause is an exact slice of the original text. Reuse the existing sentence splitter (keep its decimal and abbreviation rules).
2. Rules: split a sentence at `,` and `;` and at the words `and`, `but`, `which`, `who`, `though`, `while`, `because`, `after`, `before`. Don't split inside numbers like `1,840`. Drop pieces shorter than 2 words (keep them only as part of the parent sentence). Record the exact rules in `NOTES.md`.
3. The rules must be general. **Do not** add rules to catch a particular missed fact, and do not look at held-out misses to change them. A comma inside a fact will cause some misses; that is expected.
4. Dumb baseline, no model: treat every clause as a fact and score it under `new-1to1`. Report per page and dev / held-out / ALL: clauses, found, useful rate, trapped. Expect about 60 of 62 found and about 86 clauses; if the numbers are very different, say so and look for a bug in your splitter before going on.
5. Messy page check: if `data/messy/` exists, run the splitter on every page in it and print each clause on its own line for me to read (there is no gold for these). If the folder does not exist, say so, ask me to put one or two saved real web pages there, and continue with the rest.
6. Tests: all text kept, no clause cut mid-number, offsets point to exact slices, decimals and abbreviations handled, parent sentence attached.

## Step 3: clause-label job

1. New job folder `jobs/label_clauses/` next to `jobs/extract_facts/`, following the same structure (prompt, schema, settings). Look at how `extract_facts` is wired and match it; don't change `extract_facts`.
2. Input per call: the **clause** and its **parent sentence**. One model call per clause. Temperature 0.
3. Output schema: exactly one field `label` with the enum `fact`, `opinion_or_hedge`, `not_a_claim`. Use LM Studio `response_format` json_schema as before and keep the parse-and-schema check.
4. Label meanings for the prompt:
   - `fact`: a specific, checkable statement presented as true (a number, date, name, place, event, property).
   - `opinion_or_hedge`: an opinion, judgement, or something uncertain or planned (words like "many find", "widely considered", "could", "may", "planned").
   - `not_a_claim`: a fragment with no claim, navigation or filler text, a question.
5. Write the prompt with 4 to 6 short examples that you invent yourself on unrelated topics (not from `data/pages/`). Give each label at least one example, and include one clause that only makes sense with its parent sentence. Do not copy any text from the test pages.
6. After the labels, the pipeline keeps clauses labelled `fact`; each kept clause becomes a fact with `quote = clause` and `claim = clause` (no claim rewriting this round). Source sentence is stored with it. `ingest` writes these to `vault/inbox/` with `status: unreviewed`, as before.
7. Eval: new command `python -m slmresearch eval label_clauses`, same report format (valid, errors, produced, found, trapped, useful, calls, seconds per call) with dev / held-out / ALL subtotals under `new-1to1`. Add to the report: **real facts dropped** (clauses that matched a key fact but were not labelled `fact`) and **traps kept** (trap clauses labelled `fact`).
8. Page: expose it only if it is a small change; the CLI is the priority.
9. Tests with the fake client: label parsing, invalid output counted as an error, only `fact` clauses kept, the metrics above.

## Step 4: run once and compare

Run once, with the first prompt, temperature 0, on all 6 pages, new scorer `new-1to1`. Print one table and save it to `runs/<timestamp>/round3-comparison.md` (copy the path in your reply):

| Row | What |
|---|---|
| Run D, replayed | one sentence per call, old extract prompt, saved outputs re-scored under `new-1to1` |
| Run A, replayed | whole page, saved outputs re-scored under `new-1to1` |
| Clauses, no model | every clause is a fact (dumb baseline) |
| Clauses + label job | the new approach |

Columns for dev / held-out / ALL: found (x/y), trapped, useful rate, produced, calls, seconds.

## Step 5: report honestly

- One short paragraph: what changed between the four rows, with numbers.
- For the label job: how many real facts were dropped and which labels it gave them; which traps it kept and which it removed. Show two or three label outputs where it was wrong (the clause, the parent sentence, the raw output).
- Say plainly what you did not run or could not check (no messy page, no gold for clause quality, one run per setting, 3B only).
- **Do not tune the prompt, the splitter rules or any setting to improve numbers in this round.** If you find a real code bug, fix it, say so, and say which numbers it changed.

## Vault note (the one write you may do)

When the work is done, create one new note in the vault: `D:\Github\Vaults\slm - project\07 Testing and Experiments\Experiment - Clause Label Round.md`. Do not edit any existing note and do not create other files in the vault.

Use this form:

```
---
title: Experiment - Clause Label Round
type: experiment
tags: [slm, experiment, clauses, labelling, scorer]
summary: <one line with the main result>
status: current
date: <today, YYYY-MM-DD>
sources:
  - runs/<timestamp>/round3-comparison.md
---
```

Then: a short summary callout, the comparison table, the one-paragraph reading, the open problems, and a `## Related` section with these exact links: `[[Round 8 - Extraction Ceiling and Clause Candidates]]`, `[[Experiment - Round 2 Comparison A to D]]`, `[[Experiment - Scorer Fixes Traps and Useful Rate]]`, `[[Design - Extract Facts Job]]`, `[[Technique - Closed Action Menu]]`, `[[Technique - Sentence-Level Extraction]]`, `[[Testing - Dumb Baselines]]`, `[[Open Questions]]`. Short sentences and a table, no long paragraphs. Do not include any gold quote, trap quote or answer-key text in the note.

## Don't

- No prompt changes to `extract_facts`, no schema changes to it, no new model, no claim rewriting, no features outside this list.
- No changes to `data/`. Never read `data/answer-key.md` or the vault's test-data notes.
- Don't claim something works unless you ran it. If LM Studio is not reachable, say so and show only fake-model and no-model results.

## Done when

- `pytest` passes with LM Studio stopped.
- `new-1to1` scorer exists; round 2 replay table shown.
- `split_clauses` and the no-model baseline report exist.
- `eval label_clauses` runs and `round3-comparison.md` is written.
- `NOTES.md` is updated with every rule and choice.
- The vault note exists.
