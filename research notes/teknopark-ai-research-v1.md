# Teknopark AI Project: Research Round 1 (6 Oct 2026)

Goal: choose an AI project for a Teknopark company that (a) solves a real problem, (b) is innovative enough to qualify as R&D, (c) lets the team buy devices as project equipment.

## 1. What the evidence says about the problem

- **Adoption is low and the barrier is skills, not interest.** TÜİK 2026: 14% of Turkish enterprises use AI (7.5% in 2025). Among non-adopters, 72.3% cite lack of technically skilled staff as the main barrier; legal uncertainty, data security and cost follow. Only 8.3% plan to adopt. (ShiftDelete / TÜİK)
- **Data sovereignty drives on-prem demand.** Banks frame GenAI as a "where do we run it" question because of BDDK, KVKK, DORA/AI Act exposure; token-based cloud cost is also unpredictable at 24/7 scale. (cbot.ai)
- **Turkish is expensive for LLMs.** Same meaning takes more tokens than English, which raises cost and latency and shrinks effective context. Turkish evaluation data and specialised-domain (legal, medical) quality remain weak. (sukruyusufkaya.com, arXiv 2602.06942)
- **Local Turkish models exist but are fragmented.** Kumru (VNGRS, 7B; 2B Apache-2.0 download), Trendyol LLM 8B (Apache-2.0), Turkish-Gemma 9B, HAVELSAN MAIN (proprietary), Turkcell LLM 7B (unmaintained since Apr 2024), EVREN (free API until 1 Nov 2026), BİLGE (not public). (yapayzeka.ai)
- **Turkish on-prem vendors exist but are thin on specifics.** E.g. TURK AI: 0.5B-13B models, annual licence, no published hardware specs or benchmarks. Gap = transparent, benchmarked, easy-to-deploy stack.
- **Policy tailwind.** 2026-2030 AI Action Plan: "GPU for Everyone" (2M GPU-hours/yr, 40% reserved for startups), 1,000 SME AI vouchers in year one, sovereign sector models, sandboxes. Application details not yet published.

## 2. Technical landscape (what is already solved vs open)

- **Big MoE on small hardware is real but crowded.** llama.cpp expert offloading (`--n-cpu-moe`), KTransformers (SOSP'25: 1.25-4.9x decode, up to 19.7x prefill vs llama.cpp, tested on dual-Xeon + A100/4080 with 1 TB RAM, batch size 1). Gains were on server-class CPUs with AMX, not laptops.
- **Apple Silicon:** MLX beats llama.cpp roughly 1.4-1.8x on decode for some MoE models; M5 neural accelerators gave ~4x faster time-to-first-token vs M4 on one test. MLX is weak on prefill in some benchmarks.
- **128 GB unified-memory boxes:** DGX Spark (~$4,000), Strix Halo (~$2-3k, ~180 GB/s practical bandwidth is the limit), M5 Max 128 GB laptop (~$5,000), RTX 6000 Pro 96 GB (~$10,000). (Blog benchmarks; treat as indicative.)
- **KV-cache compression (TurboQuant, 6x claims):** an independent test found VRAM savings only at 32K+ context, and 5-6x slower generation in a non-upstream fork. Not yet usable for interactive chat. Open area.
- **Multi-user serving is the weak spot of local stacks.** llama.cpp serves requests sequentially; on an H200 with 64 concurrent users vLLM gave ~44x throughput. Department-sized serving on non-CUDA or unified-memory boxes has no great answer.
- **Turkish tokenization research:** 32k-52k vocab with a 20-80 GB corpus is a sweet spot (fertility ~1.3-1.7 vs ~6 at 2k); vocabulary adaptation of existing models (done for Italian) is a measurable, publishable lever.

## 3. Shortlist of project ideas

| # | Idea | Why it's R&D | Competition | Risk |
|---|------|-------------|-------------|------|
| A | **Turkish-first private LLM runtime**: quantized open model + Turkish vocabulary adaptation + multi-user serving + KVKK audit/log layer, shipped as a deployable box/stack | Measurable targets (tokens/word, latency, quality, users per box) | Turkish on-prem vendors (thin), Ollama/vLLM (generic) | Medium |
| B | **Hardware-aware deployment planner**: profiles a machine (gaming laptop, Mac, 128 GB box) and auto-selects model, quant, offload and KV settings, with measured quality regression | Novel integration, benchmark dataset | llama.cpp flags, LM Studio, Ollama (manual) | Medium |
| C | **Turkish tokenizer / vocabulary adaptation kit** for open models, cutting token cost and latency | Clear paper-grade metric | Academic work, no productised kit found | Low-Med |
| D | **Department-scale serving on unified-memory/consumer hardware** (continuous batching, prefix cache, scheduling for Mac/Strix/Spark) | Genuine engine-level gap | vLLM (CUDA-first), llama.cpp (sequential) | High |
| E | **Large-MoE-on-laptop** research (offload + KV compression + speculative decoding) | Strong novelty | KTransformers, llama.cpp, MLX | High, crowded |
| F | **Turkish enterprise LLM evaluation suite** (legal, finance, HR, KVKK QA, quantization regression) | Fills data-scarcity gap | Few | Low |

**Suggested direction:** combine A + B + C + F into one story: "a Turkish-first, hardware-aware private LLM stack that non-expert Turkish companies can run on one box". It answers both of your ideas (local model for real companies; bigger models on gaming laptops/Macs) and addresses the 72% skills barrier. D and E become stretch work packages.

## 4. Funding and equipment

**Grants (current calls):**
- TÜBİTAK 1501 (industrial R&D): 2026/2 pre-registration 22 Oct, closes 26 Oct. 75% for a company's first five projects, 60% after; TÜBİTAK share capped at 20M TL; 24 months.
- TÜBİTAK 1507 (SME R&D start): pre-registration 9 Nov, closes 11 Nov. 75% grant, 18 months. **Budget cap is reported inconsistently (2.4M, 3.0M, 3.5M TL): check the official call text.**
- 2026-2028 priority themes ("Digital Leadership", "Technological Leap") add +5 bonus points; AI and data science are listed.
- Both only accept SME-qualified Turkish capital companies.
- TÜBİTAK 1711 AI Ecosystem 2026: applications closed 2 Oct (needs company + university + tech provider consortium). Watch for the 2027 call.
- KOSGEB R&D/Ür-Ge/Innovation: machinery/equipment/software ceilings are small (200-300k TL at 75%, +15% for domestic goods).

**Equipment as project cost:**
- 1507/1501 explicitly cover "equipment, software and publication purchases" for R&D (not production infrastructure).
- Teknopark (Law 4691) R&D firms can buy **new machinery/equipment used exclusively for R&D** with VAT exemption (legal basis Law 7103/7104, since May 2018). Conditions: new, exclusive R&D use, used within three years, exemption certificate and equipment list registered; otherwise tax, penalty and interest are claimed back.
- Teknopark gives corporate/income tax exemption on R&D/software earnings (reported through 31 Dec 2028), income-tax withholding exemption for R&D staff, 50% employer SGK support.
- Same project cannot take both 4691 and 5746 (Ar-Ge indirimi) benefits.

**Practical consequences:** buy dedicated lab devices listed in the project budget (e.g. one CUDA box, one Apple unified-memory machine, one AMD unified-memory machine, a test laptop). A personal gaming laptop with mixed use is a weak fit for the "exclusive R&D use" and audit rules. Because three archetypes are exactly what idea B needs to benchmark, the equipment list is easy to justify.

## 5. Open questions / to verify
1. What are "the forms" in your note (Teknopark application forms, company intake forms, a survey)? We should mine them for the real problems.
2. Do you already have an SME-qualified capital company located in a Teknopark? 1507 is possible by 11 Nov only if so.
3. Team skills (inference engineering, NLP, backend, hardware)?
4. Have an accountant confirm the VAT-exemption and Ar-Ge indirimi interaction, and the exact 1507 budget cap.
5. Most claims about hardware speeds and KV-cache compression come from blogs, not peer review; validate in a pilot.

## Sources
- TÜBİTAK 1501/1507 2026/2: https://prozon.net/sirkuler/tubitak-1501-1507-2026-2-cagrilari-destek-oranlari/ ; https://www.apsisdanismanlik.com/blog/tubitak-1501-ve-1507-ar-ge-programlari-2026-yili-2-cagrilari-yayinlandi/ ; https://tubitak.gov.tr/en/funds/industrial/national-support-programs/1507-tubitak-sme-rd-start-support-program
- TÜBİTAK 1711: https://tubitak.gov.tr/tr/destekler/destek/sanayi/ulusal-destek-programlari/cagri-1711-yapay-zeka-ekosistem-2026-yili-cagrisi-acildi
- KOSGEB: https://www.kosgeb.gov.tr/site/tr/genel/destekdetay/7664/arge-urge-ve-inovasyon-destek-programi
- Teknopark incentives: https://musavirlerkulubu.com.tr/makale/teknopark-tesvikleri-2026-guncel-vergi-avantajlari-ve-uygulamalari ; https://www.muhasebetr.com/yazarlarimiz/mahmutertuzun/001/ ; https://www.muhasebenews.com/teknoparklarda-ar-ge-faaliyetleri-icin-alinan-yeni-makine-ve-techizat-teslimlerinde-kdv-istisnasi/
- TÜİK AI usage: https://shiftdelete.net/turkiyede-yapay-zeka-kullanimi-iki-katina-cikti
- Banks/sovereignty: https://www.cbot.ai/tr/model-degil-egemenlik-bankacilikta-yapay-zekanin-yeni-ayrim-cizgisi/
- Turkish LLMs: https://www.yapayzeka.ai/yerli-yapay-zeka/ ; https://sukruyusufkaya.com/blog/turkce-llm-turkce-nlp ; https://turkai.com/turkiyede-guvenli-ve-ozellestirilmis-on-prem-llm-buyuk-dil-modeli-cozumleri/
- Turkish tokenization: https://arxiv.org/html/2602.06942
- KTransformers (SOSP'25): https://madsys.cs.tsinghua.edu.cn/publication/ktransformers-unleashing-the-full-potential-of-cpu/gpu-hybrid-inference-for-moe-models/SOSP25-chen.pdf
- Hardware: https://codersera.com/blog/local-llm-hardware-showdown-june-2026/ ; https://yage.ai/share/mlx-apple-silicon-en-20260331.html
- TurboQuant test: https://dev.to/defilan/i-tested-turboquant-kv-cache-compression-on-consumer-gpus-heres-what-actually-happened-beg
- llama.cpp vs vLLM: https://developers.redhat.com/articles/2026/06/15/llamacpp-vs-vllm-choosing-right-local-llm-inference-engine
- AI Action Plan: https://webrazzi.com/2026/08/18/turkiye-nin-2026-2030-yapay-zek-eylem-plani-yururluge-girdi/ ; https://trendekonomi.com/2026/08/31/yapay-zekanin-islem-gucu-kobi-ve-girisimlere-herkes-icin-gpu-ile-acilacak/
