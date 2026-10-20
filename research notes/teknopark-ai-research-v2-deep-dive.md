# Teknopark AI Project: Deep Dive (Round 2, 6 Oct 2026)

Builds on `teknopark-ai-research-v1.md`. Three questions: (1) what already runs usefully on local hardware, (2) can smaller models do more work, and where does the Qwen-3B + Obsidian side project fit, (3) do funders pay for research or products, and what can be submitted.

## 1. What is actually usable locally today (measured, not marketed)

| Setup | Measured result | Source / caveat |
|---|---|---|
| gpt-oss-20b, 16 GB GPU class | ~130 tok/s, 14 GB, 100% on GPU | Single blog test, 4K context |
| Qwen3-30B-A3B, same test | ~46 tok/s, 20 GB, 23%/77% CPU/GPU split | Same test; instruction-following judged stronger than gpt-oss |
| Qwen3.5-35B-A3B on M4 Max (~20 GB at 4-bit) | MLX 107-130 tok/s; llama.cpp 66-70; Ollama 40-46 | One benchmark article; MLX weaker on prefill in other tests |
| Speculative decoding on Mac | MLX tools 1.6-2.6x on 27B+ models with built-in multi-token-prediction heads; llama.cpp Metal 11-24% *slower* | Acceptance falls ~73% / 48% / 32% by draft position; skip for small fast models |
| Multi-user serving | llama.cpp serves sequentially; vLLM ~44x throughput at 64 users on H200 | Red Hat, 8B model on a datacenter GPU |
| KV-cache compression (TurboQuant) | 31-51% VRAM saved only at 32K+ context; 5-6x slower generation in a non-upstream fork | Independent test; not interactive-ready |

Takeaways:
- The usable recipe today is a **mixture-of-experts model with ~3B active parameters** (Qwen3-30B-A3B class, gpt-oss-20b), 4-bit, on MLX (Apple) or llama.cpp (everything else). That already gives chat-speed output on a 32 GB laptop.
- "Faster engine" work is crowded and moves weekly (llama.cpp, MLX, vLLM, KTransformers). A small team will not win on kernels. Room exists in the layer above: what to run, how to schedule, cache and verify.
- Quantization to 4-bit looked neutral for tool-calling accuracy in Docker's test, so it is not the bottleneck.

## 2. Smaller models doing more work

**Test-time compute (sampling plus verification) works, with a catch.**
- Hugging Face: Llama 3.2 3B beat Llama 3.1 70B on MATH-500, and a 1B model approached 8B, using weighted best-of-N, a process reward model and diverse verifier tree search. The catch: the verifier was a separate 8B model, only verifiable tasks (math, code) were tested, and the authors list *self*-verification as unsolved.
- T1 (arXiv 2504.04718): tool-integrated verification (code interpreter, retriever) filters candidates first, then a small reward model scores the rest; a 1B model beat 8B on math. Tools act only as rejection filters.
- **Pure self-checking is weak.** Huang et al. (2023): intrinsic self-correction without external feedback did not help reasoning; GPT-3.5 fixed 7.6% of wrong GSM8K answers but broke 8.8% of right ones; apparent gains often equal plain self-consistency (majority vote). These are older models, so re-measure, but design the loop around *external* checks.

**Tool-calling with small models is feasible but fragile.**
- JD Hodges (13 models, 40 cases, Q4_K_M on a Strix Halo): Qwen3.5-4B (3.4 GB) 97.5% pass, Nemotron Nano 4B 95%, GPT-OSS-20B 85%, Phi-4-mini 57.5%, Gemma-3-4B 55%, xLAM-2 8B 15% (partly chat-template incompatibility in the serving layer).
- Docker (21 models, M4 Max): Qwen3-14B Q4 F1 0.971 but ~142 s per interaction; Qwen3-8B 0.933 at ~84 s; Gemma3-4B 0.733. Failure modes: calling tools when not needed, wrong tool, malformed arguments, ignoring tool output.
- Constrained decoding (XGrammar) lifted schema validity from 78.6-92.9% to 100% on 0.6B-4B models, but multi-step failures remain (small models emitted one call when two were needed). A separate paper reports 3.6-8.2x latency overhead for constrained decoding in some implementations. The two papers disagree on cost, so test in your own stack.
- NVIDIA position paper: most agent work (tool calls, formatted output) can move to <10B models; proposes collecting agent traces and LoRA-fine-tuning specialist small models.

**Memory over linked notes already has prior art.**
- A-MEM (arXiv 2502.12110): Zettelkasten-style notes with LLM-generated keywords, tags and links, plus memory evolution; tested with Qwen 1.5B/3B and Llama 3.2 1B/3B via Ollama on LoCoMo; roughly 1.2-2.5K tokens per query vs 16.9K for a baseline.
- Graph-RAG study (arXiv 2506.05690): graph retrieval wins on multi-hop and synthesis questions (HippoRAG2 53.4% vs 42.9% for vanilla RAG on one set) but not on simple fact lookup, and some variants cost 100K-331K tokens per query; HippoRAG2 ~1K.
- Many Obsidian + Ollama plugins and "LLM wiki" projects exist. "Chat with your vault" alone is not novel.

## 3. Where the side project fits

Side project: ~3B Qwen Instruct calls functions, re-checks its own answers, and reads/writes an Obsidian vault.

What is likely **not** novel: self-reflection loops; vault RAG; Zettelkasten agent memory (A-MEM).

What looks **open** (my synthesis, not a published claim; confirm with a proper literature search before writing it into an application):
1. **A human-authored link graph as the external verifier.** Verification research needs an external signal. Wikilinks plus note contents give a cheap, local one: does the cited note exist, do linked neighbours contradict the claim, does the answer follow from the 1-hop context. A-MEM builds links with an LLM; using hand-curated links as ground truth for verification was not in what I read.
2. **Latency- and energy-budgeted test-time compute on a laptop.** The published work assumes server GPUs and extra 8B verifiers. Choosing how many samples/verifications to run under a time budget on a 16-32 GB machine, with prefix caching, constrained decoding and speculative decoding, is an engineering-plus-research question.
3. **Turkish and domain evaluation.** Small-model tool-calling and verification results are English-centric; a Turkish benchmark and a KVKK-friendly local deployment is a gap (see v1).

Measurable hypothesis example: "A 3-4B model with link-graph verification and budgeted sampling reaches at least X% of a 14B model's tool-call and answer accuracy on [benchmark], within Y seconds on a 16 GB laptop." Baselines to beat: single pass, self-consistency majority vote (3/5/9 samples), constrained decoding alone, and a 14B model.

## 4. Do the funders pay for research or for a product?

**Short answer: they pay for R&D that ends in a commercial product, not for pure research and not for finished-product polishing.**

- **Teknopark admission and the tax incentives** rest on the project being genuine R&D. Evaluators ask: genuine R&D or routine engineering; real technical uncertainty and untested methods; concrete methodology, work packages, timeline and staffing; team competence; and a commercialization path (market, competitors, revenue). Rejection triggers: copying existing market solutions, routine software services, undefined methods, mismatched team, no commercial application. Not recognized as R&D: marketing and market surveys, quality control/serial production, routine software activity, production infrastructure. (Teknopol Istanbul, Bursa Teknopark)
- **TÜBİTAK 1501/1507** fund industrial R&D at SME companies with a product/process outcome (v1 has the dates and rates).
- **Pure/basic research** is funded through academic programs (1001, 1003 etc.) which need a university principal investigator; not a fit for a company team unless you partner with a university (1505 and 1711 style consortia).
- **TÜBİTAK 1512 BiGG / 1812** target student/graduate entrepreneurs: stage 1 acceleration, stage 2 grant for prototype/feasibility, stage 3 can lead into 1507. 1812 invests 1.35M TL for 3% equity (2026-1 stage-2 window closed 3 Jul 2026; next call not yet announced).
- **International:** Eurostars via TÜBİTAK 1709: Turkish SME can lead, needs a partner from another Eurostars country, 75% support for SMEs, up to 36 months, market-oriented. Call 12 opens 17 Dec 2026, deadline 4 Mar 2027. Pre-project steps run through PRODİS.

## 5. What you can work on and submit (ranked)

1. **Verified small-model agent for private knowledge (Turkish-capable).** Applied R&D with measurable hypotheses; product = local assistant/SDK for firms with sensitive documents. Fits 1507 (budget cap needs confirming) and Teknopark admission.
2. **Budgeted test-time compute scheduler for on-device models.** More "engine-level", more novel, harder to commercialize alone; good as a work package inside #1.
3. **Turkish tool-calling and small-model evaluation suite + open dataset.** Low cost, publishable (arXiv/workshop), strengthens #1 and supports team credibility; weak commercialization alone.
4. **Open-source release plus paper** as a no-funding fallback: results on your loop vs baselines are valuable even if no grant is won.

Do not lead with "run bigger models on a laptop": proven today via MoE plus MLX/llama.cpp, crowded, and hard to show technical uncertainty you can own.

## 6. Open items
- Measure the side project against the baselines above before claiming any improvement.
- Confirm company/Teknopark status (1507 is for SME capital companies; 1512 for student/graduate founders).
- Verify the exact 1507 budget cap in the call text and the VAT/Ar-Ge-indirimi interplay with an accountant.
- Several speed numbers come from single blog tests; re-run on your own hardware.

## Sources
- Local speed: https://www.glukhov.org/llm-performance/benchmarks/qwen3-30b-vs-gpt-oss-20b/ ; https://markaicode.com/benchmarks/hugging-face-qwen-25-m4-max-latency-benchmark/ ; https://modelfit.io/blog/speculative-decoding-mac-llm/ ; https://developers.redhat.com/articles/2026/06/15/llamacpp-vs-vllm-choosing-right-local-llm-inference-engine ; https://dev.to/defilan/i-tested-turboquant-kv-cache-compression-on-consumer-gpus-heres-what-actually-happened-beg
- Test-time compute: https://venturebeat.com/ai/hugging-face-shows-how-test-time-scaling-helps-small-language-models-punch-above-their-weight ; https://arxiv.org/html/2504.04718v2
- Self-correction: https://www.alphaxiv.org/overview/2310.01798v1
- Tool calling: https://www.docker.com/blog/local-llm-tool-calling-a-practical-evaluation/ ; https://www.jdhodges.com/blog/local-llms-on-tool-calling-2026-pt1-local-lm/ ; https://arxiv.org/html/2609.23742v1 ; https://arxiv.org/html/2605.02363v1 ; https://arxiv.org/pdf/2506.02153
- Memory/graphs: https://arxiv.org/html/2502.12110v1 ; https://arxiv.org/html/2506.05690v3
- Funding: https://teknopolistanbul.com/teknopark-basvurularinda-proje-degerlendirmesi/ ; https://bursateknopark.com/bursateknopark-proje-degerlendirme-kriterleri/ ; https://tubitak.gov.tr/en/funds/sanayi/ulusal-destek-programlari/1512-entrepreneurship-support-program ; https://tubitak.gov.tr/sites/default/files/2026-03/1812-2026-1_Cagri_Duyurusu_260225.pdf ; https://tubitak.gov.tr/en/funds/industrial/international-support-programs/1709-eureka-eurostars ; https://www.eurekanetwork.org/programmes-and-calls/eurostars/eurostars-call-12-for-projects-deadline-march-2027/
