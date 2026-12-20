# ReqExp test set (public, second test set)

Source: Zenodo record 4630687, "ReqExp: BERT-based ML Model for Extracting Software Requirements",
https://zenodo.org/records/4630687 . Licence: **CC BY 4.0** (attribution: the ReqExp authors, Zenodo 4630687).
Downloaded 2026-12-04 into `raw/` unchanged (`record.json` is the Zenodo metadata).

| file | use here | rows |
|---|---|---|
| `PURE_valid.csv` | **dev** (decisions allowed) | see NOTES |
| `PURE_test.csv` | held-out, scored once at the end | |
| `Final_dataset_RFIs.csv` | held-out, scored once at the end (real RFI sentences) | |
| `PURE_train.csv` | not downloaded, not used | |

Task: one sentence -> requirement or not ("Req/Not Req"). Published BERT results to compare (from the ReqExp work):
PURE precision 0.92 / recall 0.80; RFIs precision 0.90 / recall 0.71. Their notion of "requirement" is a software
requirement: "should" sentences and bare feature phrases count, which our GUIDELINES call hedges.
