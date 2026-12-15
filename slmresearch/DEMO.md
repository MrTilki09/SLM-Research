# Demo: one real tender, start to finish

This walks through one real tender: what you run, what comes out, and how much to trust it.

## The one command

LM Studio must be running, with `qwen2.5-3b-instruct` loaded (see the README). From the `slmresearch` folder:

```powershell
.venv\Scripts\python.exe -m slmresearch run "data\requirements\raw_check2\tender-kempseypc-it-youth-hub.pdf" --method requirements
```

Or open the page (`.venv\Scripts\python.exe -m slmresearch serve --port 8766`, then <http://localhost:8766/requirements>),
pick the PDF and press **Find requirements**.

## The document

Kempsey Parish Council (UK), *Invitation to Tender: Kempsey IT & Youth Hub small building*, published on
Contracts Finder. It is a full 14-page PDF of 4,074 words, the whole file and not an excerpt.

## What came out (run of 2026-12-05, Stage 15 code)

- **Time:** 30 seconds from start to finish, with LM Studio at 8 parallel requests.
- **Key dates** (top of the page and of `run-report.md`, found by code, not by the model):
  **noon on 2 March 2026** · "Tender closes at 12 noon on 2 March 2026".
- **Matrix** (`runs/<time>/requirements.csv`): 94 rows, made up of 52 obligations, 28 permissions and 14 prohibitions.
- **"Please check" list** (`requirements-review.csv`): 40 sentences that were not kept but look like they might be
  requirements.
- **Recommendations** (`requirements-recommendations.csv`): 6 "should" sentences. They are advice, not
  requirements, so they are not counted in the matrix, but a bidder still sees them.

### The first 10 rows of the matrix

| # | Type | Section | Party | Category | Deadline | Quote (shortened) |
|---|---|---|---|---|---|---|
| 1 | prohibition | INVITATION TO TENDER | closing date and time | schedule | | Bids submitted after the stated closing date and time will not be considered. |
| 2 | permission | 1 INTRODUCTION | Bidders | eligibility | | 1.2 All interested Bidders can submit a Bid for this Procurement. |
| 3 | obligation | 1 INTRODUCTION | Procurement Documents | commercial | | 1.7 All documents and bids must be in English and subject exclusively to English law. |
| 4 | obligation | 1 INTRODUCTION | Bidders | submission | | 1.8 All Bidders are required to complete the ITT Submission Pack in full. |
| 5 | permission | 1 INTRODUCTION | Authority | other | | 1.11 The Authority reserves the right to vary the procedure ... |
| 6 | obligation | 1 INTRODUCTION | and | eligibility | | and shall include the Supplier's successors |
| 7 | obligation | 2 PROCESS | Bidders | commercial | | 2.3 ... it is the Bidder's responsibility to ensure that it fully understands the requirements ... |
| 8 | obligation | 2 PROCESS | Bidders | submission | | 2.4 Bids must be submitted following the instructions set out in Section 3 ... |
| 9 | permission | 2 PROCESS | Authority | submission | Upon receipt | 2.5 Upon receipt of a Bid the Authority may wish to pose post-Bid clarification questions ... |
| 10 | obligation | 2 PROCESS | Bidders | technical | | 2.6 Bidders' answers to each of the ITT questions must be self-contained ... |

How to read these rows:

- **Rows 2-4, 7, 8 and 10** are exactly what a bidder needs.
- **Row 1** is a real rule, but its party is wrong: it should be "Bidders".
- **Row 6** is a piece of a definition ("Supplier means ... and shall include the Supplier's successors"). It is not a
  requirement. A rule to drop such "and ..." fragments was tested in Stage 15 and did not help on the 24 documents,
  so it was not kept.
- **Row 9** is arguable. The annotation rules treat "may wish to" as a hedge, so it should not be listed.

Further down, the matrix has every "must" in the submission instructions:

- e-mail the bid to the Clerk;
- Word or PDF format;
- signed hard copies before award;
- the questionnaire;
- confidentiality marking;
- prices held firm for 60 days.

It also has the Authority's rights to reject or disqualify bids, which are typed as permissions.

### Key dates

The closing date used to be only on the review list, because it is a title-block line with no "must".
Since Stage 15 a code-only **Key dates** block picks up closing dates, question deadlines, site visits, award and
contract start from title blocks, schedules and tables, and shows them above the matrix. It is not counted as
requirements (adding these lines as matrix rows did not change the score on the 24 documents). Since Stage 16 it
also reads date ranges ("November 6 through November 12"), dates without a year ("March 19 at 5:00 PM") and the
weekday in front of a date.

### The "please check" list (40 sentences)

The first entries are:

- `deadline` | Construction before 31 March 2027 + 5 year maintenance period
- `deadline` | ... Tender closes at 12 noon on 2 March 2026 (also in the Key dates block)

The rest of the list is mostly:

- "should not" sentences ("1.5 Bidders should not approach any member of the Authority ...");
- the Authority describing its own process;
- definitions;
- list lead-ins ("5.13 The Authority reserves the right at any time:").

A bidder can go through all 40 in about five minutes. **Read it every time.**

If a PDF line comes out as unreadable characters (a font the PDF reader cannot decode), it goes to this list with
the note **"check the PDF"** instead of into the matrix. This tender has none; a San Diego RFP tested the same day
had 2.

### Recommendations (6 sentences)

For example "2.7 Answers should contain information to evidence and demonstrate ..." and "6.1 Bidders should ensure
that they have fully read this ITT ...". They are good advice for writing the bid; they are not counted as
requirements.

## How much to trust it

Each number below is scored against requirement lists that people wrote by hand from fixed rules
([`data/requirements/GUIDELINES.md`](data/requirements/GUIDELINES.md)). This tender is one of the four
"check2" documents. They were scored once, after all tuning, and never used to change anything.

| Documents | Recall | Precision | F1 | Recall after reading the review list |
|---|---|---|---|---|
| 30 documents used in development (cross-validated, Stage 19 code) | 0.86 | 0.85 | 0.86 | 0.90 |
| 4 unseen documents, first check (Stage 13 code) | 0.76 | 0.89 | 0.82 | 0.91 |
| **4 unseen documents, second check (Stage 14 code; this tender is one of them)** | **0.73** | **0.82** | **0.77** | **0.84** |
| Regex baseline, second check (no model) | 0.55 | 0.86 | 0.67 | 0.79 |
| 4 unseen documents, third check (check3, Stage 15 code) | 0.64 | 0.86 | 0.73 | 0.84 |
| 4 unseen documents, fourth check (check4, Stage 18 code) | 0.73 | 0.84 | 0.78 | 0.76 |
| 4 unseen documents, fifth check (check5, Stage 19 code) | 0.74 | 0.88 | 0.80 | 0.78 |
| 4 unseen documents, sixth check (check6, Stage 20 code) | 0.73 | 0.80 | 0.76 | 0.81 |
| This tender alone (its first 1,800 words, as scored in the second check) | 0.63 | 0.78 | 0.69 | - |

Each unseen set was scored once with the code of its day and is not re-scored: those documents have now been
looked at, so a new score on them would not be a fair test. The last four (check3-check6) are the most honest guide:
**on new documents expect F1 around 0.73-0.80**, below the development estimate.

In plain words:

- **On new documents it finds about 2 to 3 of every 4 requirements.** On this tender it found fewer than 2 in 3, because
  many of its requirements have no "must" (title-block dates, "Read, complete and submit" checklists).
- **About 1 listed row in 5 is not a real requirement.** These are mostly the Authority's own process ("will
  evaluate") and fragments.
- **Party is right about 7 times in 10, category about 7 in 10, and deadlines are found for about 1 in 3** on new
  documents. Treat these columns as a first sort.
- Do not use the matrix as the only compliance check for a bid. Use it as a fast first pass, then read the
  review list.
