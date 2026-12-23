# Results, fresh split

All numbers are measured from the saved rows. Claude dollars are the API-price figure the CLI reports; the calls ran on a plan. Jev dollars are tokens at the standard price, counting cached answers as if fresh.

## Per method

### herb / log A

| Method | n | Correct | Partial | Wrong | Correct, answerable | Correct, no-answer | Evidence sessions found | Said 'enough' | Right when 'enough' | Jev $/q | Claude tokens/q | Claude $/q | Seconds/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HJ | 200 | 39% | 18% | 44% | 10% | 97% | 15% |  |  | 0.00037 | 2,864 | 0.0145 | 17.4 |
| GX | 200 | 45% | 16% | 38% | 19% | 97% | 20% | 22% | 36% | 0.00084 | 3,985 | 0.0175 | 23.5 |
| V2 | 200 | 55% | 18% | 28% | 38% | 89% | 47% | 23% | 59% | 0.00547 | 32,446 | 0.1356 | 51.3 |
| AH | 100 | 67% | 15% | 18% | 57% | 88% | 5% | 24% | 71% | 0.00566 | 83,024 | 0.1168 | 36.5 |
| AG | 100 | 69% | 15% | 16% | 58% | 91% | 12% |  |  | 0.00000 | 100,333 | 0.1326 | 37.7 |

Stop reasons: GX: {'not_enough': 155, 'enough': 45}

### herb / log B

| Method | n | Correct | Partial | Wrong | Correct, answerable | Correct, no-answer | Evidence sessions found | Said 'enough' | Right when 'enough' | Jev $/q | Claude tokens/q | Claude $/q | Seconds/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HJ | 200 | 37% | 14% | 49% | 8% | 95% | 12% |  |  | 0.00037 | 2,463 | 0.0126 | 16.8 |
| JS | 100 | 51% | 10% | 39% | 28% | 97% | 28% |  |  | 0.29947 | 9,857 | 0.0443 | 455.9 |
| GX | 200 | 39% | 12% | 48% | 11% | 95% | 15% | 22% | 40% | 0.00084 | 3,603 | 0.0159 | 9.5 |
| V2 | 200 | 52% | 16% | 32% | 33% | 91% | 42% | 24% | 51% | 0.00803 | 31,557 | 0.1271 | 59.8 |
| AH | 100 | 67% | 13% | 20% | 57% | 88% | 7% | 24% | 71% | 0.00833 | 138,922 | 0.1582 | 146.8 |
| AG | 100 | 74% | 10% | 16% | 66% | 91% | 7% |  |  | 0.00000 | 162,280 | 0.1829 | 159.8 |

Stop reasons: GX: {'not_enough': 155, 'enough': 45}

### lme / log M

| Method | n | Correct | Partial | Wrong | Correct, answerable | Correct, no-answer | Evidence sessions found | Said 'enough' | Right when 'enough' | Jev $/q | Claude tokens/q | Claude $/q | Seconds/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HJ | 100 | 68% | 6% | 26% | 66% | 100% | 65% |  |  | 0.00101 | 3,447 | 0.0152 | 5.1 |
| GX | 100 | 70% | 5% | 25% | 68% | 100% | 65% | 49% | 90% | 0.00121 | 3,567 | 0.0046 | 5.2 |
| V2 | 100 | 78% | 5% | 17% | 77% | 100% | 85% | 63% | 94% | 0.00125 | 9,081 | 0.0384 | 6.0 |
| AH | 100 | 89% | 3% | 8% | 88% | 100% | 30% | 63% | 95% | 0.00125 | 24,960 | 0.0403 | 26.6 |
| AG | 100 | 90% | 3% | 7% | 89% | 100% | 44% |  |  | 0.00000 | 28,381 | 0.0421 | 26.5 |

Stop reasons: GX: {'enough': 49, 'not_enough': 51}

### lme / log S

| Method | n | Correct | Partial | Wrong | Correct, answerable | Correct, no-answer | Evidence sessions found | Said 'enough' | Right when 'enough' | Jev $/q | Claude tokens/q | Claude $/q | Seconds/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HJ | 200 | 79% | 2% | 18% | 78% | 100% | 78% |  |  | 0.00101 | 3,637 | 0.0159 | 16.6 |
| GX | 200 | 80% | 2% | 18% | 78% | 100% | 78% | 56% | 96% | 0.00116 | 3,679 | 0.0042 | 12.2 |
| V2 | 200 | 84% | 1% | 14% | 84% | 100% | 89% | 66% | 95% | 0.00120 | 7,503 | 0.0316 | 12.6 |
| AH | 100 | 88% | 2% | 10% | 87% | 100% | 39% | 61% | 98% | 0.00120 | 19,724 | 0.0334 | 38.2 |
| AG | 100 | 90% | 2% | 8% | 89% | 100% | 45% |  |  | 0.00000 | 22,252 | 0.0336 | 12.6 |

Stop reasons: GX: {'enough': 113, 'not_enough': 87}

## Paired comparisons (exact McNemar, correct vs not)

| Log | A | B | A right, B wrong | B right, A wrong | p |
|---|---|---|---|---|---|
| herb A | GX | HJ | 15 | 3 | 0.008 |
| herb A | GX | AG | 4 | 22 | 0.001 |
| herb A | HJ | AG | 4 | 32 | 0.000 |
| herb A | V2 | GX | 33 | 13 | 0.005 |
| herb A | V2 | HJ | 41 | 9 | 0.000 |
| herb A | V2 | AG | 2 | 12 | 0.013 |
| herb A | AH | AG | 1 | 3 | 0.625 |
| herb B | GX | HJ | 7 | 3 | 0.344 |
| herb B | GX | JS | 2 | 9 | 0.065 |
| herb B | GX | AG | 4 | 34 | 0.000 |
| herb B | HJ | AG | 3 | 36 | 0.000 |
| herb B | V2 | GX | 35 | 9 | 0.000 |
| herb B | V2 | HJ | 36 | 6 | 0.000 |
| herb B | V2 | AG | 2 | 19 | 0.000 |
| herb B | AH | AG | 1 | 8 | 0.039 |
| lme M | GX | HJ | 3 | 1 | 0.625 |
| lme M | GX | AG | 0 | 20 | 0.000 |
| lme M | HJ | AG | 1 | 23 | 0.000 |
| lme M | V2 | GX | 10 | 2 | 0.039 |
| lme M | V2 | HJ | 12 | 2 | 0.013 |
| lme M | V2 | AG | 1 | 13 | 0.002 |
| lme M | AH | AG | 1 | 2 | 1.000 |
| lme S | GX | HJ | 3 | 2 | 1.000 |
| lme S | GX | AG | 0 | 10 | 0.002 |
| lme S | HJ | AG | 0 | 11 | 0.001 |
| lme S | V2 | GX | 13 | 3 | 0.021 |
| lme S | V2 | HJ | 14 | 3 | 0.013 |
| lme S | V2 | AG | 2 | 7 | 0.180 |
| lme S | AH | AG | 1 | 3 | 0.625 |

## Cheap-first against the grep agent

| Log | Cheap method | n | Cheap-first correct | Agent correct | Used cheap answer | Tokens vs agent | $ vs agent |
|---|---|---|---|---|---|---|---|
| herb A | GX | 100 | 63% | 69% | 27% | 82% | 92% |
| herb A | V2 | 100 | 64% | 69% | 24% | 112% | 188% |
| herb B | GX | 100 | 70% | 74% | 17% | 89% | 95% |
| herb B | V2 | 100 | 67% | 74% | 24% | 97% | 151% |
| lme M | GX | 100 | 88% | 90% | 49% | 72% | 73% |
| lme M | V2 | 100 | 89% | 90% | 63% | 78% | 140% |
| lme S | GX | 100 | 89% | 90% | 51% | 72% | 73% |
| lme S | V2 | 100 | 87% | 90% | 61% | 81% | 146% |

## Bars (METHOD.md, pass marks)

B1: cheap-first at most 5 points below the grep agent, both logs. B2: at most 50% of its tokens and dollars, large log. B3: right at least 85% of the time when it says enough, both logs. B4: evidence found drops at most 6 points, Jev cost rises at most 1.5x.

| Benchmark | Method | B1 gap small / large | B1 | B2 tokens / $ large | B2 | B3 small / large | B3 | B4 evidence small / large, Jev cost | B4 |
|---|---|---|---|---|---|---|---|---|---|
| lme | GX | -1 / -2 | pass | 72% / 73% | MISS | 108 of 113 / 44 of 49 | pass | 79% / 67%, 1.04x (n=100) | MISS |
| lme | V2 | -3 / -1 | pass | 78% / 140% | MISS | 126 of 133 / 59 of 63 | pass | 94% / 84%, 1.05x (n=100) | MISS |
| herb | GX | -6 / -4 | MISS | 89% / 95% | MISS | 16 of 45 / 18 of 45 | MISS | 9% / 7%, 1.00x (n=200) | pass |
| herb | V2 | -5 / -7 | MISS | 97% / 151% | MISS | 27 of 46 / 24 of 47 | MISS | 62% / 55%, 1.47x (n=200) | MISS |

## Correct by question type


### herb / log A

| Type | HJ | GX | V2 | AH | AG |
|---|---|---|---|---|---|
| company | 3/21 | 4/21 | 7/21 | 9/11 | 10/11 |
| content | 5/39 | 7/39 | 12/39 | 8/19 | 8/19 |
| person | 1/43 | 7/43 | 15/43 | 11/22 | 11/22 |
| pr | 3/28 | 6/28 | 14/28 | 9/14 | 9/14 |
| unanswerable | 64/66 | 64/66 | 59/66 | 29/33 | 30/33 |
| url | 2/3 | 2/3 | 3/3 | 1/1 | 1/1 |

### herb / log B

| Type | HJ | JS | GX | V2 | AH | AG |
|---|---|---|---|---|---|---|
| company | 3/21 | 3/11 | 3/21 | 6/21 | 9/11 | 10/11 |
| content | 1/39 | 3/19 | 2/39 | 8/39 | 7/19 | 9/19 |
| person | 2/43 | 4/22 | 3/43 | 13/43 | 13/22 | 12/22 |
| pr | 3/28 | 8/14 | 5/28 | 15/28 | 8/14 | 12/14 |
| unanswerable | 63/66 | 32/33 | 63/66 | 60/66 | 29/33 | 30/33 |
| url | 2/3 | 1/1 | 2/3 | 2/3 | 1/1 | 1/1 |

### lme / log M

| Type | HJ | GX | V2 | AH | AG |
|---|---|---|---|---|---|
| knowledge-update | 13/15 | 13/15 | 13/15 | 14/15 | 14/15 |
| multi-session | 15/28 | 15/28 | 18/28 | 25/28 | 26/28 |
| single-session-assistant | 10/11 | 10/11 | 11/11 | 10/11 | 10/11 |
| single-session-preference | 2/6 | 2/6 | 4/6 | 5/6 | 5/6 |
| single-session-user | 13/14 | 13/14 | 14/14 | 14/14 | 14/14 |
| temporal-reasoning | 15/26 | 17/26 | 18/26 | 21/26 | 21/26 |

### lme / log S

| Type | HJ | GX | V2 | AH | AG |
|---|---|---|---|---|---|
| knowledge-update | 30/31 | 30/31 | 30/31 | 14/15 | 14/15 |
| multi-session | 40/54 | 42/54 | 46/54 | 27/28 | 28/28 |
| single-session-assistant | 22/22 | 22/22 | 21/22 | 10/11 | 11/11 |
| single-session-preference | 9/12 | 8/12 | 10/12 | 5/6 | 4/6 |
| single-session-user | 27/28 | 26/28 | 28/28 | 13/14 | 14/14 |
| temporal-reasoning | 30/53 | 31/53 | 34/53 | 19/26 | 19/26 |
