# Adaptive routing benchmark

Five policies replayed 60 synthetic conversations with 106 fixed buyer turns. Each prompt ran on the same 100 eligible histories with gemini-3.5-flash-lite. Rules ran offline. Strict Gemini and Phase 17 used the standard prompt. Phase 18 used the semantic prompt. Phase 19 started with the standard prompt and selectively requested a second interpretation. See the [paired predictions](adaptive.json).

| Capture | Attempts | Retries |
|---|---:|---:|
| [standard](../prompts/qualify.txt) | 128 | 28 |
| [semantic](../prompts/semantic.txt) | 127 | 27 |

## Selective routing

Phase 19 requested 100 primary turns and 33 secondary interpretations, using 1 of those fallback results. That amounts to 133 calls before retries. Secondary calls accounted for 30,704 tokens. Phase 19 token totals include both prompts where requested. Capture counts above include all histories, even when a policy handled a turn locally.

## Primary evidence calibration

A success requires at least one verified decision field, agreement with the buyer’s cumulative labels for every proposed value, and coverage of every new or changed label. The forecast applies before fallback and profile merging. It does not estimate the probability of a correct final action.

Across 100 scored turns, the Brier score was 0.0848. Always predicting the smoothed [historical rate](../data/calibration.json) of 67.9% scored 0.1997. Expected calibration error was 0.8%, weighting each band’s absolute forecast gap by its turn count. Lower is better for both metrics.

| Evidence band | Forecast | Observed successes | Observed rate |
|---|---:|---:|---:|
| complete | 99.2% | 55/55 | 100.0% |
| partial | 52.8% | 18/34 | 52.9% |
| empty | 3.1% | 0/11 | 0.0% |

## Qualification results

| Measure | Rules | Gemini | Phase 17 hybrid | Phase 18 hybrid | Phase 19 hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 16/60 (26.7%) | 15/60 (25.0%) | 31/60 (51.7%) | 20/60 (33.3%) | 30/60 (50.0%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 4/15 (26.7%) | 1/15 (6.7%) | 3/15 (20.0%) |
| False ready | 1 | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 39 | 52 | 38 | 49 | 39 |
| Recovered after review | 0/16 (0.0%) | 0/29 (0.0%) | 0/7 (0.0%) | 0/14 (0.0%) | 0/11 (0.0%) |
| Financial fields | 72/255 (28.2%) | 16/255 (6.3%) | 244/255 (95.7%) | 237/255 (92.9%) | 210/255 (82.4%) |
| Exact installment and cadence | 17/51 (33.3%) | 2/51 (3.9%) | 49/51 (96.1%) | 49/51 (96.1%) | 41/51 (80.4%) |
| Useful questions | 2/24 (8.3%) | 0/7 (0.0%) | 21/36 (58.3%) | 13/28 (46.4%) | 16/30 (53.3%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 100 | 100 | 100 | 100 |
| Grounded model turns | 0 | 0 | 55 | 42 | 49 |
| Parsed replies | 0 | 100 | 100 | 100 | 100 |
| Rejected replies | 0 | 85 | 0 | 13 | 13 |
| Incomplete replies | 0 | 0 | 45 | 45 | 38 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 75533 | 75533 | 92566 | 106237 |
| Correct on Phase 17 initial reviews | 0/7 (0.0%) | 0/7 (0.0%) | 0/7 (0.0%) | 0/7 (0.0%) | 0/7 (0.0%) |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Correct action in Egyptian Arabic | 6/20 (30.0%) | 6/20 (30.0%) | 7/20 (35.0%) | 5/20 (25.0%) | 7/20 (35.0%) |
| Correct action in English | 4/20 (20.0%) | 4/20 (20.0%) | 12/20 (60.0%) | 7/20 (35.0%) | 10/20 (50.0%) |
| Correct action in Mixed | 6/20 (30.0%) | 5/20 (25.0%) | 12/20 (60.0%) | 8/20 (40.0%) | 13/20 (65.0%) |
| district | 53/101 (52.5%), 0 extra | 14/101 (13.9%), 0 extra | 98/101 (97.0%), 0 extra | 96/101 (95.0%), 0 extra | 85/101 (84.2%), 0 extra |
| bedrooms | 34/96 (35.4%), 0 extra | 14/96 (14.6%), 0 extra | 93/96 (96.9%), 0 extra | 89/96 (92.7%), 0 extra | 80/96 (83.3%), 0 extra |
| price_max | 16/80 (20.0%), 0 extra | 4/80 (5.0%), 0 extra | 77/80 (96.2%), 0 extra | 74/80 (92.5%), 0 extra | 69/80 (86.2%), 0 extra |
| down_max | 21/71 (29.6%), 0 extra | 7/71 (9.9%), 0 extra | 69/71 (97.2%), 0 extra | 65/71 (91.5%), 0 extra | 59/71 (83.1%), 0 extra |
| installment_max | 18/52 (34.6%), 0 extra | 3/52 (5.8%), 0 extra | 49/52 (94.2%), 0 extra | 49/52 (94.2%), 0 extra | 41/52 (78.8%), 0 extra |
| cadence | 17/52 (32.7%), 0 extra | 2/52 (3.8%), 0 extra | 49/52 (94.2%), 0 extra | 49/52 (94.2%), 0 extra | 41/52 (78.8%), 0 extra |
| handover_by | 10/50 (20.0%), 0 extra | 0/50 (0.0%), 0 extra | 46/50 (92.0%), 0 extra | 40/50 (80.0%), 0 extra | 39/50 (78.0%), 0 extra |
| wants_visit | 10/36 (27.8%), 0 extra | 0/36 (0.0%), 0 extra | 32/36 (88.9%), 0 extra | 30/36 (83.3%), 0 extra | 27/36 (75.0%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 17, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
