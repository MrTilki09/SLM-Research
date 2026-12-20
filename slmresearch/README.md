# slmresearch: Requirements Finder

The Requirements Finder reads tenders, contracts, policies and regulations and lists every requirement in
them: each **must**, **may** and **must not**. Each requirement is an **exact quote** from the document,
with:

| Column | Meaning |
|---|---|
| Type | `obligation` (must / shall / required), `permission` (may / is entitled to), `prohibition` (must not / shall not) |
| Section | the heading or numbered section the quote sits under |
| Party | who must act (bidder, supplier, user, council, ...), picked from the parties named in that document |
| Category | submission, eligibility, technical, commercial, legal, penalties, ... |
| Deadline | a date or time limit found in the quote (code rule) |
| Amount | a sum, count or quantity found in the quote (code rule) |

Everything runs on your own machine. A small local model (Qwen2.5-3B-Instruct in LM Studio) makes narrow
closed choices ("requirement or not?", "which party?", "which category?"), and plain code does the rest:
splitting sentences, the type rules, the trap rules, deadlines and amounts. A small trained classifier (on
embeddings from LM Studio's nomic embedding model) adds sentences it is sure are requirements and the model
missed. No text leaves the computer.

## Where it stands (2026-12-05, after Stage 21)

- **What it does:** lists every must / may / must-not in a tender, contract, policy or regulation as an exact
  quote with type, section, party, category, deadline and amount, plus a short "please check" list of sentences
  it was unsure about. Local only: Qwen2.5-3B in LM Studio, nomic embeddings, plain code.
- **How good, on documents it has never seen:** six unseen sets of 4 documents, each scored once with the product
  of its day: **F1 0.73-0.80** (latest 0.76). Plain regex on the same sets: 0.55-0.67. It finds two to three in
  four requirements; one listed row in five to eight is not a requirement. Reading the "please check" list
  (about one sentence in ten) brings recall to **0.76-0.91**. Type is right about 90% of the time, category
  about two times in three, party about two times in three (50-76% on the unseen sets).
- **Practice-set estimate:** F1 0.83 ± 0.03 under 5-fold CV on all 50 answered documents. This is about 0.05-0.10
  above the unseen sets, because every rule was chosen on these documents.
- **Speed:** about 40 s per 10 dense pages with 8 parallel requests (a 30-page tender in about 2 minutes).
- **Weakest documents:** policies that state duties as expectations ("we expect suppliers to ...") without
  must/shall, lists whose structure the text lost, and contract carve-out lists ("It does not require-").
- **Tried and did not help any more:** further hand rules (each rests on 1-3 documents; six unseen checks stay in
  the same range, see "Rule budget"), more labelled documents for the classifier (+0.002 F1 per 10 documents,
  flattening), giving the classifier context or simple features, trained type / category classifiers, a newer
  2B model, splitting sentences into clauses.
- **Levers left:** a stronger base model for the "requirement or not?" step (a 7-8B instruct model in 4-bit fits
  this machine's 12 GB; not downloaded yet, plan in NOTES Stage 22), and clearer annotation rules for list items,
  party and policy "expect" prose.

## What you need

- Windows with Python 3.13. The project's own environment is in `.venv/`.
- [LM Studio](https://lmstudio.ai) with `qwen2.5-3b-instruct` loaded and its local server on port 1234.
  For the speeds below, load it with 8 parallel requests:

  ```powershell
  & "$env:USERPROFILE\.lmstudio\bin\lms.exe" load qwen2.5-3b-instruct --parallel 8 -c 16384 -y --identifier qwen2.5-3b-instruct
  ```

  With 4 parallel requests (the LM Studio default) everything still works, only more slowly.
- The embedding model `text-embedding-nomic-embed-text-v1.5` in LM Studio (84 MB; LM Studio loads it on first use).
  Without it the run still works, without the classifier step.

## Use the page

From the `slmresearch` folder:

```powershell
.venv\Scripts\python.exe -m slmresearch serve --port 8766
```

A worked example with real output is in [`DEMO.md`](DEMO.md).

Open <http://localhost:8766/requirements>, pick files (.txt .md .html .pdf), or type web links, file paths or
folder paths into the box (one per line, mixed), and press **Find requirements**. When the run finishes you get:

- **Inputs:** one row per file or link: "fetched ok" / "read ok" with the number of words read, or "failed" with
  the reason (see "Web links" below).

- **The matrix:** one row per requirement. Filter by type, party, category, or "has a deadline / amount",
  search the quotes, and export the filtered rows as CSV or Markdown.
- **The "please check" list:** sentences that were *not* kept but carry a sign of a requirement. That means
  a modal verb, a legal effect ("is deemed", "waives"), a deadline, a command ("Submit ...", "Notify ..."),
  or a list item under a "shall:" lead-in. The finder misses some requirements, and most of the misses it
  can see are in this list. Reading it takes a few minutes and is the cheapest way to raise recall (see
  the numbers below). A line that comes out of the PDF as unreadable characters goes here too, marked
  **"check the PDF"**, instead of into the matrix.
- **Key dates** (above the matrix, found by code): closing date and time, questions deadline, site visit, award
  and contract start, from title blocks, schedules and tables, including date ranges ("November 6-12") and dates
  without a year. Check them against the document.
- **Recommendations:** "should" sentences (advice to the bidder). They are not counted as requirements, but you
  still see them.

### Web links

A line that starts with `http://` or `https://` is fetched once, saved, and read like a file:

- A web page goes through the same reader as a saved `.html` file (main text, menus and footers removed, list
  items kept). A link that returns a PDF (by content type or by its first bytes) goes through the PDF reader.
- Each fetch is saved under `data/fetched/<date>/` (`<time>-<site-path>.html` or `.pdf`) with a `.json` beside it
  that holds the URL, the final URL after redirects, the fetch time, the HTTP status and the content type. The
  matrix, the CSV files and the report carry the link in a `source_url` column, so a run can be checked or
  repeated from the saved copy.
- Only the links you type are fetched; links inside a page are not followed. Only http and https are fetched, and
  links to this computer or the local network (localhost, 10.x, 192.168.x, ...) are refused, also after a
  redirect. Limits: 30 s per link, 20 MB.
- A link that cannot be used is listed with the reason, and the other inputs still run:
  - **download failed**: HTTP error (404, 500, ...), host not found, or no answer within 30 s;
  - **blocked by a bot check**: the site showed a "confirm you are human" page (eCFR does this). Open the page
    in your browser, save it (or print it to PDF) and give the file instead;
  - **almost no text**: fewer than 40 words after cleaning, usually a page that builds its text with JavaScript;
  - **wrong content type**: an image, a Word file, a zip, ...

Tested on 2026-12-07:

| Link | Result |
|---|---|
| legislation.gov.uk | fetched; the latest version of a revoked regulation has no text, so use its `/made` link |
| GOV.UK | fetched |
| law.cornell.edu (CFR) | fetched |
| UC policy | redirects to a PDF; fetched and read as a PDF (11,436 words, about 3 minutes) |
| a city tender PDF | fetched |
| ecfr.gov | refused: bot check |
| localhost | refused |

## Use the command line

```powershell
.venv\Scripts\python.exe -m slmresearch run "D:\tenders\2027" --method requirements
```

Links work the same way: `.venv\Scripts\python.exe -m slmresearch run https://www.law.cornell.edu/cfr/text/21/11.10 --method requirements`
(several links and files can be mixed in one run). Folders are searched recursively. Each run writes a folder
`runs/<time>/` with:

- `requirements.csv`: the matrix (opens directly in Excel)
- `requirements-review.csv`: the "please check" list
- `requirements-recommendations.csv`: "should" advice, not counted as requirements
- `run-report.md`: also lists the key dates
- `run-report.md`: per-document counts and any errors (one bad file does not stop the folder)

Useful options: `--workers N` (model calls at once, default 8; match LM Studio's parallel setting) and `--vault <folder>`
(where Obsidian notes go when `requirements_vault` is on). Settings live in `config.yaml`; see the table below.

## How good is it (honest numbers)

Scored against gold lists that people wrote from annotation rules
([`data/requirements/GUIDELINES.md`](data/requirements/GUIDELINES.md)). A found item counts only if it is the
same requirement, quoted closely enough. Decisions were made on the dev documents only. The other sets were
scored once and never used to tune anything.

| Documents | Recall | Precision | Type right | Traps kept | Recall after review | Review list size |
|---|---|---|---|---|---|---|
| Dev (6 documents, used for decisions) | 0.90 | 0.92 | 0.90 | 10% | 0.96 | 10% of sentences |
| Fresh (4 unseen documents, scored once in Stage 8) | 0.78 | 0.86 | - | - | 0.86 | 7% |
| Next (6 unseen documents, scored once, Stage 10 settings) | 0.73 | 0.85 | 0.92 | 27% | 0.81 | 10.5% |
| Regex baseline on the same Next set (no model) | 0.54 | 0.86 | 0.86 | 36% | - | - |
| All 24 documents, 4-fold cross-validation by document, without the classifier | 0.78 ± 0.06 | 0.86 ± 0.01 | 0.91 | 21% | 0.87 | 10% |
| All 24 documents, cross-validated, with the classifier (Stage 14 settings) | 0.81 ± 0.05 | 0.87 ± 0.01 | 0.91 | 22% | 0.87 | 9% |
| All 24 documents, cross-validated, with the classifier (Stage 15 settings) | 0.84 ± 0.02 | 0.86 | 0.91 | 22% | 0.89 | 8% |
| 27 documents (the 24 + 3 coverage documents), cross-validated, Stage 17 settings | 0.85 ± 0.01 | 0.87 ± 0.02 | - | 22% | 0.90 | 9% |
| 28 documents (+ a title-block notice form), cross-validated, Stage 18 settings | 0.86 ± 0.01 | 0.87 ± 0.03 | - | 23% | 0.90 | 8% |
| **30 documents (+ two dash-list pages), cross-validated, current settings (Stage 19)** | **0.86 ± 0.02** | **0.85 ± 0.03** | - | **24%** | **0.90** | **9%** |
| Check (4 unseen documents, scored once, without the classifier) | 0.73 | 0.89 | 0.94 | 15% | 0.91 | 16% |
| Check, with the classifier trained only on the other 24 documents | 0.76 | 0.89 | 0.94 | 15% | 0.91 | 15% |
| Check2 (4 more unseen documents, scored once, Stage 14), regex baseline | 0.55 | 0.86 | 0.94 | 29% | 0.79 | - |
| Check2, product as of Stage 14 (classifier, party/deadline/category fixes) | 0.73 | 0.82 | 0.94 | 17% | 0.84 | 14% |
| Check3 (4 more unseen documents, scored once, Stage 16), regex baseline | 0.54 | 0.90 | 0.90 | 29% | 0.65 | - |
| Check3, product as of Stage 15 | 0.64 | 0.86 | 0.88 | 24% | 0.84 | 13% |
| Check4 (4 more unseen documents read as web pages, scored once, Stage 18), regex baseline | 0.42 | 0.85 | 0.94 | 18% | 0.49 | - |
| Check4, product as of Stage 18 | 0.73 | 0.84 | 0.89 | 9% | 0.76 | 5% |
| Check5 (4 more unseen web-page documents, scored once, Stage 19), regex baseline | 0.53 | 0.75 | 0.96 | 48% | 0.76 | - |
| Check5, product as of Stage 19 | 0.74 | 0.88 | 0.96 | 15% | 0.78 | 15% |
| Check6 (4 more unseen web-page documents, list markers kept, scored once, Stage 20), regex baseline | 0.41 | 0.85 | 0.92 | 25% | 0.66 | - |
| **Check6, product as of Stage 20** | **0.73** | **0.80** | **0.90** | **20%** | **0.81** | 10% |

The cross-validated row pools every set (including the 6 dev documents the rules were written on, so it is a little flattering); its spread shows how much results move between groups of documents. Per document, F1 ranges from 0.55 to 0.98.

**Honest current numbers:** with the classifier, F1 is 0.86 ± 0.02 across the 30-document pool (Stage 19). On
unseen documents, each set scored once with the product of its day, F1 was 0.82 on check, 0.77 on check2, 0.73 on
check3, 0.78 on check4, 0.80 on check5 and **0.76 on the newest check6 set** (recall 0.73, precision 0.80; regex alone:
0.55). By document on check6: the FDA electronic-records regulation 0.93, the FAR ethics clause 0.77, the Innovate UK
competition brief 0.70, the GOV.UK supplier code 0.68 (policy prose: "we expect suppliers to ..." has no modal verb).
On check6, party was right 50% of the time, category 56%, deadlines 5 of 21. By document on check5: the EU product-safety regulation 0.94, the DFARS contract clause 0.87, the tender notice 0.79,
the Civil Service code 0.50. The code's misses are list items that lost their bullets (bare lines under "You must:"),
the same family as check4's two-column policy table: list structure the plain text does not mark. **The pool estimate is
optimistic by about 0.1 F1**: every rule was chosen on the pool, and each new set of real documents brings
patterns it has not seen. On check3 most misses (52 of 76) have no modal verb at all; party was right 58% of the
time, category 67%, deadlines 3 of 16. In plain terms: on new documents the finder lists **two to three in
four requirements** (73% on check6, 74% on check5, 73% on check4, 64% on check3, 73% on check2, 76% on check, 73% on Next), and about **one listed row in six
to eight is not a real requirement** (precision 0.82-0.89). Reading the "please check" list raises recall to about
**84-91%**. On check2, party was right 69% of the time, category 75%, deadlines 9 of 27. Most misses have no modal
verb at all (title-block dates, form checklists, roles tables, legal-effect clauses). [`DEMO.md`](DEMO.md) walks
through one real tender's output. The Next set has 482 requirements and 108 traps in a tender, a data
processing agreement, two university policies, a US federal regulation and a long, messy PDF tender.
Results vary a lot by document: recall was 0.90 on the messy tender and 0.84 on one policy, but only 0.40 on
the other tender.

On the Next set, party was right 78% of the time (115 of 147) and category 67% (236 of 353). Deadlines were
found for 12 of 37 requirements that have one.

**Speed:** a 30-page tender (15,600 words) takes **about 2 minutes** (126 s with the classifier, 122 s without;
about 40 s per 10 dense pages) with LM Studio at 8 parallel requests, and about 3 minutes at 4. Real tenders with
forms and short pages are faster: a 14-page tender (4,100 words) took 31 s, a 45-page RFP (8,000 words) 55 s.

**Other models:** a newer small model (qwen3.5-2b) was tried for the "requirement or not?" step on all 24
documents. It was more careful (higher precision, fewer traps) but found fewer requirements, so F1 was 2.6 points
lower with thinking off. With thinking on, F1 was 4.3 points lower and each call took about 100 times longer than with the default model. The
larger local models (GLM-4.7-flash, a 27B Qwen) need about 18 GB of memory and were not tried. Qwen2.5-3B stays
the default.

How to read this:

- **Recall** is the share of real requirements the finder lists. **Precision** is the share of listed rows
  that are real requirements.
- **Traps kept** are look-alikes the finder listed by mistake. Traps are sentences that sound binding but are
  not requirements: "the Council will evaluate ...", disclaimers, headings, conditions.
- **Recall after review** assumes a person reads the "please check" list and adds the real requirements in it.
- Dev numbers are optimistic. Expect the unseen-set numbers on new documents.

**Rule budget: do new rules still move unseen numbers?** Each check set is 4 new documents, scored once with the
product of its day. The practice-pool number is the cross-validated F1 on the day of the check.

| check set (stage) | rules added since the previous check | practice pool F1 | unseen F1, product | unseen F1, regex only | product minus regex |
|---|---|---|---|---|---|
| check (11) | (first check) | 0.82 | 0.80 | 0.64 | +0.16 |
| check2 (14) | classifier, party / deadline / category fixes | 0.84 | 0.77 | 0.67 | +0.10 |
| check3 (16) | list runs, issuer "will" | 0.85 | 0.73 | 0.67 | +0.06 |
| check4 (18) | roles tables, command verbs, date ranges, full-duty lead-ins | 0.86 | 0.78 | 0.56 | +0.22 |
| check5 (19) | dash lead-ins, paragraph labels | 0.86 | 0.80 | 0.62 | +0.18 |
| check6 (20) | list markers kept at cleaning; consolidation | 0.86 | 0.76 | 0.55 | +0.21 |

How to read it: the pool number crept up from 0.82 to 0.86 as rules were added. The unseen number moved between
0.73 and 0.80 with no trend (check6: 0.76), because each set has different documents (the regex baseline on the same sets swings
from 0.55 to 0.67). The gap between product and regex is the fairer per-set view; it has not shrunk. With 4 documents
per set, one hard document moves F1 by 0.05 or more, so a single small rule (+0.001 to +0.006 on the pool) cannot be
seen on unseen sets at all. New rules resting on 1-3 documents should therefore be few, and judged by whether the
unseen range rises over several checks, not by one check.

**Would more labelled documents help? (Stage 21)** Hand rules are paused. The trained classifier was re-run under
5-fold document CV on all 50 gold documents, training on 10, 20, 30 or 40 of them:

| training documents | 10 | 20 | 30 | 40 |
|---|---|---|---|---|
| product F1 (classifier "or" step) | 0.824 | 0.828 | 0.830 | 0.832 |
| gain over no classifier (0.818) | +0.007 | +0.011 | +0.013 | +0.015 |

The curve still rises but flattens (+0.002 per 10 documents): another 40 labelled documents would add roughly
+0.003 to +0.005 F1. Two cheap upgrades (embedding the previous sentence and lead-in; adding simple features such
as "has a modal", "list item", section type) made the classifier better on its own but not the product (+0.000 and
−0.007), so neither was kept. Trained type and category classifiers also lost to the current choices (type: cue
rules 0.92 vs 0.80; category: model 0.68 vs 0.66 vs keyword code 0.64). Details in NOTES (Stage 21).

**How many documents each rule rests on.** Every rule was kept only if it raised F1 across the practice set without
hurting any document type. Some rules change the output of only one or two practice documents, so their gain is
**weakly supported** and may not carry over to new documents:

- the roles-table rule (1 document);
- typing "Do not ... / Never ..." as a prohibition (1 document);
- the date-range and no-year date reading (changes no scored output; checked by eye on 8 real tenders);
- the issuer "will" process rule (3 documents, thin).
- **dash lead-ins** ("shall include the following:—", "must include-" read like a colon; **idea from check4**, decided
  on the pool: +0.006 F1, 3 documents, two of them added to the pool for this rule, so thin);
- **paragraph label lines** ("(k) Taxes." as a heading, not a requirement; **idea from check4**: +0.001 F1, 6
  documents, small).
- **list markers kept at cleaning** (each HTML `<li>` becomes a "- " line, nested items indented; PDF bullet glyphs
  become "•"; **idea from check5**: page 48's lists had lost their bullets in the text). +0.002 F1 on the pool, 3
  documents (two through re-collected list markers), 0 gold quotes broke; thin. `cleaner.KEEP_LISTS = False` turns
  it off. On check6 it fired on one document (the tender brief, 20 list lines): dates and funding caps in lists
  were found, but lists of organisation types were both missed and over-listed, so no net verdict yet.

Two other check4 ideas were not built: treating the buyer's own "requires / is seeking" sentences as traps (4 of the
6 such sentences in the pool are real requirements), and reading two-column "label | text" table cells (no pool
document has such a table, so nothing could test it). check5, collected after these decisions, was the first unseen
test of the two new rules: they fired on only 3 of its lines (one contract), too few to confirm them, with no visible harm.

The broad rules (keep shall/must, the classifier, trap rules, list rules, command verbs, full-duty lead-ins such as
"Contaminated sharps shall be discarded ... in containers that are:") change 8 to 27 of the 27 documents. Details
are in NOTES (Stages 17-19).

The practice pool now also holds a title-block notice form (page 40: labelled fields, dates on their own lines);
the finder found 5 of its 6 requirements but also listed the buyer's own "the Council requires ..." scope
sentences. Still missing from the pool: a real services contract with an SLA table (none found as HTML; it needs a
file download, which was not done).

## Limits

- **English only**, and tuned on tenders, NDAs and service terms, university IT policies and US/EU
  regulations. Other kinds of document will do worse.
- It **misses about one requirement in four to three** on new documents (about one in six after the review list). Use the "please check" list, and do not use
  the matrix as the only compliance check for a bid.
- **Party is right about 7 times in 10 and category about 7 in 10** (24-document pool, cross-validated, after the
  Stage 13 fixes: lowercase roles such as "processor" or "patient" are now on the party list, and the category
  prompt has tie-breaks). Treat party and category as a first sort, not an answer.
- About a quarter of the look-alike sentences (traps) still end up in the matrix.
- Deadlines and amounts are found by pattern rules. Deadlines now include timing words ("immediately", "at least
  annually", "before award"); about 3 in 4 deadlines are found on the pool, fewer on new documents (8 of 25 on the
  check set).
- **"Should" sentences are treated as advice, not requirements**: they go to the separate Recommendations list,
  not the matrix or the "please check" list (unless they carry a date). The annotation rules say so and the gold follows them everywhere. Tenders
  often use "should" for real submission instructions ("Proposals should be limited to 15 pages", "This section
  should include ..."). On the check set this is why one tender's recall was only 0.45-0.50. When you read a tender,
  read the Recommendations list too. Software wish-lists count "should" sentences as requirements; this tool
  does not.
- **Roles tables** (a column per party, cells with duties) and **RACI matrices** are read when the page shows them
  one row per line with cells joined by " | " (HTML tables, some PDFs): each duty cell becomes a row with its
  column's party. The rule was measured on one table document only (pool CV: policy F1 +0.13); PDF tables whose
  cells come out as loose text are not recognised.
- **Key dates** come from pattern rules, are shown apart from the matrix and are not counted as requirements.
- Scanned PDFs have no text layer and give nothing. Run OCR first.
- A requirement repeated in two places appears twice, on purpose.

## Settings (`config.yaml`)

| Setting | Default | What it does |
|---|---|---|
| `workers` | `8` | model calls at once; match LM Studio's parallel setting |
| `req_classifier` | `true` | also keep sentences the trained classifier (`models/req-classifier.json`) is sure of: +3 points recall at the same precision, about 5 s per 30 pages; `run --no-classifier` or the page checkbox turns it off |
| `category_model` | `true` | the model picks the category; `false` uses the keyword rule (about 25 s faster per 30 pages, about 10 points less accurate on dev) |
| `requirements_vault` | `false` | `true` also writes one Obsidian note per requirement into the vault (about 30 s more per 30 pages) |
| `prelabel_strong` | `true` | sentences with shall / must are kept by code without a model call |

## For developers

- Tests (no LM Studio needed): `.venv\Scripts\python.exe -m pytest -q tests`
- Re-score the pool with cross-validation: `.venv\Scripts\python.exe -m slmresearch reqeval B0 M8c C2or --gold gold_v2 --pool --base M8c`
- Retrain the classifier after gold changes: `.venv\Scripts\python.exe -m slmresearch reqclf-train` (all 28 gold documents)
- The full history of experiments, including what did not work, is in [`NOTES.md`](NOTES.md).
