# Round 5: "Give the small model a solid choice, let tools do the work": what the research supports and how it was done (8 Oct 2026)

Question: does research say a small language model should not think hard, but pick from clear options and call more tools to gather facts? If so, how did researchers do it?

## Verdict

Mostly yes, with three corrections.
1. It is not "don't think"; it is **think briefly per step, and let tools and code do the heavy parts**. Reasoning still helps small models on tool calling, but too much of it hurts.
2. "Call more tools" has a cost: errors compound across steps, and small models tend to invent missing arguments instead of asking. More tools helps only if each step is constrained and checked.
3. The best-known small-model results come from the authors' own narrow benchmarks (tens of functions) and needed training on the specific tool set.

## How researchers did it: six mechanisms

### 1. Make the answer a closed menu (the "solid choice")
- **Octopus v2** (arXiv 2404.01744): every function gets its own special token (`<nexa_0>` ... `<nexa_N-1>`); the model's output layer is extended so choosing a function is one-token classification (argmax), then it writes the arguments and an end token. Function descriptions are not needed in the prompt. A 2B Gemma-based model scored 99.5% on the authors' single-call Android benchmark (GPT-4 with all 20 functions in context: 98.6%), ~0.38 s on a server, 1.1-1.7 s quantized on a phone, ~95% shorter context, ~35x faster than a Llama-7B + RAG baseline.
  - Limits stated by the authors: parallel/nested calls needed ~4K training examples per API to match single calls; each new function set needs new training data or LoRA; evaluation covered ~20 Android APIs plus a few other sets, data generated with Gemini.
- Without changing the model: **grammar/schema-constrained decoding** forces valid structure (v2/v3: validity to 100% on 0.6-4B models), but it cannot fix choosing the wrong action or omitting a second call.

### 2. Show only the few relevant tools
- **TinyAgent** (Berkeley, 1.1B and 7B): with 16 functions, plain embedding retrieval did poorly because helper tools (e.g. "look up an email address") do not look similar to the query. They trained a small classifier (DeBERTa-v3-small, multi-label) that selected ~4 tools on average at ~0.998 recall (the blog's text and table disagree on the baseline's recall). Prompt size fell from 2,762 to 1,397 tokens and success rose (80.1% for 1.1B, 85.0% for 7B).
- **Less-is-More** (arXiv 2411.15399): no fine-tuning; the model first describes the tools it would ideally need, an embedding search matches those to real tools (3-5 shown, fallback to all). On a Jetson AGX Orin with 1.5B-8B models: up to 70-80% less execution time, 20-45% less power, and higher success for several models (e.g. Hermes2-Pro-8B ~71% on BFCL). Failures: no gain for Mistral-8B; weaker on tasks where each call depends on the previous one; tested on 230-query batches on one board.

### 3. Separate planning from execution
- TinyAgent adopts **LLMCompiler** (arXiv 2312.04511): the model outputs a plan as a graph of function calls with dependencies; deterministic code executes it in order and fills placeholders. LLMCompiler vs ReAct (paper's claims, large models): up to 3.7x faster, 6.7x cheaper, ~9% more accurate.
- Off-the-shelf small models failed at producing plans (wrong function, hallucinated names, wrong dependencies): TinyLlama-1.1B 12.7%, Wizard-2-7B 41.3%. After LoRA on **80K synthetic examples (~$500 of GPT-4-Turbo generation)**: 78.9% and 83.1%, versus GPT-4-Turbo at 79.1%. 4-bit quantization kept accuracy (80.1% to 80.4% for 1.1B) and cut size ~4x and latency ~30%.

### 4. Train on verified, varied data, including "no tool" and "irrelevant tool" cases
- **APIGen / xLAM** (arXiv 2406.18518): 3,673 executable APIs in 21 categories; every generated example must pass format check, actual execution, and semantic check; released 60K examples. 7B models trained on it reached state of the art on BFCL at the time, and a 1B model beat GPT-3.5-Turbo and Claude-3 Haiku.
- **Hammer** (arXiv 2410.04587): models are thrown off by function *names*, so it masks function names during training and adds data with irrelevant functions to teach "none of these applies". (Details from the abstract only.)
- Octopus also includes negative samples mapped to an "irrelevant function" token.
- Independent check: a local test found xLAM-2 and Hammer scored badly (15-20%) in LM Studio, partly due to chat-template incompatibility (v2). Specialised tool models can fail in a different runtime; test in yours.

### 5. Stop the model from over-thinking
- **ThinkBrake** (arXiv 2510.00546): small reasoning models often find the right tool call, then keep thinking and replace it with a wrong one. Oracle early stopping lifted average BFCL accuracy 85.8% to 94.2% with ~87% fewer tokens (an upper bound, not achievable). The practical training-free rule (stop when the log-probability margin between the next token and `</think>` is <= 0.25) cut tokens up to ~25% on Qwen3-4B-Thinking with accuracy about unchanged, and 52-62% on smaller models.
- Related earlier results (v4): ToolRL found longer reasoning degraded tool-use; small models learn better from short than long chain-of-thought.
- Reasoning still helps: ThinkBrake states reasoning improves small models on BFCL; the goal is *calibrated* length.

### 6. Let tools carry the facts and the computation
- T1 (v2): code interpreter and retriever filter candidates, "reducing the memorization burden on small models"; 1B beat 8B on math.
- Agent Distillation (v4): small students copy a teacher's retrieval-and-code trajectories.
- Prolog-as-tool (v4): 3B model writes executable logic; auditable reasoning.
- Search agents trained with RL to interleave reasoning and search (v4).

## What can go wrong when you add more tool calls

- **Missing information gets invented.** In a 2026 synthesis of tool-use research: when required parameters are missing, models tend to make up plausible values rather than ask (NoisyToolBench); failure rates rise as the tool set grows; errors cluster in parameter specification and function naming; structured function-calling modes shift error types rather than remove them; early errors propagate because agents cannot detect and roll back mistakes ("no-recovery bottleneck"); more test-time compute did not reliably help (arXiv 2607.05775; the authors say they have little direct evidence on small models).
- **Multi-turn drift.** Reported (secondary source, not checked against the original, Laban et al., arXiv 2505.06120): across 15 models, accuracy fell about 39% on average when information arrived over several turns instead of in one message; models answered prematurely, built on their own earlier wrong output, and rarely recovered. A "recap" step (summarise what is known before answering) raised one model from 50.4% to 66.5%.
- **Eager and wrong calls** in local models (Docker test, v2): calling tools for greetings, wrong tool, malformed arguments, ignoring tool output.
- **Sequential dependencies** are harder than parallel ones (Less-is-More; JD Hodges test: models fired parallel calls when order mattered).

## Applying this to your project

Your agent's real action set is small, which is a big advantage:
`search_notes(query)`, `read_note(id)`, `follow_link(id, link)`, `ask_user(question)`, `propose_fact(text, source)`, `answer(text, citations)`, `insufficient_evidence()`.

Design ideas that follow from the research:
1. **One decision per step from a closed list**, enforced by a grammar (enum of action names; typed arguments). Keep it to roughly 5-8 actions so no tool retrieval is needed (Less-is-More: fewer is better).
2. **Make "I don't have enough information" and "ask the user" first-class menu items**, not a fallback. This directly targets the invent-missing-parameters failure and matches your ask-then-approve design.
3. **Let code do the deterministic work**: follow links, collect neighbours, run rules, check that a cited note exists. The model only picks the next action and writes short text.
4. **Short reasoning**: one-sentence rationale per step, or a non-thinking Instruct model; if you use a thinking model, add a ThinkBrake-style stop.
5. **Cap the number of steps** and **recap evidence** at each step into a compact working note, so context does not drift.
6. **Log every step** (state, chosen action, outcome, your approval/rejection). Later this is training data in the Agent-Distillation / TinyAgent style: ~thousands of examples, each verified APIGen-style (format, executes, semantically consistent with the vault), plus negative cases (no tool needed, missing argument).
7. Expect to **retrain per tool set** if you go the Octopus/TinyAgent route; start with prompt + grammar before any fine-tuning.

## Experiments to test the claim on your system
1. Free-form JSON tool call vs grammar-constrained action menu: valid-call rate, correct-action rate, latency.
2. All tools shown (≈15) vs only the 5-8 relevant: correct-action rate.
3. No rationale vs one-sentence vs long reasoning: accuracy, tokens, seconds.
4. With vs without explicit `insufficient_evidence` / `ask_user` options on questions whose answer is not in the vault: invented-answer rate.
5. Step cap (e.g. 4 vs 8) and recap on/off on multi-hop vault questions: accuracy by hop count.
6. Dependent (sequential) vs independent (parallel) lookups: error rate.
Each of these gives a number for the Teknopark baseline table.

## Caveats
- Octopus, TinyAgent and Less-is-More report their own benchmarks; Hammer details come from an abstract; the multi-turn 39% figure is from a secondary summary; ThinkBrake's 94.2% is an oracle bound.
- The 2607.05775 synthesis says evidence on small models is thin.
- None of these tested personal-knowledge-vault tasks.

## Sources
- Octopus v2: https://arxiv.org/pdf/2404.01744
- TinyAgent: https://bair.berkeley.edu/blog/2024/05/29/tiny-agent/ ; https://arxiv.org/abs/2409.00608
- Less-is-More: https://arxiv.org/pdf/2411.15399
- Hammer: https://arxiv.org/abs/2410.04587
- APIGen: https://arxiv.org/abs/2406.18518
- LLMCompiler: https://arxiv.org/abs/2312.04511
- ThinkBrake: https://arxiv.org/html/2510.00546v2
- Tool-use synthesis: https://arxiv.org/pdf/2607.05775
- Multi-turn degradation (secondary): https://beam.ai/agentic-insights/iclr-2026-llms-lose-accuracy-in-multi-turn-conversations
- Earlier rounds: v2-v4 in this project (Docker and JD Hodges tests, ToolRL, T1, constrained decoding papers).
