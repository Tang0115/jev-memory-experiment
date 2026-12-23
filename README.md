# Intern with a map

![A small robot reads a map in a maze of bookshelves, with red dashed paths looping around it](images/00-cover.jpg)

Can a tiny, cheap model find the right memory for an AI agent, so the agent doesn't have to dig through the whole log? We gave [Jev](https://typesafe.ai), a small model that only makes yes/no style decisions, a graph of past conversations to walk through. Then we compared it with keyword search and with an agent that searches the raw log.

**Short answer: no.** The walk lost to keyword search. A second version that dropped the walk did much better, but the agent still won.

An experiment by the people building [trmi](https://trmi.dev). This is not trmi's code.

## Results

![Share of answerable questions graded fully correct on four logs](images/01-accuracy-four-logs.png)

Share of **answerable** questions graded fully correct, on questions no method was tuned on:

| | Chat, small | Chat, large | Work, small | Work, large |
|---|---|---|---|---|
| Version 1, improved | 79% | 68% | 27% | 18% |
| Version 2 (search, then Jev sorts) | 84% | 77% | 43% | 40% |
| Agent searching the raw log | **89%** | **89%** | **58%** | **66%** |

- **The original walk:** 39%, against 72% for plain keyword search (small chat log, 240 questions).
- **Cost on the large work log:** version 2 cost $0.136 a question and the agent $0.183. Per *right* answer, version 2 cost more: $0.345 against $0.275.
- **Jev reading all 38,600 records for every question:** 28% right, at $0.34 a question.
- **Cheap one first, agent as backup:** 88% against the agent's 90% on the large chat log, for about 73% of the cost. That cost is a little flattering, because version 1 often reused text another method had already paid to cache. Our target was half, so it missed either way.
- **Letting the agent leave notes for the next search:** right answers went from 54% to 64%, and it cost 14% less. Our target was 25% less.

Everything, with intervals and paired tests, is in [RESULTS.md](RESULTS.md). How it was set up, the pass marks and what changed along the way are in [METHOD.md](METHOD.md).

## Check the numbers yourself

Every answer, grade and cost is saved in `results/rows/`, one JSON line per question and method. You need no API key or dataset for this:

```
pip install -r requirements.txt
python3 -m jevwalk.report --split fresh_agent   # tables; also: test, dev, agent, fresh
python3 scripts/cost_and_uncertainty.py         # cost per right answer, intervals
python3 -m jevwalk.trails report                # the test with saved notes
python3 scripts/make_charts.py                  # charts and results/benchmark-results.csv
```

## Run it again

You need:

- Python 3.
- A TypeSafe key: copy `.env.example` to `.env` and fill it in.
- The `claude` command line tool, logged in. It runs the writer, the agents and the grader.
- [Ollama](https://ollama.com) running, with `ollama pull nomic-embed-text`.
- The two datasets, about 3 GB:

```
hf download xiaowu0162/longmemeval-cleaned --repo-type dataset --local-dir data/LongMemEval
hf download Salesforce/HERB --repo-type dataset --local-dir data/HERB
python3 -m jevwalk.run prep
```

Set `JEVWALK_DATA` to keep the data somewhere else. Agent working folders go to `~/jevwalk-runs`, or to `JEVWALK_RUNS`.

Try it with fake model replies first. This spends nothing:

```
python3 -m jevwalk.run run --bench lme --size S --methods K8,W70,V2,AG --limit 2 --fake
```

Then a real run. Finished questions are skipped, so move `results/rows/` away first if you want fresh answers:

```
python3 -m jevwalk.run run --bench lme  --size S --methods K8,W70 --split test --workers 4
python3 -m jevwalk.run run --bench herb --size B --methods V2,AG  --split fresh_agent --workers 4
```

`lme` has sizes `S` and `M`; `herb` has `A` and `B`. A usage limit or login error stops the run, and the same command picks it up again.

**This can get expensive.** Our whole experiment came to about $54 of Jev and about $797 of Claude at API prices, including runs we had to redo.

## Watch a search

![A replay of version 2 answering a question: it lights up the records it keeps, then gives the right answer, 15 days](images/replay.webp)

A replay of a real saved run, not live speed. To open the page yourself:

```
python3 -m jevwalk.viz --bench lme --size S
```

Then go to `http://localhost:8765`. It draws the log as a graph and replays any saved run. It needs the datasets.

## Methods

| ID | What it does |
|---|---|
| W70, W90 | The original walk. Jev picks a start, judges records, moves to neighbours and stops at 0.7 or 0.9 on "enough" |
| WS70 | The walk, with search choosing the starting points |
| K8, H8 | Keyword search, or keyword plus embedding search, top 8 |
| KJ, HJ | The same searches, then Jev keeps the best 8 |
| GX | "Version 1, improved": search proposes, Jev judges, neighbours are added |
| GS | GX judging whole sessions, work logs only |
| V2 | Version 2: wider search, three small questions per record, channels run by the same team |
| JS | Jev reads every record |
| AG | Agent with read-only file search |
| AS | Agent with a keyword search tool |
| AH | The file-search agent, started from version 2's list |
| NC, OR, FC | No context, perfect context, whole log in the prompt |

## What's where

```
jevwalk/    the code: walk.py (original walk), methods.py (search methods), v2.py, agents.py, run.py, report.py
scripts/    charts, cost per right answer and intervals
results/    saved rows, question splits and tables
topics/     the topic list used to build each graph
viz/        the page
```

## Licence and credits

Our code is under the [MIT licence](LICENSE). The benchmark material keeps its own terms:

- **LongMemEval** ([paper](https://arxiv.org/abs/2410.10813), [code](https://github.com/xiaowu0162/LongMemEval)), MIT licence.
- **HERB** by Salesforce ([paper](https://arxiv.org/abs/2506.23139), [data](https://huggingface.co/datasets/Salesforce/HERB)), CC BY-NC 4.0. The `herb_*` files in `results/rows/` quote and build on HERB, so the same non-commercial terms apply to them.
- `viz/d3.v7.min.js` is [D3](https://d3js.org), ISC licence.
