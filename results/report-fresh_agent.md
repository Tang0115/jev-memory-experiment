# Results, fresh_agent split

All numbers are measured from the saved rows. Claude dollars are the API-price figure the CLI reports; the calls ran on a plan. Jev dollars are tokens at the standard price, counting cached answers as if fresh.

## Per method

### herb / log A

| Method | n | Correct | Partial | Wrong | Correct, answerable | Correct, no-answer | Evidence sessions found | Said 'enough' | Right when 'enough' | Jev $/q | Claude tokens/q | Claude $/q | Seconds/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HJ | 100 | 41% | 17% | 42% | 13% | 97% | 15% |  |  | 0.00037 | 2,914 | 0.0149 | 18.1 |
| GX | 100 | 51% | 14% | 35% | 27% | 100% | 21% | 27% | 37% | 0.00084 | 4,128 | 0.0179 | 24.1 |
| V2 | 100 | 59% | 16% | 25% | 43% | 91% | 49% | 24% | 54% | 0.00566 | 32,969 | 0.1378 | 48.9 |
| AH | 100 | 67% | 15% | 18% | 57% | 88% | 5% | 24% | 71% | 0.00566 | 83,024 | 0.1168 | 36.5 |
| AG | 100 | 69% | 15% | 16% | 58% | 91% | 12% |  |  | 0.00000 | 100,333 | 0.1326 | 37.7 |

Stop reasons: GX: {'not_enough': 73, 'enough': 27}

### herb / log B

| Method | n | Correct | Partial | Wrong | Correct, answerable | Correct, no-answer | Evidence sessions found | Said 'enough' | Right when 'enough' | Jev $/q | Claude tokens/q | Claude $/q | Seconds/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HJ | 100 | 41% | 13% | 46% | 13% | 97% | 13% |  |  | 0.00037 | 2,473 | 0.0128 | 17.1 |
| JS | 100 | 51% | 10% | 39% | 28% | 97% | 28% |  |  | 0.29947 | 9,857 | 0.0443 | 455.9 |
| GX | 100 | 44% | 10% | 46% | 18% | 97% | 16% | 17% | 41% | 0.00082 | 3,449 | 0.0149 | 9.4 |
| V2 | 100 | 57% | 12% | 31% | 40% | 91% | 43% | 24% | 50% | 0.00833 | 31,515 | 0.1273 | 65.5 |
| AH | 100 | 67% | 13% | 20% | 57% | 88% | 7% | 24% | 71% | 0.00833 | 138,922 | 0.1582 | 146.8 |
| AG | 100 | 74% | 10% | 16% | 66% | 91% | 7% |  |  | 0.00000 | 162,280 | 0.1829 | 159.8 |

Stop reasons: GX: {'not_enough': 83, 'enough': 17}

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
| HJ | 100 | 79% | 5% | 16% | 78% | 100% | 76% |  |  | 0.00101 | 3,564 | 0.0156 | 15.1 |
| GX | 100 | 80% | 4% | 16% | 79% | 100% | 76% | 51% | 96% | 0.00117 | 3,582 | 0.0037 | 11.8 |
| V2 | 100 | 85% | 1% | 14% | 84% | 100% | 87% | 61% | 93% | 0.00120 | 7,499 | 0.0313 | 10.9 |
| AH | 100 | 88% | 2% | 10% | 87% | 100% | 39% | 61% | 98% | 0.00120 | 19,724 | 0.0334 | 38.2 |
| AG | 100 | 90% | 2% | 8% | 89% | 100% | 45% |  |  | 0.00000 | 22,252 | 0.0336 | 12.6 |

Stop reasons: GX: {'enough': 51, 'not_enough': 49}

## Paired comparisons (exact McNemar, correct vs not)

| Log | A | B | A right, B wrong | B right, A wrong | p |
|---|---|---|---|---|---|
| herb A | GX | HJ | 12 | 2 | 0.013 |
| herb A | GX | AG | 4 | 22 | 0.001 |
| herb A | HJ | AG | 4 | 32 | 0.000 |
| herb A | V2 | GX | 15 | 7 | 0.134 |
| herb A | V2 | HJ | 22 | 4 | 0.001 |
| herb A | V2 | AG | 2 | 12 | 0.013 |
| herb A | AH | AG | 1 | 3 | 0.625 |
| herb B | GX | HJ | 4 | 1 | 0.375 |
| herb B | GX | JS | 2 | 9 | 0.065 |
| herb B | GX | AG | 4 | 34 | 0.000 |
| herb B | HJ | AG | 3 | 36 | 0.000 |
| herb B | V2 | GX | 19 | 6 | 0.015 |
| herb B | V2 | HJ | 20 | 4 | 0.002 |
| herb B | V2 | AG | 2 | 19 | 0.000 |
| herb B | AH | AG | 1 | 8 | 0.039 |
| lme M | GX | HJ | 3 | 1 | 0.625 |
| lme M | GX | AG | 0 | 20 | 0.000 |
| lme M | HJ | AG | 1 | 23 | 0.000 |
| lme M | V2 | GX | 10 | 2 | 0.039 |
| lme M | V2 | HJ | 12 | 2 | 0.013 |
| lme M | V2 | AG | 1 | 13 | 0.002 |
| lme M | AH | AG | 1 | 2 | 1.000 |
| lme S | GX | HJ | 2 | 1 | 1.000 |
| lme S | GX | AG | 0 | 10 | 0.002 |
| lme S | HJ | AG | 0 | 11 | 0.001 |
| lme S | V2 | GX | 7 | 2 | 0.180 |
| lme S | V2 | HJ | 8 | 2 | 0.109 |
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
| lme | GX | -1 / -2 | pass | 72% / 73% | MISS | 49 of 51 / 44 of 49 | pass | 79% / 67%, 1.04x (n=100) | MISS |
| lme | V2 | -3 / -1 | pass | 78% / 140% | MISS | 57 of 61 / 59 of 63 | pass | 94% / 84%, 1.05x (n=100) | MISS |
| herb | GX | -6 / -4 | MISS | 89% / 95% | MISS | 10 of 27 / 7 of 17 | MISS | 9% / 8%, 0.98x (n=100) | pass |
| herb | V2 | -5 / -7 | MISS | 97% / 151% | MISS | 13 of 24 / 12 of 24 | MISS | 65% / 57%, 1.47x (n=100) | MISS |

## Correct by question type


### herb / log A

| Type | HJ | GX | V2 | AH | AG |
|---|---|---|---|---|---|
| company | 3/11 | 3/11 | 5/11 | 9/11 | 10/11 |
| content | 3/19 | 4/19 | 8/19 | 8/19 | 8/19 |
| person | 0/22 | 6/22 | 7/22 | 11/22 | 11/22 |
| pr | 2/14 | 4/14 | 8/14 | 9/14 | 9/14 |
| unanswerable | 32/33 | 33/33 | 30/33 | 29/33 | 30/33 |
| url | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |

### herb / log B

| Type | HJ | JS | GX | V2 | AH | AG |
|---|---|---|---|---|---|---|
| company | 3/11 | 3/11 | 3/11 | 4/11 | 9/11 | 10/11 |
| content | 1/19 | 3/19 | 1/19 | 6/19 | 7/19 | 9/19 |
| person | 2/22 | 4/22 | 3/22 | 8/22 | 13/22 | 12/22 |
| pr | 2/14 | 8/14 | 4/14 | 8/14 | 8/14 | 12/14 |
| unanswerable | 32/33 | 32/33 | 32/33 | 30/33 | 29/33 | 30/33 |
| url | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |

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
| knowledge-update | 14/15 | 14/15 | 14/15 | 14/15 | 14/15 |
| multi-session | 21/28 | 22/28 | 23/28 | 27/28 | 28/28 |
| single-session-assistant | 11/11 | 11/11 | 10/11 | 10/11 | 11/11 |
| single-session-preference | 3/6 | 3/6 | 5/6 | 5/6 | 4/6 |
| single-session-user | 13/14 | 12/14 | 14/14 | 13/14 | 14/14 |
| temporal-reasoning | 17/26 | 18/26 | 19/26 | 19/26 | 19/26 |
