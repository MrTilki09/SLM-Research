# Claude Code prompt: continue the existing `slmresearch` project (LM Studio + rest of Phase 1)

How to use:

1. Copy `phase1-project-setup-prompt.md` into the `slmresearch/` project folder (next to `NOTES.md`).
2. In LM Studio: load a ~3B Qwen Instruct model and start the local server (Developer tab, or `lms server start`).
3. Open Claude Code in `slmresearch/` and paste everything under the line.

---

This project already exists. Do not start over, and do not rewrite things that work.

## Read first (in this order)

1. `NOTES.md` — what was built so far, how to run it, and every choice made.
2. `phase1-project-setup-prompt.md` — the original full spec for Phase 1. It is the plan we are continuing from.
3. `extract.py`, `server.py`, `index.html`, `jobs/extract_facts/*`, `tests/test_extract.py` — skim, so you know the real code.

Then tell me in a short list: (a) what in the original spec is already built, (b) what is missing, (c) anything in the spec that conflicts with what was built. Where they conflict, **keep what was built** unless I say otherwise (for example: the output has no `helps_with` field, settings live in `settings.json` not `config.yaml`, and the single page is the main interface). Don't ask me about it unless something truly blocks you.

## Change 1: switch the model backend from Ollama to LM Studio

Ollama is not installed on this machine and I'm not going to install it. I use LM Studio.

- Replace the Ollama client with one that calls LM Studio's OpenAI-compatible server at `http://127.0.0.1:1234/v1` (base URL is a setting). Standard library only (`urllib`), no new dependencies.
- Chat call: `POST /v1/chat/completions`. Read the answer from `choices[0].message.content` and parse it as JSON ourselves.
- Structured output: pass the existing `schema.json` as `response_format = {"type": "json_schema", "json_schema": {"name": "facts", "strict": true, "schema": <schema.json>}}`. Keep the "return only JSON" line in the prompt as well. LM Studio's docs warn that models under 7B may handle structured output poorly, so keep the existing parse-and-schema check on every output and keep counting failures.
- Model list for the dropdown: `GET /v1/models`.
- Thinking mode: remove the Ollama-specific `/api/show` logic. If the loaded model is Qwen3-style with thinking, find out how to switch it off through LM Studio (a `/no_think` marker in the prompt, or a model setting) and do the simplest thing that works. Check `raw_output` in the log for `<think>` text to confirm. Record the result in `NOTES.md`. If the model is Qwen2.5-style, nothing is needed.
- Keep the same client interface so the fake model client in the tests still works. Update tests, `run_samples.py`, the page's error text, and `NOTES.md` (remove the "Ollama is not installed" status and Ollama mentions; keep the HTTP/1.1 keep-alive and `127.0.0.1` choices).
- First check the server is reachable (`curl http://127.0.0.1:1234/v1/models`). If it isn't, tell me to start it and wait. Never download or load a model yourself; if there is no suitable model, tell me which one to get in LM Studio and wait.

## Change 2: build what's missing from Phase 1

Use the spec in `phase1-project-setup-prompt.md` for the details. As of the last notes, these parts are missing:

1. **Cleaner** (`cleaner.py` or a function in `extract.py`): saved `.html` page -> plain text. Plain `.txt` passes through unchanged. Keep the HTML-to-text library behind one small function. Prefer the standard library (`html.parser`) unless it's clearly too weak; if you add a package, say why.
2. **Cross-chunk dedupe**: facts repeated by overlapping chunks (same normalised quote, or very similar claims) are merged. This must also fix the "extras are counted twice" note in `NOTES.md`.
3. **Command line**, same code as the page (no duplicated logic):
   ```
   python -m slmresearch ingest data/pages/<file> --question "optional"
   python -m slmresearch eval extract_facts [--runs 3] [--no-chunking] [--votes 3]
   ```
   If making it a package is a big restructure, keep the current flat layout and offer a thin `__main__`-style entry; record what you chose. `ingest` writes to `vault/inbox/` with `status: unreviewed`, like the page's save button, but only for facts that passed the quote check, and it must say how many it wrote. (The page keeps its tick-boxes. The CLI is for batch testing.)
4. **Eval metrics** over every page that has a gold file, per page and overall:
   - schema validity rate (outputs that parsed and matched the schema)
   - grounded rate (produced facts whose quote is in the chunk)
   - recall against the answer key (existing 60% word-overlap rule, threshold stays a setting)
   - unsupported rate (produced facts matching no key fact AND whose quote is not in the page)
   - run agreement with `--runs 3` (share of facts that appear in every run)
   - seconds per chunk, total model calls
   Print a compact table and write `runs/<timestamp>/report.md`. The traps in the gold files are free text, so list them under each page in the report for me to judge by eye; do not try to detect them automatically.
5. **Tests** for everything new, using the fake client (no LM Studio needed): cleaner, dedupe, metric maths with a known fake output, the report file being written, CLI argument parsing.

Don't touch `data/`. Never read or display `data/answer-key.md`. Don't edit the gold files.

## Then run it for real and report honestly

1. Run `pytest` (LM Studio can be running or not; tests must not need it).
2. Run `eval extract_facts` on the three sample pages with the real model: once whole-page (`--no-chunking`), once chunked at 60 words / 10 overlap so splitting really happens, and once with `--runs 3`. Show me the three tables.
3. **Do not change the prompt or settings to improve the numbers.** The first numbers belong to the first prompt. If you see an obvious bug in the code (not the model), fix it and say so.
4. Give me a one-paragraph honest read: which key facts were missed, which facts were invented or failed the quote check, which traps were fallen for, how many outputs were invalid JSON, speed, and how much the runs disagreed. Say clearly what you did not run.

## Don't

- No new features outside this list: no web search, answering, decision loop, memory, WhatsApp, or agent frameworks.
- Don't claim something works unless you ran it. If you couldn't reach LM Studio, say so and show only the fake-model results.
- Don't "tidy" the project into a different structure.

## Done when

- The page and the CLI both work against LM Studio.
- `pytest` passes with LM Studio stopped.
- `ingest` and `eval` run, `report.md` is written, every call is in `runs/<date>/calls.jsonl`.
- `NOTES.md` is updated: LM Studio setup, how to run everything, and every new choice you made.
- I have the three real-model tables and the honest paragraph.
