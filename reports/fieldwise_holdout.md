# Field-level evidence recovery on the holdout

Five policies replayed the same 60 synthetic conversations and 108 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.1-flash-lite covering 102 eligible histories in 124 recorded attempts, including 22 retries. See the [paired predictions](fieldwise_holdout.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 190/548 | 15 | 253 | 1 | 2 |
| Gemini | 70/548 | 1 | 359 | 0 | 0 |
| Phase 20 hybrid | 486/548 | 58 | 0 | 2 | 1 |
| Phase 21 hybrid | 428/548 | 0 | 0 | 2 | 1 |
| Phase 22 hybrid | 440/548 | 62 | 50 | 2 | 1 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 15 |
| Gemini | 0 | 0 | 33 |
| Phase 20 hybrid | 0 | 0 | 21 |
| Phase 21 hybrid | 0 | 0 | 21 |
| Phase 22 hybrid | 0 | 0 | 25 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini | Phase 20 hybrid | Phase 21 hybrid | Phase 22 hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 16/60 (26.7%) | 16/60 (26.7%) | 23/60 (38.3%) | 23/60 (38.3%) | 20/60 (33.3%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 1/15 (6.7%) | 1/15 (6.7%) | 0/15 (0.0%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 36 | 51 | 46 | 46 | 49 |
| Recovered after review | 0/13 (0.0%) | 0/29 (0.0%) | 0/20 (0.0%) | 0/20 (0.0%) | 0/21 (0.0%) |
| Financial fields | 79/264 (29.9%) | 33/264 (12.5%) | 235/264 (89.0%) | 200/264 (75.8%) | 213/264 (80.7%) |
| Exact installment and cadence | 17/51 (33.3%) | 6/51 (11.8%) | 48/51 (94.1%) | 35/51 (68.6%) | 46/51 (90.2%) |
| Useful questions | 4/28 (14.3%) | 3/9 (33.3%) | 13/18 (72.2%) | 13/18 (72.2%) | 8/14 (57.1%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 102 | 84 | 85 | 85 |
| Grounded model turns | 0 | 0 | 17 | 17 | 17 |
| Parsed replies | 0 | 102 | 84 | 85 | 85 |
| Rejected replies | 0 | 87 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 67 | 68 | 68 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 78743 | 64966 | 65708 | 65708 |
| Correct on Phase 21 initial reviews | 2/20 (10.0%) | 0/20 (0.0%) | 0/20 (0.0%) | 0/20 (0.0%) | 0/20 (0.0%) |
| Required reviews retained | 5/9 (55.6%) | 8/9 (88.9%) | 9/9 (100.0%) | 9/9 (100.0%) | 9/9 (100.0%) |
| Reviews avoided with correct action | 4 | 1 | 0 | 0 | 0 |
| Reviews avoided with incorrect action | 10 | 1 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 4 | 7 | 0 | 0 | 3 |
| Clarification prompts | 0 | 0 | 1 | 1 | 1 |
| Model calls before retries | 0 | 102 | 84 | 85 | 85 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/1 (0.0%) | 0/1 (0.0%) | 0/1 (0.0%) |
| Correct action in Egyptian Arabic | 6/20 (30.0%) | 5/20 (25.0%) | 9/20 (45.0%) | 9/20 (45.0%) | 7/20 (35.0%) |
| Correct action in English | 5/20 (25.0%) | 6/20 (30.0%) | 7/20 (35.0%) | 7/20 (35.0%) | 6/20 (30.0%) |
| Correct action in Mixed | 5/20 (25.0%) | 5/20 (25.0%) | 7/20 (35.0%) | 7/20 (35.0%) | 7/20 (35.0%) |
| district | 50/96 (52.1%), 1 extra | 14/96 (14.6%), 0 extra | 90/96 (93.8%), 1 extra | 89/96 (92.7%), 1 extra | 74/96 (77.1%), 1 extra |
| bedrooms | 37/90 (41.1%), 0 extra | 15/90 (16.7%), 0 extra | 87/90 (96.7%), 0 extra | 82/90 (91.1%), 0 extra | 83/90 (92.2%), 0 extra |
| price_max | 17/87 (19.5%), 0 extra | 10/87 (11.5%), 0 extra | 70/87 (80.5%), 0 extra | 67/87 (77.0%), 0 extra | 66/87 (75.9%), 0 extra |
| down_max | 28/75 (37.3%), 0 extra | 11/75 (14.7%), 0 extra | 69/75 (92.0%), 0 extra | 63/75 (84.0%), 0 extra | 55/75 (73.3%), 0 extra |
| installment_max | 17/51 (33.3%), 0 extra | 6/51 (11.8%), 0 extra | 48/51 (94.1%), 0 extra | 35/51 (68.6%), 0 extra | 46/51 (90.2%), 0 extra |
| cadence | 17/51 (33.3%), 0 extra | 6/51 (11.8%), 0 extra | 48/51 (94.1%), 0 extra | 35/51 (68.6%), 0 extra | 46/51 (90.2%), 0 extra |
| handover_by | 14/60 (23.3%), 0 extra | 6/60 (10.0%), 0 extra | 51/60 (85.0%), 0 extra | 42/60 (70.0%), 0 extra | 49/60 (81.7%), 0 extra |
| wants_visit | 10/38 (26.3%), 1 extra | 2/38 (5.3%), 0 extra | 23/38 (60.5%), 0 extra | 15/38 (39.5%), 0 extra | 21/38 (55.3%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
