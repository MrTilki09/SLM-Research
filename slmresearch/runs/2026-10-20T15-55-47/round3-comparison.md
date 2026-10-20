| run | setup | dev found | dev trapped | dev useful | dev produced | dev calls | dev seconds | heldout found | heldout trapped | heldout useful | heldout produced | heldout calls | heldout seconds | ALL found | ALL trapped | ALL useful | ALL produced | ALL calls | ALL seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Run D, replayed | one sentence per call, old extract prompt | 13/30 (0.433) | 1 | 0.765 | 17 | 21 | 6.9 | 20/32 (0.625) | 4 | 0.833 | 24 | 26 | 9.7 | 33/62 (0.532) | 5 | 0.805 | 41 | 47 | 16.6 |
| Run A, replayed | whole page, old extract prompt | 8/30 (0.267) | 1 | 0.9 | 10 | 3 | 5.4 | 10/32 (0.312) | 0 | 1.0 | 10 | 3 | 4.7 | 18/62 (0.29) | 1 | 0.95 | 20 | 6 | 10.1 |
| Clauses, no model | every clause is a fact | 30/30 (1.0) | 6 | 0.789 | 38 | 0 (no model) | 0 | 30/32 (0.938) | 6 | 0.6 | 50 | 0 (no model) | 0 | 60/62 (0.968) | 12 | 0.682 | 88 | 0 (no model) | 0 |
| Clauses + label job | label_clauses, first prompt | 30/30 (1.0) | 0 | 0.938 | 32 | 38 | 3.5 | 28/32 (0.875) | 0 | 0.824 | 34 | 50 | 4.1 | 58/62 (0.935) | 0 | 0.879 | 66 | 88 | 7.5 |

Runs: Run D, replayed = `runs/2026-10-20T15-50-42`; Run A, replayed = `runs/2026-10-20T15-50-41`; Clauses, no model = `runs/2026-10-20T15-53-23`; Clauses + label job = `runs/2026-10-20T15-54-23`
