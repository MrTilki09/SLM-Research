# Round 3: Self-growing memory, ideas for the side project, and a Teknopark-ready framing (6 Oct 2026)

Builds on v1 (funding, equipment, market) and v2 (local inference, small-model methods).

## 1. Where the side project stands

Current behaviour: local ~3B Qwen Instruct, function calling, Obsidian vault as memory. If no supporting fact is found it asks the user ("What is your age?"). Goal: make it self-sustaining by using facts to generate new facts; then run accuracy tests, tune for efficiency, maybe fine-tune, and give it a planning/automation role (WhatsApp).

Two things you already have that map to active research areas:
- "No fact found, so ask" is **abstention / clarification-seeking**. Research says this is hard: in AgentAbstain, the best of 17 frontier models reached only 59.5% paired accuracy and 13 of 17 scored under 50%; agents act correctly ~81% of the time but abstain correctly only ~59%; missing-parameter cases were ~1.5x harder than tool limitations. "Ask or Assume?" got gains from a separate intent agent but used Claude Sonnet 4.5, and the authors note smaller open models lack the calibration. A 3-4B model that asks at the right moments, grounded in whether the vault contains evidence, is a real open question.
- "Facts generate facts" is **memory consolidation / inference**, which the literature shows is dangerous when done naively (next section).

## 2. The main risk of self-growing memory (and what to do about it)

- **"Useful Memories Become Faulty When Continuously Updated by LLMs" (arXiv 2605.12978).** Repeated LLM consolidation first helps, then drops *below* the no-memory baseline. One model that solved 100% of ARC-AGI problems without memory failed 54% of them after consolidation. Mechanisms: merging unrelated episodes, over-generalizing (losing the conditions where a lesson applies), overfitting to a narrow stream. Tested including Qwen3.5 4B/9B/27B. Best mitigations: keep raw episodes as first-class evidence, gate abstraction (retain / delete / consolidate decisions), keep an episodic store separate from an abstract store; "episodic management only" matched or beat full auto-consolidation.
- **ConsistencyGate (arXiv 2607.22962).** Admission control: ask the model K=5 verification questions before writing a fact; admit if average support >= 0.7. Cut contamination from 50% to ~34% on conversational data (near-oracle on a synthetic set), but it was evaluated with 32B-70B models and recall on implicit facts was only 58%. Open: does it work with 3-4B models?
- **Rule-based derivation instead of LLM derivation.**
  - Lemmalog (open-source, ~313 stars): Datalog engine as agent memory; LLM extracts base facts at the boundary, rules derive new facts, every fact carries provenance, updates are incremental, MCP server. Exploratory.
  - NeuSymMS (arXiv 2605.17596): LLM only extracts triples with confidence; a CLIPS rule engine classifies, detects contradictions and retracts outdated facts; short-term/long-term tiers. **No empirical evaluation yet**, which is the opening.
  - Implication: derive facts with deterministic rules (e.g. birth date -> age; "works at X" + "X located in Y" -> works in Y) and let the LLM only extract and verify; this keeps provenance and avoids compounding hallucinations.
- **Sleep-time compute (Letta/UC Berkeley).** Do the consolidation/inference work while idle, in a separate background agent, so the answering path stays fast. Fits an Obsidian vault: nightly "dream" pass that proposes derived notes into a *staging* area for review.
- **Benchmarks barely test the write step.** Public memory benchmarks grade retrieval; the write step (what to keep) is "barely measured" and none measure forgetting. This is exactly what you would be measuring.

## 3. Ideas you could add to the project (ordered by value for you)

1. **Provenance on every fact.** Each note/fact stores source (user said / document / derived), timestamp, confidence, and a pointer to supporting notes. Derived facts are labelled `derived` and never treated as ground truth for further derivation until confirmed (stops error compounding).
2. **Two stores.** Raw episodes (what the user actually said) and an abstract/derived layer; the abstract layer is rebuildable from raw. Mirrors the mitigation that worked best in 2605.12978. In Obsidian: folders or frontmatter flags, links from derived notes back to sources.
3. **Write-gate.** Before a derived fact is saved: rule check, then contradiction check against linked neighbours, then (optionally) K-sample self-consistency (ConsistencyGate style); failures go to a "pending" note for you to confirm. Measure how many bad facts it blocks vs good facts it blocks.
4. **Rule engine for derivations** (Datalog/CLIPS-style, or even plain Python rules) with the LLM limited to extraction and phrasing.
5. **Calibrated ask-vs-answer policy.** Decide to ask when retrieval returns no supporting note or conflicting notes, otherwise answer with citations. Tune the threshold on a labelled set; report ask-rate vs error-rate curve.
6. **Temporal validity.** Facts like age or job change. NeuSymMS lists missing interval-based validity as a limitation; LongMemEval has a "knowledge updates" category. Store `valid_from`/`valid_until`.
7. **Sleep-time pass.** Nightly background job proposes derived facts and contradictions; you approve in the morning. Keeps interactive latency low on a small model.
8. **Dedicated 4B model for the structured jobs** (fact extraction, ask/abstain decision, tool-call formatting) via LoRA, kept separate from general chat. Qwen3.5-4B scored 97.5% in a local tool-calling test, so start from a strong base and only fine-tune what baselines show failing.
9. **Constrained decoding for tool-call JSON** (structure fixed to 100% validity on 0.6-4B models), but multi-step errors remain, so still test sequences of calls.

## 4. How to test accuracy (pick one thing to improve)

Recommended single focus: **"derived facts: does adding them raise answer accuracy without raising the wrong-fact rate?"** It tests the core novelty and gives numbers a Teknopark reviewer can read.

Measure at least:
- answer accuracy on your own question set (aim for 100-300 questions, with ground truth you wrote);
- derived-fact precision (share of auto-derived facts that are correct) and **contamination rate** (wrong facts that entered memory and later influenced answers);
- abstention accuracy (asked when it should, answered when it could) and ask-rate;
- knowledge-update accuracy (answers change correctly after a fact changes);
- latency and tokens per query on the target laptop.

Conditions to compare: no memory; vault retrieval only; retrieval + LLM-derived facts (naive); retrieval + rule-derived facts + write-gate; optionally a larger model (8-14B) as a reference.

Public benchmarks to borrow structure from: LongMemEval (extraction, multi-session reasoning, temporal reasoning, knowledge updates, abstention; 500 questions), LoCoMo (~1,540 questions), BEAM (1M-10M tokens). Treat vendor-reported scores skeptically: one independent run measured Mem0 open-source at 32.4% on LongMemEval vs 93.4% self-reported; scores depend on judge model and settings. Publish your judge and settings.

## 5. Fine-tuning notes
- QLoRA fine-tuning of Qwen3-4B/8B fits a 16 GB GPU (Unsloth docs); Unsloth also has a GRPO notebook for Qwen3-4B (reinforcement learning with verifiable rewards, e.g. reward = fact derived correctly per the rules).
- Qwen3 caution: fine-tuning on non-reasoning data can hurt reasoning; docs suggest roughly 75% reasoning / 25% non-reasoning examples.
- Order of work: baseline first, then fine-tune only the failing sub-task, then re-run the same tests. Fine-tuning an existing model on a known task, without a new method, is unlikely to count as R&D by itself.
- Training data from your own vault is personal data: keep it local; do not paste it into commercial AI tools.

## 6. WhatsApp and "planning/automation" role
- **Official WhatsApp Business API:** since 15 Jan 2026 (new users since 15 Oct 2025) general-purpose AI assistants are banned. Allowed: customer support/FAQ, order tracking, appointment confirmations and reminders, lead qualification and booking, transactional notifications. A personal general assistant is not viable on the official API; a task-specific business assistant is.
- **Unofficial libraries (Baileys, whatsapp-web.js):** work for personal use, but violate WhatsApp's terms; reports describe bans without warning (one source cites typical lifespans of 2-8 weeks for automated accounts; treat as anecdotal). Use a dedicated number if at all, and do not build a commercial product on it.
- **Practical options:** a task-specific business flow on the official API (booking, reminders, lead qualification) for a Turkish SME vertical; or Telegram/Signal/Matrix or a local app for the personal assistant prototype; keep the channel as a thin adapter so it can be swapped.
- Existing personal-agent frameworks (OpenClaw, Hermes Agent) already provide messaging gateways; study them before building your own channel layer.
- Product idea to evaluate (my inference, needs customer validation): a local, private, task-specific assistant for small businesses/professionals whose customers use WhatsApp: remembers customer facts, asks when information is missing, books and reminds, with data staying local for KVKK.

## 7. Teknopark-ready framing

**What will NOT count as R&D** (Law 5746 regulation as summarized by a tax lawyer): routine software; integrating existing libraries; routine configuration; website development with existing software; bug fixes and customer-specific configuration without technological uncertainty. So "Qwen + Obsidian + WhatsApp connector" is engineering, not the project. The R&D is the unknown: *can a 3-4B local model maintain a self-growing memory that stays accurate?*

**Evaluators look for** (Teknopol Istanbul, Bursa Teknopark, TÜBİTAK form): genuine R&D vs routine engineering, technical uncertainty, concrete methods and work packages, numeric success criteria, team competence, commercialization, honest risks and Plan B, and a comparison against existing alternatives (literature and competitor table). The TÜBİTAK 1501/1507 form has sections: B.4 measurable targets/methodology, B.5 innovative aspects (comparison tables), C work plan with Gantt, D economic benefits (five-year projection), E risk, F budget.

**Draft project title (EN):** Evidence-gated, rule-assisted self-growing long-term memory for small local language models.
**Draft title (TR):** Küçük yerel dil modelleri için kanıta dayalı, yazma kapılı ve kural destekli kendini geliştiren uzun dönem hafıza.

**Core problem:** Local small models are needed where data cannot leave the device (KVKK), but their memory degrades or gets contaminated when they write and derive facts on their own.

**Research questions / hypotheses (fill the numbers from your baseline):**
- H1: Rule-derived facts with provenance raise answer accuracy by at least X points over retrieval-only without raising contamination above Y%.
- H2: A write-gate (rules + contradiction check + sampling) reduces contamination by at least Z% relative to ungated LLM-derived facts, at under N seconds extra latency on a 16 GB laptop.
- H3: A calibrated ask-vs-answer policy on a 3-4B model reaches at least A% abstention accuracy with ask-rate under B%.
- H4 (optional): LoRA/GRPO specialisation of the 4B model for extraction and ask/abstain improves H1-H3 beyond prompt-only.

**Work packages (draft):** WP1 literature/patent review and benchmark design (own question set, LongMemEval-style subsets, Turkish subset); WP2 memory architecture (two stores, provenance, temporal validity); WP3 rule-based derivation engine; WP4 write-gate and contamination experiments; WP5 ask/abstain policy and calibration; WP6 optional fine-tuning; WP7 efficiency on target hardware (latency, tokens, memory); WP8 pilot with a vertical (e.g. booking/reminder assistant) and commercialization plan.

**Novelty claim to test (not yet verified):** neuro-symbolic memory with deterministic derivation exists only as an unevaluated proposal (NeuSymMS) and an exploratory Datalog tool (Lemmalog); write-gating work uses 32B-70B models; consolidation-failure work shows the problem but not a small-local-model, human-curated-link solution; abstention research is on frontier models. A proper literature and patent search is required before claiming this.

**Equipment (project budget):** one 16-24 GB NVIDIA GPU workstation or equivalent for QLoRA/GRPO, plus a Mac or unified-memory machine for MLX and an everyday-laptop target for latency tests. Under the v1 rules, list them in the budget and keep them exclusively for R&D.

**Commercialization:** private memory layer / assistant for KVKK-sensitive small businesses; task-specific WhatsApp flows on the official API; licence per business plus setup. Needs validation interviews.

**Timeline note:** 1507 pre-registration closes 9 Nov (call closes 11 Nov), which is tight without baseline numbers and an SME company. Teknopark admission and the next 1507 call (calls historically in Jan-Feb and Jul-Aug) are more realistic; spend the next weeks producing baseline results, which also strengthen the application.

**TÜBİTAK generative-AI rule:** TÜBİTAK's Jan 2026 guide requires disclosing significant AI use in applications (tool name/version, sections, nature of use) and says never to put unpublished research ideas, personal data or trade secrets into commercial AI tools. Check this before using any AI assistant (including this one) to draft the proposal text.

## 8. Open questions for you
- Do you have a company (needed for 1507) or are you entering a Teknopark as a new company / via incubation?
- Have you measured the current loop (single pass vs verified)? Even 30 questions would help.
- Which Qwen exactly (2.5-3B-Instruct, 3-4B-Instruct-2507)? Which runtime (Ollama, llama.cpp, MLX)?
- Target user for the product (you personally, SMEs, a specific profession)?
- The "forms" in your original note: which forms?

## Sources
- Memory failure and gating: https://arxiv.org/pdf/2605.12978 ; https://arxiv.org/html/2607.22962
- Found but not read (worth reading for the literature review): https://arxiv.org/html/2603.11768v1 (governed evolving memory framework) ; https://arxiv.org/html/2604.16548v1 (long-term memory security survey) ; https://arxiv.org/html/2606.25161v1 (TrustMem)
- Neuro-symbolic memory: https://arxiv.org/html/2605.17596v2 ; https://dev.to/sun_young_517829fc09d0c05/lemmalog-agent-memory-as-a-deductive-database-not-another-vector-store-2ima ; https://github.com/JordyZomer/lemmalog
- Sleep-time compute: https://www.letta.com/blog/sleep-time-compute/
- Asking/abstaining: https://arxiv.org/html/2603.26233v1 ; https://arxiv.org/html/2607.10059v1
- Memory benchmarks: https://mem0.ai/blog/ai-memory-benchmarks-in-2026 (vendor source) ; https://dev.to/everest_an/-i-benchmarked-ai-agent-memory-in-2026-and-the-numbers-tell-a-different-story-than-the-marketing-2ae4
- Fine-tuning: https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune
- WhatsApp: https://respond.io/blog/whatsapp-general-purpose-chatbots-ban ; https://zylos.ai/research/2026-01-26-whatsapp-api-automation/ ; https://www.buildmvpfast.com/blog/whatsapp-ai-agent-open-source-self-hosted-api-2026
- R&D definition and proposals: https://www.fatiharas.com/ar-ge-sayilmayan-faaliyetler/ ; https://teknopolistanbul.com/tubitak-1507-ve-1501-destekleri-ar-ge-proje-yaziminda-dikkat-edilmesi-gereken-kritik-noktalar-nelerdir/ ; https://tubitak.gov.tr/sites/default/files/2024-09/1501_1507_proje_oneri_bilgileri_formu_hazirlama_kilavuzu_agy100-101.pdf ; https://teknopolistanbul.com/teknopark-basvurularinda-proje-degerlendirmesi/ ; https://bursateknopark.com/bursateknopark-proje-degerlendirme-kriterleri/
- TÜBİTAK generative AI guide: https://tubitak.gov.tr/sites/default/files/2026-01/UYZ_Rehberi_v04_TR.pdf
- Teknopark vs R&D center: https://gokaygul.com/tr/blog/teknopark-arge-merkezi-nhm-karsilastirma-2026/
