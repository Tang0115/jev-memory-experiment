# Test 4: how much context Jev needs (lme S, dev split, 52 questions)

Views: label = date, session and the first 90 characters; c300 / c1500 / c6000 = that many characters of the answer (plus a quarter as much of the ask); chunks = the record cut into 1,200-character pieces, best piece counts; batch12 = 12 records in one request, one question each.

| View | Records judged | AUROC | Evidence kept at 0.5 | Non-evidence kept at 0.5 | Hard negatives kept at 0.5 | Jev tokens per record |
|---|---|---|---|---|---|---|
| label | 1136 | 0.728 | 8% | 0% | 0% | 376 |
| c300 | 1136 | 0.862 | 22% | 1% | 2% | 458 |
| c1500 | 1136 | 0.951 | 40% | 2% | 4% | 700 |
| c6000 | 1136 | 0.939 | 41% | 2% | 4% | 819 |
| chunks | 1136 | 0.946 | 39% | 2% | 4% | 1,272 |
| batch12 | 1136 | 0.979 | 91% | 5% | 9% | 578 |
| single_q | 1136 | 0.969 | 67% | 3% | 7% | 866 |

Whole-session view: 685 sessions judged, AUROC 0.982, evidence sessions kept at 0.5: 55%, other sessions kept at 0.5: 0%, Jev tokens per session: 1,616.
