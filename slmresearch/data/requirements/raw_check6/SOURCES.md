# Sources (raw_check6) - collected 2026-12-05 (Stage 20), after the Stage 20 cleaner change and consolidation

Unseen one-time check set. Text read in the built-in browser from public HTML pages and saved as plain text (no file
downloaded, no Firecrawl). **New in Stage 20:** each HTML list item was saved with a "- " marker (nested items
indented), so list structure survives the copy (page 48 of check5 lost it). Gold by fresh annotators who read only
GUIDELINES.md and these pages; frozen before scoring; never used to tune anything.

| file | type | publisher | title | URL | licence / public status | size |
|---|---|---|---|---|---|---|
| regulation-21cfr11-electronic-records.txt | regulation | US FDA (Cornell LII e-CFR) | 21 CFR Part 11, §§ 11.10, 11.30, 11.50, 11.100, 11.200, 11.300 | https://www.law.cornell.edu/cfr/text/21/11.10 (and /11.30, /11.50, /11.100, /11.200, /11.300) | US government work, public domain | ~1.1k words; amendment citation line dropped |
| policy-govuk-supplier-code-of-conduct.txt | policy | Cabinet Office (GOV.UK) | Supplier Code of Conduct v3: Compliance and sections 1-2.8 | https://www.gov.uk/government/publications/supplier-code-of-conduct/supplier-code-of-conduct-html | Crown copyright, Open Government Licence v3.0 | ~1.6k words; foreword, introduction and the contact paragraph (with an e-mail) left out; "(pdf, 832 kb)" link note removed |
| contract-far-52-203-13-ethics.txt | contract | US GSA/DoD/NASA (acquisition.gov) | FAR 52.203-13 Contractor Code of Business Ethics and Conduct (Nov 2021), whole clause | https://www.acquisition.gov/far/52.203-13 | US government work, public domain | ~1.4k words |
| tender-innovateuk-ai-energy-efficiency-strand2.txt | tender | Innovate UK (Innovation Funding Service) | Competition brief "Increasing Energy Efficiency of AI Systems Strand 2", Eligibility tab | https://apply-for-innovation-funding.service.gov.uk/competition/2624/overview/0d597772-a841-4b82-ab80-51c09cda2206 | Crown copyright, Open Government Licence v3.0 (site footer) | ~1.5k words; subsidy-database line, "Further Information" heading, research-participation tail and link-only lines left out |

Notes: the contract is the fourth acquisition.gov page in the project (pool 46, check4 43, check5 49). The NSF funding
search showed a bot check and was not used; twelve recent Find a Tender notices had 0-1 must/shall each, so the tender
is a grant competition brief (as NSF 25-518 in the pool) rather than a notice form. The policy is prose ("we expect
suppliers to ...") with no lists, the tender is mostly "must" lists.

Gold: two fresh annotators (51-52, 53-54), 190 requirements and 44 traps; validator OK; frozen (sha256) before the one
scoring run `runs/2026-12-05T18-32-25` (B0 0.55, P20 0.76 F1). Not to be re-scored or tuned on.
