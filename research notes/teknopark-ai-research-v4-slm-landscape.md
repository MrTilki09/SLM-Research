# Round 4: What exists for making small language models more capable (learning map), 7 Oct 2026

Purpose: before inventing anything, know the field. This is organised by *lever* (what you change to make a small model do more), with measured results, a pointer to your project, and a small experiment per lever. Builds on v1-v3.

Correction to v3: I read "facts generate facts" as automatic. Your design is different: the model only *proposes* facts as questions, and a fact becomes knowledge only if you approve. That is the strongest mitigation the memory literature offers (an external check on every write), so most of the "self-contamination" risk in v3 applies much less to you. What is left, and what the literature has barely studied, is **how good the proposed questions are** (see lever 7).

Evidence quality note: most numbers below come from single papers, often on different models and benchmarks, many from 2026 preprints I could read only via summaries. Treat them as pointers to read, not as settled facts.

## The levers

### 1. Training-time: distillation (teach the small model from a bigger one)
- **Small models learn badly from long expert reasoning.** "Small Models Struggle to Learn from Strong Reasoners" (arXiv 2502.12143): models up to ~3B do better on short chain-of-thought than long (Qwen2.5-1.5B 34.2% vs 27.0%), and sometimes better with a *smaller* teacher; mixing long+short (1:4) gave +8 points on MATH/AMC for Qwen2.5-3B-Instruct.
- **Agent distillation** (arXiv 2505.17612): distill a teacher *agent's whole trajectory* (retrieval + code tool use), not just reasoning; 0.5B/1.5B/3B students became competitive with next-size-up models trained on chain-of-thought; adds a "first-thought prefix" to improve teacher trajectories and self-consistent action generation at test time.
- Also found, not read: on-policy distillation survey (arXiv 2604.00626), step-wise on-policy distillation for SLM agents (arXiv 2605.07725).
- Your project: you could record your own agent traces (question, retrieval, tool calls, approved answers) as training data later.

### 2. Training-time: reinforcement learning with verifiable rewards (RLVR / GRPO)
- **Reasoning, cheap:** 1.5B model, 4 GPUs, 24 hours, ~$42, 7,000 samples: AMC23 63% -> 80%, but unstable after 150-200 steps and drifted to non-English output (arXiv 2503.16219).
- **Tool use:** ToolRL (arXiv 2504.13958): GRPO on Qwen2.5 1.5B/3B/7B and Llama-3.2-3B gave ~17% over base on BFCL v3 (the function-calling benchmark) and ~15% over SFT-only; lessons: fine-grained rewards (tool name, parameters, values) beat binary; longer reasoning is not better.
- **Small search agents:** Qwen3.5-0.8B trained with RL reached 0.352 exact-match vs 0.092 untrained on multi-hop QA for roughly $120-140 per epoch of rented GPUs (arXiv 2609.28765). Finding: sparse exact-match reward (the Search-R1 default) was worst even on exact match; dense F1 rewards worked better. "Small-model RL needs its own reward study."
- **Tool = solver:** a Qwen2.5-3B trained with GRPO to write Prolog and execute it beat SFT by 10+ points on GSM8K (90% vs 79% validation) and gave auditable reasoning (arXiv 2512.07407). Relevant to a rule engine for your facts.
- **Memory management by RL:** Memory-R1 (arXiv 2508.19828): a Memory Manager (ADD/UPDATE/DELETE/NOOP) plus an Answer Agent trained with RL on only 152 QA pairs; 28% relative F1 gain over the strongest baseline with LLaMA-3.1-8B (the paper's own setup); tested on Qwen2.5 3B/7B/14B.
- Your project: RL needs a reliable score. Your own approved-fact question set can be that score, but only after the baseline harness exists.

### 3. Training-time: data and architecture (what the model builders do)
- SLM survey (arXiv 2501.05465): quality synthetic data (Phi-style textbooks), distillation, grouped-query attention and state-space hybrids, quantization (GPTQ, AWQ), pruning, speculative decoding. "Effective size" idea: Mistral-7B behaves like a much bigger older model. Known gaps: long context, cross-domain transfer, multi-step reasoning.
- Practical takeaway: base-model choice matters more than anything you can do on top. In one local tool-calling test a 4B Qwen beat models 5x larger; Docker's test found Qwen3 8B/14B the best local options (v2).

### 4. Inference-time: spend more compute per question
- **Parallel:** sample N answers, pick by vote or verifier (self-consistency, best-of-N, process reward models). Hugging Face: 3B beat 70B on MATH-500, but with an 8B verifier and only on checkable tasks.
- **Tool-verified:** T1 (v2): tools reject bad candidates first; 1B beat 8B on math.
- **Sequential:** s1 "budget forcing": force the model to keep thinking by appending "Wait"; 1,000 curated examples + a 32B model reached AIME24 56.7% and scaled with more thinking up to ~6 iterations (arXiv 2501.19393). Small models were not tested in that paper.
- **Limits of self-checking:** Huang et al. (v2): intrinsic self-correction does not help reasoning; use external signals.
- Your project: your "check yourself multiple times" loop belongs here. External signals available to you: vault evidence and your approval.

### 5. Inference-time: prompts and context that improve themselves (no weight changes)
- **GEPA** (arXiv 2507.19457): LLM reflects on failures and evolves prompts, keeping a Pareto pool of candidates. On Qwen3-8B and GPT-4.1-mini: up to 19% over GRPO (10% on average) using up to 35x fewer trials, and 10-11% over MIPROv2; ~2,000-7,000 rollouts per task. Optimises instructions only. Smaller than 8B not tested. Available through DSPy.
- **ACE, Agentic Context Engineering** (arXiv 2510.04618): a Generator, Reflector and Curator grow an "evolving playbook" with small *delta* updates to avoid "context collapse"; +10.6% on agent tasks (AppWorld) and +8.6% on finance tasks, 86.9% lower adaptation latency, but only works when there is a reliable feedback signal.
- Your project: both need a score and fit your approval gate: the curator could propose playbook lines that you approve, the same way facts are approved.

### 6. System-level: routing, cascades and small+large cooperation
- **Cascades:** small model first, escalate when uncertain. UCCI (arXiv 2605.18796): token-margin uncertainty calibrated with isotonic regression (calibration error 0.12 -> 0.03) saved 31% cost on a 75,000-query entity-extraction workload (4B small, 12B large, vLLM on H100s) at the same F1; it compares itself to FrugalGPT and RouteLLM (both named there, not read by me).
- **Adaptive retrieval:** TARG (arXiv 2511.09803): decide once, from a 20-token draft's uncertainty margin, whether to retrieve at all; cut retrieval 70-90% with equal or better accuracy on Qwen2.5-7B and Llama-3.1-8B. Contrast: Self-RAG needs special training tokens.
- Your project: the *same uncertainty signal* could decide "answer / look up / ask the user / escalate to a bigger local model".
- Survey of SLM-LLM collaboration: ACM Computing Surveys 3768165 (found, not read).

### 7. Memory and retrieval (where your project lives)
- **Taxonomy** (arXiv 2603.07670): memory = write, manage, read. Types: working, episodic, semantic, procedural. Control: heuristic, prompted, learned (RL). Write-path operations: filter, canonicalise, deduplicate, score, tag with source/confidence. Open problems named: principled consolidation, causal retrieval, trustworthy reflection (needs external validation), learning to forget, memory governance. "Long context is not memory." Proposed four-layer evaluation: task success, memory quality (contradiction, staleness), efficiency, governance.
- **Systems:** A-MEM (Zettelkasten-style, tested with Qwen 1.5B/3B, Llama 3.2 1B/3B; v2), Memory-R1 (above), Mem0, Letta/MemGPT (sleep-time compute), Zep, HippoRAG/LightRAG/GraphRAG (graph retrieval wins on multi-hop, not simple lookups; v2), Lemmalog and NeuSymMS (rule-based memory; v3).
- **Failure of auto-consolidation:** arXiv 2605.12978 (v3). Your approval gate is the mitigation they recommend in spirit.
- **Benchmarks:** LoCoMo, LongMemEval, BEAM, MemBench, MemoryAgentBench (the one that tests selective forgetting), MemoryArena (models near-perfect on LoCoMo fell to 40-60% on interdependent multi-session tasks). Mostly they grade retrieval, rarely the write step.
- **Asking the user questions to learn about them** (closest to your design):
  - Latent-information discovery benchmark (arXiv 2510.17132): models must uncover hidden user preferences by asking; success ranged 32% to 98% depending on topic and number of hidden attributes (shopping 20-50%, medical ~90%); two failure types: *preference reinforcement error* (recognised, later contradicted) and *preference dilution* (acknowledged, only partly applied). Qwen2.5-7B-Instruct was competitive among open models.
  - Clarification-seeking: "Ask or Assume?" and AgentAbstain (v3); preference-elicitation question generation (arXiv 2510.12015).
  - Human-approved memory writes: UX study "Users' Expectations and Practices with Agent Memory" (ACM CHI EA 2025; found, not read), and practitioner posts on only-confirmed-facts designs.
  - I did not find a benchmark that scores *how good the questions are for building a personal knowledge base with a small local model*. This is a candidate gap; verify with a proper search.

### 8. Tool use and structured output
- Small models with constrained decoding (v2) and RL for tool use (above). Benchmarks: BFCL v3/v4, API-Bank. Frameworks and a 13-model local test (v2).

## Map of the field to your project

| Your component | Closest research | Status of evidence |
|---|---|---|
| ~3B model calling functions | ToolRL, constrained decoding, Docker/JD Hodges tests | Strong, measurable |
| Vault lookup (links) | A-MEM, HippoRAG, TARG | Strong |
| "Not found, so ask" | AgentAbstain, Ask or Assume, latent preference discovery | Hard problem; weak on small models |
| User-approved facts | Memory taxonomy write-path, contamination papers | Mitigates the main known risk |
| Check itself multiple times | test-time scaling, T1, Huang et al. | Needs external signal |
| Later: fine-tuning | Agent distillation, Mix distillation, GRPO | Cheap but needs a test set |

## Small experiments (in order; each gives a number you can reuse in a proposal)
1. **Harness.** 50-100 questions you wrote, tagged: answerable from vault, needs ask, ambiguous. Metrics: answer accuracy, abstention accuracy, ask rate, tool-call validity, latency.
2. **Loop vs baselines.** Single pass vs self-consistency (N=3,5) vs your verify loop; report accuracy and seconds.
3. **Uncertainty signal.** Log token margin (top-1 minus top-2 probability) for answers; see if it predicts errors; if it does, use it to choose answer / ask / escalate (TARG and UCCI style).
4. **Prompt optimisation.** Run DSPy GEPA on your tool-calling and question-generation prompts against the harness. No weights change. (Paper tested Qwen3-8B, not 3B: check.)
5. **Question quality.** For each question the system proposes, record: you approved, edited, rejected, or "already knew"; compute acceptance rate, redundancy, and user effort per approved fact. Compare question-generation strategies.
6. **Playbook (ACE-style).** Let it propose short lessons from failures; you approve; re-run the harness.
7. **Only then** consider LoRA/GRPO on the failing sub-task, using the harness as the reward.

## Reading order (about 4 weeks, 2-3 papers/week)
1. Week 1, orientation: SLM survey (2501.05465); agent memory survey (2603.07670).
2. Week 2, small models that act: ToolRL (2504.13958); Agent Distillation (2505.17612); Small Models Struggle to Learn from Strong Reasoners (2502.12143).
3. Week 3, memory and asking: A-MEM (2502.12110); Memory-R1 (2508.19828); latent information discovery (2510.17132); AgentAbstain (2607.10059).
4. Week 4, reliability and efficiency: Useful Memories Become Faulty (2605.12978); TARG (2511.09803); GEPA (2507.19457); optionally ACE (2510.04618) and UCCI (2605.18796).

## Teknopark angle (my synthesis, verify before use)
Crowded, general-purpose levers (distillation, GEPA/DSPy, ACE, cascades, tool RL) are published and have open code; using them is engineering. What looks less covered, for a project built on your design: (a) human-approved memory built by *model-proposed questions*, evaluated for question quality and user burden; (b) doing it with a 3-4B model fully local; (c) Turkish. Frame the R&D around measurable hypotheses on those, with the established methods as baselines. Do a real literature and patent search first.

## Found but not read (for the literature review table)
Search-R1 (arXiv 2503.09516, access blocked in this session), VerlTool (2509.01055), Verifiable Process Rewards for Agentic Reasoning (2605.10325), Self-RAG, CRAG, FrugalGPT, RouteLLM, TrustMem (2606.25161), memory-security survey (2604.16548), stealthy memory injection in personal agents (2607.05189), "When to Ask a Question" (2605.11240), Tri-agent clarification evaluation (2609.02054), AI interviewer adaptive questioning (Scientific Reports 2026).

## Sources
- https://arxiv.org/html/2501.05465v2 (SLM survey) ; https://arxiv.org/html/2603.07670 (agent memory survey)
- https://arxiv.org/html/2502.12143v3 ; https://arxiv.org/abs/2505.17612 ; https://arxiv.org/html/2503.16219v2 ; https://arxiv.org/html/2504.13958v1 ; https://arxiv.org/html/2609.28765v1 ; https://arxiv.org/html/2512.07407v1 ; https://arxiv.org/pdf/2508.19828
- https://arxiv.org/pdf/2501.19393 (s1) ; https://arxiv.org/html/2507.19457v1 (GEPA) ; https://arxiv.org/html/2510.04618v1 (ACE) ; https://arxiv.org/html/2605.18796 (UCCI) ; https://arxiv.org/html/2511.09803v2 (TARG)
- https://arxiv.org/html/2510.17132v1 ; https://arxiv.org/abs/2510.12015
- Earlier rounds: v2 and v3 source lists in this project.
