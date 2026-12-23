# Results: can a cheap search steered by Jev replace an agent that reads the log?

Every number is measured from the saved rows in `results/rows/`. Full tables: [test](results/report.md), [agent](results/report-agent.md), [fresh](results/report-fresh.md), [fresh_agent](results/report-fresh_agent.md). Method IDs are explained in the [README](README.md#methods).

## Answer

**No, not on its own.** The agent that searches the raw log was more accurate on both benchmarks and both log sizes, and the target of half its cost was missed everywhere.

- **The original walk failed.** Letting Jev navigate the graph lost clearly to plain keyword search on the one log where it could run properly.
- **Using Jev as a judge worked better.** Search finds candidates and Jev decides which to keep. Version 2, built this way, beat the improved version 1 on questions neither had been tuned on.
- **On chat history, cheap search first with the agent as a fallback nearly matched the agent** (88% against 90% on the large log) for 72% of its Claude tokens. The target was 50%.
- **On work logs it did not work.** Jev's "I have enough" was right only about half the time.

## Main results

Share graded fully correct, on 100 questions per benchmark that no method was tuned on.

| Method | Chat, small | Chat, large | Work, small | Work, large |
|---|---|---|---|---|
| Search + Jev judge (HJ) | 79 | 68 | 41 | 41 |
| Improved version 1 (GX) | 80 | 70 | 51 | 44 |
| Version 2 (V2) | 85 | 78 | 59 | 57 |
| Agent given version 2's file list (AH) | 88 | 89 | 67 | 67 |
| Agent searching alone (AG) | **90** | **90** | **69** | **74** |

Chat is LongMemEval (about 245 and 2,450 records per question). Work is HERB (about 1,250 and 38,600 records).

**Read the work-log scores with care.** 33 of every 100 of those questions have no answer in the log, so a method that always says "not found" scores 33. On the 67 answerable questions in the large work log: HJ 13%, GX 18%, V2 40%, AH 57%, AG 66%.

### Version 2 against the others (exact paired test)

| Comparison | Log | n | Only V2 right | Only the other right | p |
|---|---|---|---|---|---|
| V2 vs GX | Chat, small | 200 | 13 | 3 | 0.021 |
| V2 vs GX | Chat, large | 100 | 10 | 2 | 0.039 |
| V2 vs GX | Work, small | 200 | 33 | 13 | 0.0045 |
| V2 vs GX | Work, large | 200 | 35 | 9 | 0.0001 |
| V2 vs agent | Chat, small | 100 | 2 | 7 | 0.18 |
| V2 vs agent | Chat, large | 100 | 1 | 13 | 0.002 |
| V2 vs agent | Work, small | 100 | 2 | 12 | 0.013 |
| V2 vs agent | Work, large | 100 | 2 | 19 | 0.0002 |

These p-values are not adjusted for the number of comparisons. The two chat results against GX would not survive a strict adjustment.

## Does it hold as the log grows?

- V2 fell from 85 to 78 on chat (n=100, p=0.14) and from 55 to 52 on work (n=200, p=0.29). Neither drop is statistically clear, and neither rules out a real one.
- The agent did not fall: 90 to 90 on chat, 69 to 74 on work (p=0.13).
- So the idea that raw search breaks down as the log grows was **not** supported at these sizes. The agent did use more tokens: 22,252 to 28,381 on chat, 100,333 to 162,280 on work.

## What if Jev reads everything?

JS skips search and the graph: Jev judges all 38,600 records and the best 40 at most go to the writer. Run on the same 100 questions of the large work log.

| Method | Correct, all | Correct, answerable (n=67) | Against JS on answerable (only JS right, only the other right) | p |
|---|---|---|---|---|
| HJ | 41% | 13% | 11, 1 | 0.006 |
| GX | 44% | 18% | 8, 1 | 0.039 |
| **JS** | 51% | 28% | | |
| V2 | 57% | 40% | 3, 11 | 0.057 |
| AH | 67% | 57% | 1, 20 | <0.001 |
| AG | 74% | 66% | 1, 26 | <0.001 |

- **Reading everything did not beat version 2.** V2 scored higher, but the gap is not statistically clear (p=0.24 on all 100 questions).
- **Seeing a record was not enough.** With lists cut to the same length as V2's for each question, Jev's top-scored records held 16% of the evidence records and V2's held 57%. V2 found more on 50 of 67 questions, JS on 11, with 6 ties. Even all records Jev scored 0.2 or higher (median 761 per question) held only 34%.
- So on this log the limit is not only search. Jev, asked about records in isolation with version 1's question, scores much of the evidence low. V2's search and same-team links added what those scores missed.
- JS beat the version 1 methods, so their narrow search did cost them something too.
- Cost: $0.299 of Jev per question, about $30 in total. V2 used $0.008 of Jev per question.

## The original walk

- Small chat log, 240 questions: walk 39%, keyword search 72% (p<0.001).
- Everywhere else its first step had more starting points than Jev's 255-option limit. On both work logs it never started. On the large chat log it failed to start on 229 of 240 questions and never showed the writer a record. Its 33% (work) and 6% (large chat) are only the questions where "not found" is correct. They are **not** search scores.
- A variant with the start step replaced (WS70) did run and still lost: 40% on small chat, 34% on large chat, 32% on large work.

## Pass marks set before the runs

| Mark | Chat GX | Chat V2 | Work GX | Work V2 |
|---|---|---|---|---|
| B1: cheap-first within 5 points of the agent on both logs | pass (-1, -2) | pass (-3, -1) | miss (-6, -4) | miss (-5, -7) |
| B2: at most 50% of the agent's tokens and dollars, large log | miss (72%, 73%) | miss (78%, 140%) | miss (89%, 95%) | miss (97%, 151%) |
| B3: right at least 85% of the time when it says "enough" | pass (96%, 90%) | pass (95%, 94%) | miss (36%, 40%) | miss (59%, 51%) |
| B4: evidence found drops at most 6 points; Jev cost up at most 1.5x | miss (79% to 67%) | miss (94% to 84%) | pass, but only from 9% to 7% | miss (62% to 55%) |

The table uses the unused questions. The marks were written for W70 and GX; V2 did not exist then, so its column is an addition. On the original agent subset, GX gave the same passes and misses. W70 missed T1 (a walk beats both K8 and KJ), B2 and B3 on both benchmarks. Its "pass" on B1 and B4 for work logs is empty, because it never started and the agent answered everything.

## Cost

- Per question on the large work log: V2 31,515 Claude tokens and $0.136 ($0.127 Claude, $0.008 Jev); agent 162,280 tokens and $0.183. V2 used 19% of the tokens but 74% of the dollars, because most of the agent's tokens are cheap cached re-reads.
- Per question on the large chat log: V2 9,081 tokens and $0.038; agent 28,381 tokens and $0.042.
- Per right answer on answerable questions there: V2 $0.345, agent $0.275. V2 is cheaper per question but not per right answer.
- GX dollar figures are too low: it often reused a prompt another method had already cached. Compare tokens for GX, not dollars.
- Jev itself was tiny for V2: at most about $0.008 per question. Reading every record in the large work log cost $0.299 per question, more than the agent's $0.183.
- Whole experiment, including runs that were redone: about $54 of Jev at the standard price ($30 of it for JS on the large work log), and about $797 of Claude at API prices. The Claude calls ran on a subscription, so that was not a bill. Visual page runs and Jev calls outside the saved rows are not included.

## How version 1 became version 2

1. Version 1 results showed the walk reaching the right place and then rejecting it: 94 of its LongMemEval misses.
2. Version 2 stopped navigating record by record. Search and simple links propose; Jev judges.
3. On work logs, the product name alone reached 51% of the evidence channels. Adding channels with the same team reached 89% (40 questions). This is the one place the graph clearly helped.
4. Jev was asked three small questions per record instead of one, and more context was kept.
5. Settings were chosen on 60 development questions per benchmark, frozen, then tested on questions not used before.

## Cost per right answer and 95% intervals

100 unused questions per log (`fresh_agent`): 94 answerable on chat, 67 on work. Total cost is Claude (writer or agent) plus Jev; the grader is left out. Intervals are Wilson intervals. Made by `scripts/cost_and_uncertainty.py`.

| Log | Method | Right, answerable | 95% interval | Jev $/q | Claude $/q | Total $/q | $ per right answer, answerable | $ per right answer, all 100 |
|---|---|---|---|---|---|---|---|---|
| Chat, small | Version 1, improved | 74 of 94 (79%) | 69 to 86 | 0.0012 | 0.0037 | 0.0048 | 0.006 | 0.006 |
| Chat, small | Version 2 | 79 of 94 (84%) | 75 to 90 | 0.0012 | 0.0313 | 0.0325 | 0.039 | 0.038 |
| Chat, small | Agent with version 2's list | 82 of 94 (87%) | 79 to 93 | 0.0012 | 0.0334 | 0.0346 | 0.040 | 0.039 |
| Chat, small | Agent | 84 of 94 (89%) | 82 to 94 | 0.0000 | 0.0336 | 0.0336 | 0.038 | 0.037 |
| Chat, large | Version 1, improved | 64 of 94 (68%) | 58 to 77 | 0.0012 | 0.0046 | 0.0059 | 0.009 | 0.008 |
| Chat, large | Version 2 | 72 of 94 (77%) | 67 to 84 | 0.0012 | 0.0384 | 0.0396 | 0.052 | 0.051 |
| Chat, large | Agent with version 2's list | 83 of 94 (88%) | 80 to 93 | 0.0012 | 0.0403 | 0.0415 | 0.047 | 0.047 |
| Chat, large | Agent | 84 of 94 (89%) | 82 to 94 | 0.0000 | 0.0421 | 0.0421 | 0.047 | 0.047 |
| Work, small | Version 1, improved | 18 of 67 (27%) | 18 to 39 | 0.0008 | 0.0179 | 0.0188 | 0.086 | 0.037 |
| Work, small | Version 2 | 29 of 67 (43%) | 32 to 55 | 0.0057 | 0.1378 | 0.1434 | 0.333 | 0.243 |
| Work, small | Agent with version 2's list | 38 of 67 (57%) | 45 to 68 | 0.0057 | 0.1168 | 0.1224 | 0.215 | 0.183 |
| Work, small | Agent | 39 of 67 (58%) | 46 to 69 | 0.0000 | 0.1326 | 0.1326 | 0.218 | 0.192 |
| Work, large | Version 1, improved | 12 of 67 (18%) | 11 to 29 | 0.0008 | 0.0149 | 0.0157 | 0.109 | 0.036 |
| Work, large | Version 2 | 27 of 67 (40%) | 29 to 52 | 0.0083 | 0.1273 | 0.1356 | 0.345 | 0.238 |
| Work, large | Jev reads everything | 19 of 67 (28%) | 19 to 40 | 0.2995 | 0.0443 | 0.3438 | 1.226 | 0.674 |
| Work, large | Agent with version 2's list | 38 of 67 (57%) | 45 to 68 | 0.0083 | 0.1582 | 0.1665 | 0.286 | 0.249 |
| Work, large | Agent | 44 of 67 (66%) | 54 to 76 | 0.0000 | 0.1829 | 0.1829 | 0.275 | 0.247 |

Version 1's dollar figures are too low, because it often reused a prompt another method had already cached. Do not compare them. On the large work log version 2 costs less per question than the agent but more per right answer on answerable questions. No interval was computed for cost per right answer.

Paired differences, bootstrap over questions (10,000 draws). They cover the choice of questions only, not run-to-run variation, and are not adjusted for the number of comparisons.

| Log | Difference (answerable) | Points | 95% interval |
|---|---|---|---|
| Chat, small | Version 2 minus Version 1, improved | +5 | -1 to +12 |
| Chat, small | Agent minus Version 2 | +5 | +0 to +12 |
| Chat, large | Version 2 minus Version 1, improved | +9 | +2 to +16 |
| Chat, large | Agent minus Version 2 | +13 | +5 to +20 |
| Work, small | Version 2 minus Version 1, improved | +16 | +4 to +28 |
| Work, small | Agent minus Version 2 | +15 | +4 to +25 |
| Work, large | Version 2 minus Version 1, improved | +22 | +10 to +34 |
| Work, large | Agent minus Version 2 | +25 | +13 to +37 |
| Work, large | Version 2 minus Jev reads everything | +12 | +1 to +22 |

On the large work log, version 2 against reading everything is borderline: the interval just excludes zero, while the exact paired test gives p=0.057. We treat it as unproven.

## Pass mark for cost (B2)

Set before the runs: at most 50% of the agent's cost on the large log, in tokens **and** in dollars, for "cheap method first, agent if it is not sure". 100 unused questions per log.

| Log | Cheap method | Right (95% interval) | Agent alone | Tokens | Dollars | Right when it said "enough" (95% interval) |
|---|---|---|---|---|---|---|
| Chat, large | Version 1, improved | 88 (80 to 93) | 90 | 72% | 73% | 44 of 49 (78 to 96) |
| Chat, large | Version 2 | 89 (81 to 94) | 90 | 78% | 140% | 59 of 63 (85 to 98) |
| Work, large | Version 1, improved | 70 (60 to 78) | 74 | 89% | 95% | 7 of 17 (22 to 64) |
| Work, large | Version 2 | 67 (57 to 75) | 74 | 97% | 151% | 12 of 24 (31 to 69) |

All miss. Version 1's 73% and 95% would be higher at full prompt prices.

## Where the original walk failed

146 wrong or partly right answers on answerable questions, small chat log, 240 test questions (walk 93 right, 39%, interval 33 to 45; keyword search 173 right, 72%, interval 66 to 77).

| What happened | Count | Share |
|---|---|---|
| Reached a conversation with evidence, then rejected the evidence | 94 | 64% |
| Kept some evidence, final answer still wrong | 38 | 26% |
| Never reached a conversation with evidence | 14 | 10% |

## Which questions each result used

| Result | Questions | Used before for design or tuning? |
|---|---|---|
| Walk against keyword search | 240 test | Not for tuning those two methods. Their failures later shaped version 2 |
| Version 1, version 2 and agent on four logs; cheap-first; "enough" | 100 `fresh_agent` per benchmark | No |
| Version 2 against version 1 with n=200 | 200 `fresh` | No |
| Jev reads everything | the same 100, large work log | No. Run last, after version 2's results were known |
| How the question to Jev is worded (60% lost, 91% kept) | 52 development questions, small chat log | Yes, practice |
| Saved notes against a fresh agent | 120 unused, in no earlier split (`results/trails/questions.json`) | No |
| Same-team channels (51% to 89%) | 40 already used questions | Yes, practice |

## Saved notes: can a search start from earlier ones?

Large work log, 120 unused answerable questions, 10 products with 12 questions each. Both sides are the file-search agent. "Cold" starts fresh every time. "Trails" leaves a note of at most 80 words after each search and sees the notes and files looked at from earlier questions on the same product, right or wrong. Dollars are Claude at API prices without the grader, and include reading and writing the notes. "Place" is the question's position within its product.

| Questions | n | Right, cold | Right, trails | $ cold | $ trails | $ change | Token change | Turns cold | Turns trails |
|---|---|---|---|---|---|---|---|---|---|
| all | 120 | 54% | 64% | 0.1628 | 0.1397 | -14% | -18% | 13.9 | 11.4 |
| place 1 to 1 | 10 | 60% | 70% | 0.1614 | 0.1646 | +2% | +4% | 15.0 | 13.4 |
| place 2 to 4 | 30 | 47% | 63% | 0.1669 | 0.1673 | +0% | +2% | 13.8 | 13.0 |
| place 5 to 8 | 40 | 57% | 70% | 0.1573 | 0.1321 | -16% | -27% | 13.4 | 11.6 |
| place 9 to 12 | 40 | 55% | 57% | 0.1657 | 0.1204 | -27% | -30% | 14.1 | 9.6 |
| company | 16 | 69% | 69% | 0.1708 | 0.1347 | -21% | -31% | 12.6 | 7.9 |
| content | 42 | 52% | 62% | 0.1696 | 0.1504 | -11% | -15% | 14.7 | 12.7 |
| person | 47 | 47% | 57% | 0.1636 | 0.1395 | -15% | -20% | 13.8 | 11.8 |
| pr | 12 | 67% | 83% | 0.1442 | 0.1230 | -15% | -8% | 13.8 | 11.4 |
| url | 3 | 67% | 100% | 0.0887 | 0.0869 | -2% | +2% | 11.0 | 6.7 |

- **Cost mark (at least 25% cheaper): missed.** 14% cheaper, 95% interval 7% to 20%.
- **Accuracy mark (at most 3 points worse): passed.** 10 points better, 95% interval +3 to +17. Only trails right on 16 questions, only cold right on 4 (exact paired test, p=0.012). The gain was not predicted, so it needs a repeat.
- The first question in each product has no earlier notes. Without those 10, the scores are 59 and 70 right of 110, and trails cost 16% less.
- Intervals draw whole products, because questions in a chain depend on each other. With only 10 products they are rough.
- The savings by position are small groups and noisy.
- Limits: notes came only from the right product, so finding the right note was not tested. HERB often asks several questions about one issue, which favours notes. No unanswerable questions were included. One run per question.

## Limits

- Version 2 was designed after seeing version 1's test results. Its test questions were new, but they come from the same two benchmarks.
- One writer model (Sonnet 5.6), one grader (Opus 5.6), one run per question. Agents can vary from run to run.
- Agent comparisons use 100 questions, so gaps of a few points are uncertain.
- Speed was not compared: tests ran in parallel on one laptop.
- Mem0, Graphiti and HippoRAG 2 were not tested.
- Not every number comes from untouched questions. See the table of question sets above.
- Jev reading every record (JS) uses version 1's single judging question, so the comparison with V2 does not isolate one cause.
