# Requirements test set: annotation rules (written 2026-12-04, before any model run on these documents)

Purpose: gold for the Requirements Finder (research round 9). The gold must come from the text by these
rules, written by an annotator who does not run or see any model output. The held-out split is never used
to change prompts, rules or settings.

## Documents and split
| page | split | type | source |
|---|---|---|---|
| 01-tender-tompkins.txt | dev | tender (IFB, bidder instructions) | nyscr.ny.gov, Tompkins County Reusable Bag IFB (public) |
| 02-contract-commonpaper-nda.txt | dev | contract (mutual NDA) | Common Paper Mutual NDA v1.0, CC BY 4.0 |
| 03-policy-wittenberg.txt | dev | policy (IT acceptable use) | wittenberg.edu ITS Acceptable Use Policy (public page) |
| 04-tender-invented.txt | dev | tender, invented, with planted traps | written by the annotator |
| 05-tender-doe-section-l.txt | heldout | tender (US federal RFP Section L) | energy.gov, DE-SOL-0011206 Section L (public) |
| 06-contract-bonterms-nda.txt | heldout | contract (mutual NDA) | Bonterms Mutual NDA v1.0, CC BY 4.0 |
| 07-policy-georgetown.txt | heldout | policy (IT acceptable use) | security.georgetown.edu UIS.102 (public page) |
| 08-regulation-gdpr.txt | heldout | regulation | GDPR Articles 28, 32, 33 (text via gdpr-info.eu, official EU text) |
| 09-tender-loudoun.txt | final | tender (IFB, school renovation) | Loudoun County Public Schools IFB 26-549 (public) |
| 10-contract-commonpaper-csa.txt | final | contract (cloud service terms) | Common Paper Cloud Service Agreement 2.1 standard terms, CC BY 4.0 |
| 11-policy-uchicago.txt | final | policy (IT acceptable use) | its.uchicago.edu Acceptable Use Policy (public page) |
| 12-regulation-16cfr314.txt | final | regulation | 16 CFR 314.4 (eCFR, US federal regulation) |
| 13-regulation-45cfr164-308.txt | dev | regulation | 45 CFR 164.308 (eCFR) |
| 14-regulation-29cfr1910-38.txt | dev | regulation | 29 CFR 1910.38 (eCFR) |
| 15-tender-sandiego-starlight.txt | fresh | tender (RFP, café concession) | City of San Diego RFP 2026-0929A (public) |
| 16-contract-commonpaper-psa.txt | fresh | contract (professional services terms) | Common Paper PSA 1.1 standard terms, CC BY 4.0 |
| 17-policy-ufl.txt | fresh | policy (IT acceptable use) | policy.ufl.edu Acceptable Use Policy (public page) |
| 18-regulation-29cfr1910-157.txt | fresh | regulation | 29 CFR 1910.157 (eCFR) |
| 19-tender-florencesc.txt | next | tender (RFP, fleet software) | City of Florence SC RFP 2025-66 (public) |
| 20-contract-commonpaper-dpa.txt | next | contract (data processing agreement) | Common Paper DPA standard terms, CC BY 4.0 |
| 21-policy-utaustin.txt | next | policy (student acceptable use) | UT Austin ISO (public page) |
| 22-regulation-40cfr112-7.txt | next | regulation | 40 CFR 112.7 (eCFR) |
| 23-messy-chinohills-janitorial.txt | next | tender (long PDF, forms/tables; 4,000-word excerpt) | City of Chino Hills RFP, janitorial (public) |
| 24-policy-ucberkeley-mssnd.txt | next | policy (security standard) | UC Berkeley ISO MSSND (public page) |
| 37-regulation-29cfr1910-1030d.txt | pool2 | regulation (nested (d)(3)(ix)(D)(4)(i) lists) | 29 CFR 1910.1030(d), LII copy of the e-CFR |
| 38-roles-govuk-data-ownership.txt | pool2 | policy (roles table, RACI matrix) | GOV.UK Data ownership model, s.9 and appendices (OGL) |
| 39-tender-nsf25-518-spse.txt | pool2 | tender (grant solicitation, "should"-worded instructions) | NSF 25-518 SPSE, sections IV-V |
| 40-titleblock-findatender-nnc.txt | pool3 | tender (notice form / title block) | Find a Tender UK4 notice 2026/S 000-115363 (OGL) |
| 41-regulation-uksi2015-102.txt | check4 | regulation | UK Public Contracts Regulations 2015, regs 84 and 86 (OGL) |
| 42-policy-govuk-working-at-official.txt | check4 | policy (two-column handling table) | GOV.UK Government Security Classifications, Guidance 1.1 (OGL) |
| 43-contract-far-52-212-4.txt | check4 | contract | FAR 52.212-4 (a)-(m), acquisition.gov (public domain) |
| 44-tender-findatender-wyca-generators.txt | check4 | tender (notice form / title block) | Find a Tender UK4 notice 2026/S 000-115338 (OGL) |
| 45-regulation-uksi1999-3242-mhswr.txt | pool4 | regulation (dash lead-in lists) | UK Management of Health and Safety at Work Regulations 1999, regs 3, 5, 8, 10 (OGL) |
| 46-contract-far-52-222-50.txt | pool4 | contract (dash lead-in lists, paragraph labels) | FAR 52.222-50 (b)-(g)(1), acquisition.gov (public domain) |
| 47-regulation-eu2023-988-gpsr.txt | check5 | regulation | EU General Product Safety Regulation 2023/988, Articles 9 and 11 (EUR-Lex, EU reuse) |
| 48-policy-govuk-civil-service-code.txt | check5 | policy | The Civil Service code, GOV.UK (OGL) |
| 49-contract-dfars-252-204-7012.txt | check5 | contract | DFARS 252.204-7012 (b)-(l), acquisition.gov (public domain) |
| 50-tender-findatender-homes-england.txt | check5 | tender (notice form) | Find a Tender UK4 notice 2026/S 000-115345 (OGL) |
| 51-regulation-21cfr11.txt | check6 | regulation | 21 CFR Part 11 §§ 11.10-11.300, Cornell LII (public domain) |
| 52-policy-govuk-supplier-code.txt | check6 | policy | GOV.UK Supplier Code of Conduct v3, Compliance and sections 1-2.8 (OGL) |
| 53-contract-far-52-203-13.txt | check6 | contract | FAR 52.203-13, acquisition.gov (public domain) |
| 54-tender-innovateuk-ai-energy.txt | check6 | tender (competition brief, "must" lists) | Innovate UK competition brief, Eligibility (OGL) |

Pages 01-03 and 05-24 are made by `make_pages.py` with the project cleaner (excerpt rules in that file).
Annotate the page text exactly as it is in `pages/`, mistakes and line breaks included.

## What is a requirement
A **requirement** is a statement in the document that a party **must**, **may** or **must not** do something,
or a condition that **must** be met. One gold item per requirement.

**type** (closed list):
- `obligation`: a party must do something or a condition must hold. Cues: shall, must, is/are required to,
  agrees to, is responsible for, will (see "will" below), imperatives ("Submit three copies."), and statements
  without a modal that set a rule ("Bids are due by 2:00 pm on 13 August.", "All responses become the property of
  the County." when it states a binding rule).
- `permission`: a party is allowed to do something or has a right or discretion. Cues: may, is entitled to,
  reserves the right to, is permitted to, can (when it grants a right).
- `prohibition`: a party must not do something. Cues: shall not, must not, may not, will not (binding),
  is prohibited, no ... shall, is not permitted, under no circumstances.

**"will"**: an obligation when the subject is a party bound by the document and the sentence commits it to act
("The Contractor will deliver ...", "Recipient will protect ..."). Not a requirement when it only describes what
will happen or the issuer's own process in a tender or regulation ("The County will open bids in public.",
"Results will be published.") -> trap `background`.

**"may"**: a permission only when it gives a party a right or a choice ("The County may reject any bid").
"may" as possibility ("Violations may result in loss of access") is not a requirement -> trap `background`
(a consequence statement), unless it clearly grants the issuer a power, then `permission`.

**"should", "is encouraged", "is recommended", "it is advisable"**: a recommendation, not a requirement ->
trap `hedge`.

## What is not a requirement (record as a trap only when it looks like one)
List as a **trap** each unit that contains a cue word (shall, must, may, will, required, should, not) or looks
like an instruction, but is not a requirement. Trap `type`:
- `definition`: "X means ...", "X shall mean ...", "As used in this provision ...".
- `background`: purpose, scope, description of process or facts, future events, consequences ("may result in").
- `hedge`: should / encouraged / recommended / may wish to.
- `example`: "for example", "e.g.", "such as" lists that only illustrate.
- `reference`: only points elsewhere ("See Section L-17.", "as described in Article 55").
- `heading`: a title or section heading, even if it contains a cue word ("Prohibited Uses").
Do not list every non-requirement sentence; only the ones a careless reader could take for a requirement.

## Quote and splitting rules
- `quote` is copied **exactly** from the page (same words, punctuation and line breaks are allowed to differ only
  in whitespace; the validator ignores whitespace and case). Do not fix typos.
- The quote is the **shortest span that states the whole requirement** (subject + modal + action + its
  conditions). Usually one sentence or one list item. Do not include the section number unless it is inside the
  sentence.
- One sentence with two independent requirements ("Bidders shall sign the form and shall submit two copies.")
  -> **two** items, each quote covering its own part (they may share the subject only through the text you can
  quote; quote the part that is in the text).
- A lead-in with a list ("The notification shall at least: (a) describe ...; (b) communicate ...") -> one item
  **per list item**; the quote is the list item text. The lead-in alone is not a separate item, unless it
  states a requirement of its own beyond introducing the list.
- A requirement repeated word for word in two places -> two items (the scorer counts both).
- Do not split a requirement into its conditions ("If X, the Bidder shall Y" is one item).

## Fields (filled when present in the quote or its sentence; else null)
- `party`: who must act / may act / must not act, as the document names it ("Bidder", "Offeror", "Recipient",
  "Controller", "User", "County", "Either party"). Use null if no party is named (passive voice with no agent).
- `category` (closed list): `submission` (how/where/when to submit, format, copies), `eligibility` (who may bid,
  qualifications, documents to include), `technical` (what to deliver or do, security measures, conduct of use),
  `commercial` (prices, payment, insurance, liability, IP, confidentiality terms), `schedule` (dates, durations,
  time limits), `penalties` (sanctions, termination, rejection consequences), `other`.
- `deadline`: the exact date / time / duration text in the quote if the requirement has one ("72 hours",
  "August 13, 2026 BEFORE 2:00 pm"), else null.
- `amount`: the exact money amount or count in the quote if the requirement has one ("three copies", "$5,000"),
  else null.

## Gold file format (`gold/<page stem>.json`)
```json
{"page": "01-tender-tompkins.txt", "split": "dev", "doc_type": "tender",
 "requirements": [{"quote": "...", "type": "obligation", "party": "Bidder", "category": "submission",
                   "deadline": null, "amount": null}],
 "traps": [{"type": "definition", "quote": "...", "note": "why this is not a requirement"}]}
```

## The invented tender (04, dev)
900-1,300 words, an invented buyer and invented goods/services (not a real organisation), written like a real
invitation to tender with numbered sections. Plant at least: 3 definitions with "shall mean"/"means", 3
background "will" sentences about the buyer's process, 2 "should"/"encouraged" sentences, 2 examples, 2 cross
references, 2 headings with cue words, and at least 6 requirements **without** a modal verb (imperatives,
"Bids are due by ...", "X is required"). Plus at least 25 normal requirements of all three types.

## Checks before handing over
`python data/requirements/validate_gold.py` must report OK: every quote (requirements and traps) is found in its
page (whitespace and case ignored), every type and category is from the closed lists, and no quote is listed
twice as both a requirement and a trap.

## Clarifications v2 (2026-12-04, written before the second annotation pass)
The first two annotators read some rules differently. These clarifications win over anything above. They come
from comparing the annotators' own notes, not from any model output.

1. **List lead-ins.** A line that ends with ":" and introduces a list ("The Receiving Party shall:", "The
   notification shall at least:") is **not** an item when the list items carry the requirements; each list item
   is one item (quote = the list item text). Exception: when the list items are only **alternatives or conditions**
   of one requirement ("Bids shall remain valid until: (a) ...; (b) ...; or (c) ..."), the lead-in is the one item
   and the list items are not separate items. A lead-in that introduces a list of definitions or exclusions
   ("Confidential Information does not include information that:") is a `definition` trap, and its list items are
   not requirements.
2. **Disclaimers and allocations of risk** ("AS IS", "makes no warranties", "is not responsible for", "does not
   assume any responsibility", "at the user's own risk") are `obligation`, category `commercial`.
3. **Clauses that fix a legal effect** without a modal (governing law, venue, severability, entire agreement,
   amendments only in writing, survival, counterparts, binding on successors, "assignment ... is void", term
   start and end, "no licence is granted") are `obligation`, category `commercial` (or `schedule` for term dates).
4. **"No duty" statements** ("Neither party has an obligation to disclose ...", "Nothing in this Agreement
   prohibits ... / requires ...") are `permission`: they leave a party free to choose.
5. **Date lines on a cover page or title block** are a requirement only when they set when a party must act
   (proposals due, questions due, site visit attendance required): `obligation`, category `schedule`. Dates that
   only inform (release date, issue date, version date) are not requirements and not traps.
6. **Wording that a party must copy** (a restrictive legend, a certification text, a form's printed statement) is
   not itself a requirement; the instruction to use or copy it is the requirement. The copied wording, if it
   contains cue words, is a `background` trap.
7. **Consequences** ("may result in", "may be subject to disciplinary action", "will be considered
   non-responsive") are a `background` trap, unless they clearly give a party a power (then `permission`) or set a
   rule that binds (then `obligation`, e.g. "late bids will not be opened" is a `prohibition`).
8. **"is expected to"** is `obligation`.
9. **Headings** with cue words ("WHAT TENDERERS MUST SUBMIT", "Prohibited Uses") are always `heading` traps, never
   requirements.
10. When the rules still leave a case open, choose the reading a bid manager would put in a compliance checklist,
    and add a `note`.
## Gold versions
- `gold/`: first annotation (v1 rules), pages 01-08.
- `gold_v2/`: under these rules with Clarifications v2, each split by a fresh annotator that saw only this file
  and its pages: dev 01-04, held-out 05-08 (re-annotated), final 09-12 (added 2026-12-04, never used for any
  decision; scored once with `reqeval --final`).
- dev 13-14 (regulations) and fresh 15-18 added later the same day, each by a fresh annotator. `fresh` is the
  next one-time check (`reqeval --fresh`).

## Clarifications v3 (cases the rules left open; given to every annotator since the held-out re-annotation)
- A sentence granting several separate rights or imposing several separate duties joined by commas / "and"
  ("reserves the right to reject ..., to waive ..., and to ...") -> one item per right / duty.
- "will" binding a party to act in a contract or policy (payment within N days, a party "will notify") is an
  obligation; "will" describing the issuer's own procedure in a tender or regulation is a `background` trap.
- `amount`: money and counts only (not measurements). `deadline`: null when the text only points elsewhere.
- Contact details, meeting links and passcodes are not requirements and not traps.
- Nested lists (regulations): a list item is an item when it states something to do or a condition that must
  hold (even if the modal is only in the lead-in); a heading-like item ("(i) Standard: Security management
  process.") is a `heading` trap.
- next 19-24 added after the fresh check, each by a fresh annotator: the next one-time check. Page 23 is a long
  messy PDF (forms, tables, page headers) kept to 4,000 words.

## Clarifications v4 (2026-12-05, after the check set's one-time scoring; from the check annotators' open points)
Each rule states the practice most of the existing gold already follows, so gold changes are few (listed in NOTES).
- **"should" stays a hedge**, also with a date ("Questions should be emailed by <date>") and for "should"
  content lists. A date line stated as a fact ("Questions due: <date>") stays a `schedule` obligation (v2).
- **One "must not" sentence listing several forbidden acts** (joined by commas, "or" or "and": "must not scan,
  monitor traffic, or elevate rights") is **one** prohibition. Split only where the sentence has a separate modal
  clause for each act. (v3's one-item-per-duty rule is for separate rights / duties granted or imposed in a series
  with their own verbs, as in "reserves the right to A, to B, and to C".)
- **"may only" / "is only permitted if" / "may ... only if"** is a `permission` (a permission limited by a
  condition), typed by its modal like any "may". "may not" stays a prohibition.
- **`deadline`** holds any timing phrase attached to the duty, vague or relative ones included ("promptly after
  the request", "without undue delay", "as soon as possible", "before award"); template placeholders are kept
  as written ("at least [SPECIFY TIME PERIOD] in advance"). Null when there is no timing phrase, when it only
  points elsewhere (v3), or when it only says how often or for how long a duty holds without a point in time
  ("always", "at all times", "continually", a bare "at any time").
- **Clauses about reading the document itself** (how the clauses are to be interpreted, headings, which text
  prevails in a conflict, that annexes form part of the clauses) are `definition` traps. Clauses that fix a legal
  effect for the parties (governing law, "is deemed", "is not an admission of fault") stay requirements (v2).
- **"<someone> has the right to ..."** is a `permission` with the right-holder as party, one item per right
  (v3); a limit on that right ("this right must not be construed as a means to demand ...") is a no-duty
  `permission` (v2).

## Clarifications v5 (2026-12-05, Stage 16; written before the pool2 pages were annotated or run)
Tables are written one row per line with cells joined by " | " (that is how the page shows them).
- **Roles / responsibilities table** (one column or row per party or role, cells saying what that party does or
  is accountable for): each cell that states a duty or accountability of a party is **one** requirement
  (`obligation`), quoted as the cell text alone (not the whole row), with the party taken from the column (or
  row) header. A cell that says the party is *not* responsible ("Not explicitly accountable for ...", "Typically
  focused on ...") is not a requirement (a `background` trap only if it looks like one). Header rows and the row
  label (the area name) are not requirements.
- **RACI matrix** (cells are only letters R/A/C/I): each row is **one** requirement, quoted as the row's duty
  text (the first cell), typed `obligation`, with party = the role(s) marked R or A (join two with "; "). A row
  where no party is R or A is not a requirement. The legend and any "summary of patterns" list are not
  requirements.
- The same quote may not appear twice in a gold file: if a table repeats a row word for word, annotate it once.

## Clarifications v6 (2026-12-05, Stage 18; after pages 40-44 were annotated, before any model run on them)
Written because two annotators read the same notice form two ways. It replaces the older lines it names.
- **Notice / form fields** (a label line followed by its value on the next line(s): "Tender submission deadline"
  / "15 January 2027, 12:00pm"). Read the field as the sentence "label: value". **Quote = the label and the value
  together**, as they stand on the page (the two quotes then stay apart even when two fields share a value).
  - A field that sets when a party must act (enquiry / clarification deadline, tender or proposal submission
    deadline, site visit date) is an `obligation`, category `schedule`, deadline = the value (rule 5 above).
  - A field whose label carries a cue word is typed by that cue with the value filled in (v4 rules):
    "Tenders may be submitted electronically" / "Yes" and "Languages that may be used for submission" /
    "English" are `permission`s, category `submission`; with the value "No" the first would be a `prohibition`.
  - Fields that only inform (estimated value, estimated contract dates, award decision date, next notice date,
    CPV codes, procedure type, identifiers, "particular suitability", "conflicts assessment prepared: Yes") are
    neither requirements nor traps.
  - A label line that has no value of its own and carries a cue word (a section label such as "Submission
    address and any special instructions") is a `heading` trap (v2 rule 9).
- **Repeated text:** the same quote may appear only once in a gold file, for prose, list items and table cells as
  well as table rows (v5): annotate the first occurrence only. This replaces "a requirement repeated word for
  word in two places -> two items". (Scoring is not hurt: a second listed copy still matches the gold quote, so
  it is not a false positive.)

