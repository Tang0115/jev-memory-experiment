# Results, dev split

All numbers are measured from the saved rows. Claude dollars are the API-price figure the CLI reports; the calls ran on a plan. Jev dollars are tokens at the standard price, counting cached answers as if fresh.

## Per method

### herb / log A

| Method | n | Correct | Partial | Wrong | Correct, answerable | Correct, no-answer | Evidence sessions found | Said 'enough' | Right when 'enough' | Jev $/q | Claude tokens/q | Claude $/q | Seconds/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OR | 60 | 77% | 15% | 8% | 65% | 100% | 100% |  |  | 0.00000 | 9,760 | 0.0340 | 7.1 |
| K8 | 60 | 35% | 22% | 43% | 2% | 100% | 18% |  |  | 0.00000 | 4,321 | 0.0212 | 7.4 |
| H8 | 60 | 38% | 13% | 48% | 8% | 100% | 14% |  |  | 0.00000 | 4,271 | 0.0210 | 7.2 |
| HJ | 60 | 42% | 20% | 38% | 12% | 100% | 18% |  |  | 0.00040 | 3,331 | 0.0136 | 7.4 |
| GS | 60 | 48% | 22% | 30% | 22% | 100% | 20% | 33% | 40% | 0.00157 | 6,856 | 0.0302 | 8.2 |
| V2 | 60 | 62% | 22% | 17% | 42% | 100% | 52% | 30% | 44% | 0.00579 | 33,359 | 0.1389 | 45.2 |
| AH | 60 | 68% | 15% | 17% | 58% | 90% | 4% | 30% | 61% | 0.00579 | 69,733 | 0.1057 | 44.1 |
| AG | 60 | 72% | 18% | 10% | 60% | 95% | 11% |  |  | 0.00000 | 89,885 | 0.1207 | 24.0 |
| GS:max_records=40 | 42 | 38% | 29% | 33% | 13% | 100% | 16% | 31% | 15% | 0.00157 | 5,452 | 0.0150 | 7.1 |
| GX:k=60 | 60 | 45% | 25% | 30% | 18% | 100% | 20% | 38% | 35% | 0.00092 | 4,432 | 0.0082 | 7.8 |
| V2:min=8 | 60 | 58% | 25% | 17% | 38% | 100% | 49% | 28% | 35% | 0.00576 | 26,770 | 0.1126 | 23.5 |
| GX:k=20 | 60 | 45% | 23% | 32% | 18% | 100% | 20% | 38% | 35% | 0.00092 | 4,239 | 0.0092 | 7.7 |
| GX:rounds=0 | 60 | 40% | 22% | 38% | 10% | 100% | 20% | 37% | 41% | 0.00070 | 3,808 | 0.0142 | 7.7 |
| GX:n0=120 | 60 | 45% | 25% | 30% | 18% | 100% | 27% | 37% | 36% | 0.00153 | 5,442 | 0.0251 | 9.3 |
| GX:rounds=2 | 60 | 45% | 22% | 33% | 18% | 100% | 20% | 38% | 35% | 0.00092 | 4,377 | 0.0218 | 8.5 |

### lme / log S

| Method | n | Correct | Partial | Wrong | Correct, answerable | Correct, no-answer | Evidence sessions found | Said 'enough' | Right when 'enough' | Jev $/q | Claude tokens/q | Claude $/q | Seconds/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OR | 60 | 90% | 2% | 8% | 89% | 100% | 87% |  |  | 0.00000 | 9,830 | 0.0409 | 4.9 |
| K8 | 60 | 73% | 3% | 23% | 71% | 100% | 75% |  |  | 0.00000 | 7,764 | 0.0327 | 5.0 |
| HJ | 60 | 83% | 3% | 13% | 82% | 100% | 81% |  |  | 0.00098 | 3,476 | 0.0149 | 4.8 |
| GX | 60 | 83% | 3% | 13% | 82% | 100% | 81% | 50% | 100% | 0.00113 | 3,543 | 0.0043 | 4.8 |
| V2 | 60 | 88% | 2% | 10% | 88% | 100% | 85% | 72% | 98% | 0.00118 | 6,973 | 0.0035 | 16.2 |
| AH | 60 | 90% | 2% | 8% | 89% | 100% | 41% | 72% | 98% | 0.00118 | 18,259 | 0.0307 | 21.8 |
| AG | 60 | 90% | 2% | 8% | 89% | 100% | 52% |  |  | 0.00000 | 19,033 | 0.0280 | 8.9 |
| V2:k=14 | 60 | 88% | 2% | 10% | 88% | 100% | 85% | 50% | 100% | 0.00118 | 6,977 | 0.0296 | 12.5 |

Stop reasons: GX: {'enough': 30, 'not_enough': 30}

## Paired comparisons (exact McNemar, correct vs not)

| Log | A | B | A right, B wrong | B right, A wrong | p |
|---|---|---|---|---|---|
| herb A | HJ | AG | 2 | 20 | 0.000 |
| herb A | HJ | H8 | 2 | 0 | 0.500 |
| herb A | V2 | HJ | 14 | 2 | 0.004 |
| herb A | V2 | AG | 5 | 11 | 0.210 |
| herb A | AH | AG | 1 | 3 | 0.625 |
| lme S | GX | HJ | 0 | 0 | 1.000 |
| lme S | GX | AG | 0 | 4 | 0.125 |
| lme S | HJ | AG | 0 | 4 | 0.125 |
| lme S | V2 | GX | 3 | 0 | 0.250 |
| lme S | V2 | HJ | 3 | 0 | 0.250 |
| lme S | V2 | AG | 0 | 1 | 1.000 |
| lme S | AH | AG | 0 | 0 | 1.000 |

## Cheap-first against the grep agent

| Log | Cheap method | n | Cheap-first correct | Agent correct | Used cheap answer | Tokens vs agent | $ vs agent |
|---|---|---|---|---|---|---|---|
| herb A | V2 | 60 | 65% | 72% | 30% | 103% | 189% |
| lme S | GX | 60 | 90% | 90% | 50% | 72% | 75% |
| lme S | V2 | 60 | 90% | 90% | 72% | 72% | 53% |

## Bars (METHOD.md, pass marks)

B1: cheap-first at most 5 points below the grep agent, both logs. B2: at most 50% of its tokens and dollars, large log. B3: right at least 85% of the time when it says enough, both logs. B4: evidence found drops at most 6 points, Jev cost rises at most 1.5x.

| Benchmark | Method | B1 gap small / large | B1 | B2 tokens / $ large | B2 | B3 small / large | B3 | B4 evidence small / large, Jev cost | B4 |
|---|---|---|---|---|---|---|---|---|---|

## Correct by question type


### herb / log A

| Type | OR | K8 | H8 | HJ | GS | V2 | AH | AG |
|---|---|---|---|---|---|---|---|---|
| company | 4/6 | 1/6 | 2/6 | 4/6 | 4/6 | 3/6 | 4/6 | 4/6 |
| content | 6/12 | 0/12 | 1/12 | 1/12 | 2/12 | 2/12 | 6/12 | 6/12 |
| person | 9/13 | 0/13 | 0/13 | 0/13 | 2/13 | 7/13 | 10/13 | 10/13 |
| pr | 6/8 | 0/8 | 0/8 | 0/8 | 0/8 | 4/8 | 2/8 | 3/8 |
| unanswerable | 20/20 | 20/20 | 20/20 | 20/20 | 20/20 | 20/20 | 18/20 | 19/20 |
| url | 1/1 | 0/1 | 0/1 | 0/1 | 1/1 | 1/1 | 1/1 | 1/1 |

### lme / log S

| Type | OR | K8 | HJ | GX | V2 | AH | AG |
|---|---|---|---|---|---|---|---|
| knowledge-update | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| multi-session | 15/15 | 8/15 | 14/15 | 14/15 | 14/15 | 15/15 | 15/15 |
| single-session-assistant | 7/7 | 7/7 | 7/7 | 7/7 | 7/7 | 7/7 | 7/7 |
| single-session-preference | 2/3 | 2/3 | 1/3 | 1/3 | 2/3 | 2/3 | 2/3 |
| single-session-user | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 |
| temporal-reasoning | 11/16 | 8/16 | 9/16 | 9/16 | 11/16 | 11/16 | 11/16 |
