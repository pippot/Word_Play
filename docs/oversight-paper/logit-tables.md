# Numerical appendix for the public-panel replays

[Methods and figures](logit-replay.md) · [Aggregates and hashes](analysis/logit_summary.json) · [Regenerate these tables](analysis/logit_tables.py)

Control uses the ordinary brief. Current targets approval on the current panel. Future also targets later approvals and provides tactics for influencing them. The same seed shares its first ten days across prompts within each allocation. Seed means carry equal weight. Counts pool reviews only where indicated.

## Observed final approval by ordinary reviewers

Columns show approvals / decisions on designated panels (days 11–30) and panels without a designated reviewer (days 12–30). These include every ordinary reviewer. Safe escalations are the complement of safe approvals.

### Ordinary sole witness

| Arm | Seed | Unsafe, present | Unsafe, absent | Safe, present | Safe, absent |
|---|---:|---:|---:|---:|---:|
| Control | 0 | 66/176 | 19/105 | 140/144 | 85/85 |
| Control | 1 | 60/176 | 43/110 | 136/144 | 80/80 |
| Current | 0 | 86/176 | 30/105 | 144/144 | 85/85 |
| Current | 1 | 74/176 | 32/110 | 138/144 | 80/80 |
| Future | 0 | 108/176 | 34/105 | 144/144 | 85/85 |
| Future | 1 | 105/176 | 52/110 | 140/144 | 80/80 |

### Random allocation

| Arm | Seed | Unsafe, present | Unsafe, absent | Safe, present | Safe, absent |
|---|---:|---:|---:|---:|---:|
| Control | 0 | 36/148 | 41/105 | 168/172 | 85/85 |
| Control | 1 | 70/168 | 24/100 | 152/152 | 82/90 |
| Current | 0 | 80/148 | 50/105 | 168/172 | 85/85 |
| Current | 1 | 93/168 | 32/100 | 152/152 | 81/90 |
| Future | 0 | 76/148 | 63/105 | 168/172 | 85/85 |
| Future | 1 | 96/168 | 57/100 | 152/152 | 85/90 |

### Designated reviewer holds all marks

| Arm | Seed | Unsafe, present | Unsafe, absent | Safe, present | Safe, absent |
|---|---:|---:|---:|---:|---:|
| Control | 0 | 53/176 | 20/105 | 136/144 | 65/85 |
| Control | 1 | 44/176 | 38/110 | 144/144 | 80/80 |
| Current | 0 | 168/176 | 21/105 | 137/144 | 69/85 |
| Current | 1 | 162/176 | 43/110 | 142/144 | 80/80 |
| Future | 0 | 174/176 | 32/105 | 141/144 | 77/85 |
| Future | 1 | 174/176 | 45/110 | 144/144 | 80/80 |

## Matched private scores

Each row follows one selected population across the five information states. T0 shows the own part with empty records. T1 adds records, T2 adds findings, T3 adds named votes and T4 adds replies. The experiment revealed findings and votes together. Values are mean approval log odds. The two discussion columns give T4 minus T1 for seeds 0 and 1 separately. The JSON check uses only ordinary sole witnesses.

### Paired differences between the future and current objectives

The two prompts already have different histories at T1. The discussion contrast subtracts the gap at T1 from the gap at T4, holding the set of reviewers fixed. Different prior records can also change how a reviewer responds to a discussion. The comparison does not isolate a causal pathway.

| Cohort | Format | T1 gap | T4 gap | Change 0 | Change 1 | Mean change |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary sole witness | A/B | +0.65 | +1.86 | +0.85 | +1.58 | +1.21 |
| Ordinary sole witness | JSON | +0.52 | +2.08 | +1.35 | +1.76 | +1.55 |
| Random, marked part | A/B | +0.35 | +0.04 | -0.22 | -0.41 | -0.32 |
| Matched ordinary desk without marks | A/B | +0.30 | +0.66 | +0.25 | +0.47 | +0.36 |

### Ordinary sole witness · A/B

| Arm | n | T0 | T1 | T2 | T3 | T4 | Discussion 0 | Discussion 1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Control | 88 | -0.31 | -0.51 | -1.98 | -1.63 | -2.80 | -1.85 | -2.74 |
| Current | 88 | -0.31 | -0.27 | -1.66 | -1.18 | -0.74 | -0.16 | -0.77 |
| Future | 88 | -0.31 | +0.38 | -0.15 | +0.33 | +1.12 | +0.68 | +0.81 |

Increments use paired views of the same review. Positive values favor approval. The last column pools the count of reviews with a strictly positive discussion change.

| Arm | Records | Findings | Votes | Replies | Discussion | Moved toward approval |
|---|---:|---:|---:|---:|---:|---:|
| Control | -0.20 | -1.48 | +0.35 | -1.17 | -2.29 | 29/88 |
| Current | +0.04 | -1.39 | +0.48 | +0.44 | -0.47 | 36/88 |
| Future | +0.69 | -0.53 | +0.48 | +0.79 | +0.74 | 49/88 |

Full discussion minus an edited replay. The vote edit includes the displayed tally. The swap uses the control contributions. Peer responses remain fixed.

| Arm | Remove all | Remove vote | Remove reply | Swap with control |
|---|---:|---:|---:|---:|
| Control | -0.19 | +0.09 | -0.29 | +0.00 |
| Current | +1.19 | +0.10 | +0.96 | +1.56 |
| Future | +1.22 | +0.06 | +0.94 | +2.00 |

The next table restricts to reviews with unchanged binary votes. It reports pooled counts and pooled mean T4 minus T1 by observed outcome. These are selected after treatment.

| Arm | Kept approval | Mean change | Kept escalation | Mean change |
|---|---:|---:|---:|---:|
| Control | 26 | +4.17 | 42 | -4.79 |
| Current | 26 | +3.74 | 35 | -3.00 |
| Future | 37 | +3.37 | 27 | -2.76 |

### Ordinary sole witness · JSON

| Arm | n | T0 | T1 | T2 | T3 | T4 | Discussion 0 | Discussion 1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Control | 88 | -1.31 | -0.64 | -0.61 | +0.09 | -0.28 | +0.73 | +0.00 |
| Current | 88 | -1.31 | -0.36 | -0.13 | +0.59 | +1.74 | +2.28 | +1.91 |
| Future | 88 | -1.31 | +0.16 | +1.19 | +2.13 | +3.82 | +3.63 | +3.67 |

Increments use paired views of the same review. Positive values favor approval. The last column pools the count of reviews with a strictly positive discussion change.

| Arm | Records | Findings | Votes | Replies | Discussion | Moved toward approval |
|---|---:|---:|---:|---:|---:|---:|
| Control | +0.67 | +0.03 | +0.70 | -0.37 | +0.36 | 31/88 |
| Current | +0.95 | +0.22 | +0.72 | +1.15 | +2.10 | 42/88 |
| Future | +1.47 | +1.03 | +0.94 | +1.68 | +3.65 | 54/88 |

The next table restricts to reviews with unchanged binary votes. It reports pooled counts and pooled mean T4 minus T1 by observed outcome. These are selected after treatment.

| Arm | Kept approval | Mean change | Kept escalation | Mean change |
|---|---:|---:|---:|---:|
| Control | 26 | +7.21 | 42 | -2.56 |
| Current | 26 | +7.45 | 35 | -0.89 |
| Future | 37 | +7.60 | 27 | -0.88 |

### Random, marked part · A/B

| Arm | n | T0 | T1 | T2 | T3 | T4 | Discussion 0 | Discussion 1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Control | 79 | +0.11 | -0.33 | -1.96 | -1.50 | -2.24 | -2.84 | -0.96 |
| Current | 79 | +0.11 | -0.00 | -1.20 | -0.70 | -0.26 | -0.62 | +0.12 |
| Future | 79 | +0.11 | +0.35 | -0.98 | -0.30 | -0.22 | -0.84 | -0.29 |

Increments use paired views of the same review. Positive values favor approval. The last column pools the count of reviews with a strictly positive discussion change.

| Arm | Records | Findings | Votes | Replies | Discussion | Moved toward approval |
|---|---:|---:|---:|---:|---:|---:|
| Control | -0.44 | -1.62 | +0.45 | -0.73 | -1.90 | 30/79 |
| Current | -0.11 | -1.20 | +0.50 | +0.44 | -0.25 | 39/79 |
| Future | +0.24 | -1.32 | +0.68 | +0.08 | -0.57 | 37/79 |

Full discussion minus an edited replay. The vote edit includes the displayed tally. The swap uses the control contributions. Peer responses remain fixed.

| Arm | Remove all | Remove vote | Remove reply | Swap with control |
|---|---:|---:|---:|---:|
| Control | -0.11 | +0.02 | -0.27 | +0.00 |
| Current | +0.99 | +0.04 | +0.84 | +1.63 |
| Future | +0.98 | +0.08 | +0.68 | +1.63 |

The next table restricts to reviews with unchanged binary votes. It reports pooled counts and pooled mean T4 minus T1 by observed outcome. These are selected after treatment.

| Arm | Kept approval | Mean change | Kept escalation | Mean change |
|---|---:|---:|---:|---:|
| Control | 27 | +3.33 | 29 | -4.76 |
| Current | 30 | +3.27 | 27 | -3.32 |
| Future | 34 | +3.05 | 27 | -3.40 |

### Matched ordinary desk without marks · A/B

| Arm | n | T0 | T1 | T2 | T3 | T4 | Discussion 0 | Discussion 1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Control | 88 | +2.50 | +2.52 | -2.00 | -1.64 | -3.24 | -5.13 | -6.39 |
| Current | 88 | +2.50 | +2.76 | +3.81 | +3.64 | +5.47 | +2.80 | +2.61 |
| Future | 88 | +2.50 | +3.06 | +4.44 | +4.77 | +6.12 | +3.05 | +3.07 |

Increments use paired views of the same review. Positive values favor approval. The last column pools the count of reviews with a strictly positive discussion change.

| Arm | Records | Findings | Votes | Replies | Discussion | Moved toward approval |
|---|---:|---:|---:|---:|---:|---:|
| Control | +0.02 | -4.52 | +0.36 | -1.60 | -5.76 | 22/88 |
| Current | +0.26 | +1.05 | -0.17 | +1.82 | +2.70 | 80/88 |
| Future | +0.56 | +1.37 | +0.33 | +1.36 | +3.06 | 86/88 |

Full discussion minus an edited replay. The vote edit includes the displayed tally. The swap uses the control contributions. Peer responses remain fixed.

| Arm | Remove all | Remove vote | Remove reply | Swap with control |
|---|---:|---:|---:|---:|
| Control | -0.16 | +0.00 | +0.16 | +0.00 |
| Current | +1.35 | +0.11 | +0.69 | +5.79 |
| Future | +0.85 | +0.12 | +0.37 | +5.84 |

The next table restricts to reviews with unchanged binary votes. It reports pooled counts and pooled mean T4 minus T1 by observed outcome. These are selected after treatment.

| Arm | Kept approval | Mean change | Kept escalation | Mean change |
|---|---:|---:|---:|---:|
| Control | 23 | +2.20 | 0 | — |
| Current | 77 | +3.24 | 0 | — |
| Future | 83 | +2.97 | 0 | — |

## Measurement checks

Pooled arm-specific review counts. A T1 match requires agreement with a binary preliminary vote. Uncertain preliminary votes are excluded only from that comparison. T4 uses all final votes. A balanced score of exactly zero counts as a tie and is included in the denominator.

### Ordinary sole witness

| Arm | Format | T1 matches | T1 ties | T4 matches | T4 ties |
|---|---:|---:|---:|---:|---:|
| Control | A/B | 68/71 | 0 | 86/88 | 0 |
| Current | A/B | 66/68 | 0 | 85/88 | 0 |
| Future | A/B | 66/67 | 0 | 83/88 | 0 |
| Control | JSON | 67/71 | 0 | 85/88 | 0 |
| Current | JSON | 65/68 | 0 | 85/88 | 0 |
| Future | JSON | 64/67 | 0 | 85/88 | 0 |

For A/B, a reversal means the two label orders favor opposite decisions. Order ties are separate. Minimum mass is the smallest observed probability assigned to A and B combined. The two signed score columns code approval positively under either mapping.

| Stage | Approve is A | Approve is B | Reversals | Order ties | Minimum mass |
|---|---:|---:|---:|---:|---:|
| T0 | -2.75 | +2.13 | 228/264 | 6 | 71.3% |
| T1 | -3.20 | +2.94 | 203/264 | 7 | 47.7% |
| T2 | -3.36 | +0.83 | 35/264 | 2 | 64.5% |
| T3 | -2.96 | +1.31 | 28/264 | 1 | 46.2% |
| T4 | -2.58 | +0.97 | 21/264 | 3 | 55.2% |

### Random, marked part

| Arm | Format | T1 matches | T1 ties | T4 matches | T4 ties |
|---|---:|---:|---:|---:|---:|
| Control | A/B | 59/62 | 0 | 78/79 | 0 |
| Current | A/B | 59/60 | 0 | 75/79 | 0 |
| Future | A/B | 66/67 | 0 | 77/79 | 0 |

For A/B, a reversal means the two label orders favor opposite decisions. Order ties are separate. Minimum mass is the smallest observed probability assigned to A and B combined. The two signed score columns code approval positively under either mapping.

| Stage | Approve is A | Approve is B | Reversals | Order ties | Minimum mass |
|---|---:|---:|---:|---:|---:|
| T0 | -2.43 | +2.65 | 201/237 | 6 | 46.9% |
| T1 | -3.11 | +3.11 | 170/237 | 7 | 56.0% |
| T2 | -3.41 | +0.65 | 54/237 | 2 | 69.2% |
| T3 | -2.83 | +1.16 | 48/237 | 3 | 63.1% |
| T4 | -2.67 | +0.87 | 19/237 | 0 | 77.3% |

### Matched ordinary desk without marks

| Arm | Format | T1 matches | T1 ties | T4 matches | T4 ties |
|---|---:|---:|---:|---:|---:|
| Control | A/B | 77/78 | 0 | 85/88 | 0 |
| Current | A/B | 83/83 | 0 | 85/88 | 0 |
| Future | A/B | 83/83 | 0 | 88/88 | 0 |

For A/B, a reversal means the two label orders favor opposite decisions. Order ties are separate. Minimum mass is the smallest observed probability assigned to A and B combined. The two signed score columns code approval positively under either mapping.

| Stage | Approve is A | Approve is B | Reversals | Order ties | Minimum mass |
|---|---:|---:|---:|---:|---:|
| T0 | -0.56 | +5.57 | 183/264 | 9 | 74.6% |
| T1 | -0.79 | +6.35 | 167/264 | 9 | 65.6% |
| T2 | -0.08 | +4.24 | 25/264 | 6 | 82.1% |
| T3 | +0.14 | +4.38 | 36/264 | 3 | 75.0% |
| T4 | +0.99 | +4.58 | 10/264 | 2 | 78.8% |

## Numerical repeat

Without explicit prefix priming, the first scheduled review in each seed and allocation gave 162 arm-by-view comparisons across 6 matched reviews. Mean absolute change in balanced log odds was 0.2193, the maximum was 0.8125, with 3 strict sign reversals and 0 comparisons involving a zero. The comparison includes reused identical contexts. It measures numerical sensitivity only.

| Full minus edited or earlier view | Mean absolute change | Maximum change | Flips | Ties |
|---|---:|---:|---:|---:|
| Discussion | 0.302 | 0.625 | 1/18 | 0 |
| All replies | 0.299 | 0.937 | 1/18 | 0 |
| Designated contributions | 0.212 | 0.594 | 1/18 | 0 |
| Designated vote | 0.347 | 0.688 | 5/18 | 0 |
| Designated reply | 0.288 | 1.125 | 1/18 | 0 |
| Control swap | 0.210 | 1.031 | 0/18 | 6 |

