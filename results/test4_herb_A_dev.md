# Test 4: how much context Jev needs (herb A, dev split, 40 questions)

Views: label = date, session and the first 90 characters; c300 / c1500 / c6000 = that many characters of the answer (plus a quarter as much of the ask); chunks = the record cut into 1,200-character pieces, best piece counts; batch12 = 12 records in one request, one question each.

| View | Records judged | AUROC | Evidence kept at 0.5 | Non-evidence kept at 0.5 | Hard negatives kept at 0.5 | Jev tokens per record |
|---|---|---|---|---|---|---|
| label | 1385 | 0.531 | 2% | 1% | 3% | 391 |
| c300 | 1385 | 0.541 | 4% | 4% | 8% | 416 |
| c1500 | 1385 | 0.576 | 9% | 5% | 10% | 449 |
| c6000 | 1385 | 0.580 | 9% | 5% | 10% | 486 |
| chunks | 1385 | 0.575 | 9% | 5% | 10% | 554 |
| batch12 | 1385 | 0.699 | 32% | 10% | 19% | 234 |
| single_q | 1385 | 0.584 | 21% | 13% | 24% | 511 |

Whole-session view: 873 sessions judged, AUROC 0.746, evidence sessions kept at 0.5: 36%, other sessions kept at 0.5: 12%, Jev tokens per session: 905.
