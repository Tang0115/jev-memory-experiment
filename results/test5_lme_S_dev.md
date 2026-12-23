# Test 5: how Jev can know it has enough (lme S, dev split, 60 questions)

216 contexts; the writer was graded correct on 115 (53%). 'Right when it says enough' = share of those contexts where the writer was correct.

| Check | AUROC | Says enough at 0.5 | Right when enough, 0.5 | Says enough at 0.7 | Right when enough, 0.7 | Says enough at 0.9 | Right when enough, 0.9 |
|---|---|---|---|---|---|---|---|
| single | 0.920 | 51% (110) | 91% | 44% (94) | 93% | 27% (59) | 93% |
| twopart | 0.906 | 36% (78) | 91% | 29% (62) | 92% | 18% (39) | 92% |
| facts | 0.911 | 37% (79) | 90% | 29% (62) | 92% | 23% (49) | 96% |
| claim | 0.893 | 16% (35) | 97% | 10% (22) | 95% | 3% (6) | 83% |

Writer correct by context kind:

| Context | n | Writer correct |
|---|---|---|
| all_evidence | 52 | 96% |
| evidence_plus_lookalikes | 52 | 94% |
| half_evidence | 52 | 23% |
| lookalikes | 60 | 7% |
