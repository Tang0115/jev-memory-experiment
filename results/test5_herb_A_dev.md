# Test 5: how Jev can know it has enough (herb A, dev split, 60 questions)

180 contexts; the writer was graded correct on 64 (36%). 'Right when it says enough' = share of those contexts where the writer was correct.

| Check | AUROC | Says enough at 0.5 | Right when enough, 0.5 | Says enough at 0.7 | Right when enough, 0.7 | Says enough at 0.9 | Right when enough, 0.9 |
|---|---|---|---|---|---|---|---|
| single | 0.553 | 42% (75) | 39% | 26% (46) | 39% | 11% (19) | 42% |
| twopart | 0.561 | 15% (27) | 33% | 10% (18) | 33% | 3% (6) | 17% |
| facts | 0.559 | 24% (43) | 37% | 10% (18) | 33% | 3% (5) | 40% |
| claim | 0.511 | 0% (0) | n/a | 0% (0) | n/a | 0% (0) | n/a |

Writer correct by context kind:

| Context | n | Writer correct |
|---|---|---|
| all_evidence | 40 | 50% |
| evidence_plus_lookalikes | 40 | 45% |
| half_evidence | 40 | 15% |
| lookalikes | 60 | 33% |
