# Method

This is a tidied version of our working plan. The question, the pass marks and the `dev`, `test` and `agent` sets were fixed on 2026-12-22, before any scored run. The `fresh` sets were drawn later from unused questions, for version 2. Other changes are listed at the end.

## The question

When someone asks about past work, can a cheap graph search steered by Jev find the answer as well as an agent that searches the raw log, for far less cost? Does that hold as the log grows?

## Data

| | LongMemEval (cleaned) | HERB |
|---|---|---|
| What it is | A person's chat history with an assistant | A made-up software company: chat, meetings, documents, code changes |
| Small log | S: about 245 records per question | A: one product, about 1,250 records |
| Large log | M: about 2,450 records per question | B: all 30 products, 38,600 records |
| Questions | 500, 30 with no answer in the log | 815 answerable, 699 unanswerable |

Following HERB's own rule, its `team` and `customers` fields are never used for retrieval.

## Models

| Role | Model |
|---|---|
| Decisions | Jev `jev-1.16.0` |
| Writer and agents | Claude Sonnet 5.6 |
| Grader | Claude Opus 5.6 |
| Embeddings | `nomic-embed-text`, local |

Every search method uses the same writer, prompt and grader. Claude ran through its command line tool on a subscription. Dollar figures are the API prices that tool reports, plus Jev at $0.042 per million tokens.

## Question sets

Drawn with a fixed seed and balanced by question type. They are in `results/splits.json`.

| Set | Per benchmark | Use |
|---|---|---|
| `dev` | 60 | Tuning. Never reported as a result |
| `test` | 240 | Version 1 results |
| `agent` | 100 of `test` | Agent runs, which cost far more |
| `fresh` | 200 | Unused until version 2 was frozen |
| `fresh_agent` | 100 of `fresh` | Version 2 against the agents |

## Grading

Correct, partial or wrong. Only fully correct counts. For a question with no answer in the log, only a reply saying so is correct. Paired comparisons use the exact two-sided McNemar test, with no correction for the number of comparisons.

## Sanity checks

If one failed, we would stop and fix the test. All passed.

- **S0:** perfect context is right on at least 80% of answerable questions.
- **S1:** no context is right on at most 15% of them.
- **S2:** the grader accepts at most 1 of 10 deliberately mismatched answers.

## Pass marks

- **T1:** a walk beats both keyword search (K8) and keyword search plus Jev (KJ), p < 0.05.
- **B1:** "cheap method first, agent if it is not sure" is within 5 points of the agent on both log sizes.
- **B2:** it uses at most 50% of the agent's cost on the large log, in tokens and in dollars.
- **B3:** when the cheap method says "enough", it is right at least 85% of the time.
- **B4:** from small to large log, evidence found drops by at most 6 points and Jev's cost rises by at most 1.5x.

[RESULTS.md](RESULTS.md) shows which ones passed.

## What changed after the start

**Before any scored run**
- The walk's first step offers every topic, person and session in one choice. Jev allows 255 options, so the walk can only run properly on the small chat log. We kept it unchanged and added WS70, which lets search choose the starting points.

**After pilot runs**
- LongMemEval's record ids gave away which sessions held the evidence. We replaced them with neutral ids, threw out every small-log row made before that and ran them again.
- HERB employee and customer ids are shown with their names, for every method, because the questions ask for names.
- We tuned GX on the `dev` questions, then froze it.
- We added GS as a secondary method.

**Version 2**
- We designed it after reading version 1's test results, tuned it on questions already used, froze it, then tested it on `fresh`. The large-log runs were added after the small-log result, with no setting changed.
- "Jev reads everything" (JS) on the large work log ran last, after version 2's results were known.
- That run was restarted part-way because of a network fault. Requests and method did not change, but its timings are not reliable.

**Saved notes**
- Added last, after all the results above. The questions had not been used before, and the pass marks were set before the run: at least 25% cheaper than the same agent starting fresh, and at most 3 points less accurate.
- Nothing from the grader reached the agent, so wrong notes were passed on too.
- Both sides read one shared, read-only copy of the log, where the earlier agent runs each had their own.
- A pilot on 3 `dev` questions led to one fix in how cited files are read.

**Not in this repo**
- The invalid rows from before the two pilot fixes.
- An unfinished version 3. We stopped it after 6 practice questions and drew nothing from it.
