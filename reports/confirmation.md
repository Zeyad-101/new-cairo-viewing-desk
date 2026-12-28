# Recognizing buyers who qualify for a viewing

Five policies replayed the same 24 synthetic conversations and 45 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.1-flash-lite covering 42 eligible histories in 51 recorded attempts, including 9 retries. See the [paired predictions](confirmation.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 102/264 | 2 | 138 | 0 | 0 |
| Gemini | 28/264 | 0 | 210 | 0 | 0 |
| Phase 20 hybrid | 239/264 | 4 | 3 | 0 | 0 |
| Phase 21 hybrid | 238/264 | 0 | 0 | 0 | 0 |
| Revised fieldwise hybrid | 225/264 | 12 | 25 | 0 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 6 |
| Gemini | 0 | 0 | 13 |
| Phase 20 hybrid | 0 | 0 | 3 |
| Phase 21 hybrid | 0 | 0 | 3 |
| Revised fieldwise hybrid | 0 | 0 | 5 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini | Phase 20 hybrid | Phase 21 hybrid | Revised fieldwise hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 8/24 (33.3%) | 6/24 (25.0%) | 13/24 (54.2%) | 13/24 (54.2%) | 10/24 (41.7%) |
| Ready recall | 1/9 (11.1%) | 0/9 (0.0%) | 4/9 (44.4%) | 4/9 (44.4%) | 3/9 (33.3%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) |
| Final reviews | 16 | 21 | 13 | 13 | 16 |
| Recovered after review | 0/6 (0.0%) | 0/11 (0.0%) | 0/3 (0.0%) | 0/3 (0.0%) | 0/3 (0.0%) |
| Financial fields | 44/124 (35.5%) | 12/124 (9.7%) | 107/124 (86.3%) | 108/124 (87.1%) | 97/124 (78.2%) |
| Exact installment and cadence | 10/28 (35.7%) | 2/28 (7.1%) | 23/28 (82.1%) | 24/28 (85.7%) | 24/28 (85.7%) |
| Useful questions | 3/12 (25.0%) | 0/4 (0.0%) | 9/14 (64.3%) | 9/14 (64.3%) | 6/13 (46.2%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 42 | 33 | 32 | 32 |
| Grounded model turns | 0 | 0 | 17 | 16 | 17 |
| Parsed replies | 0 | 42 | 33 | 32 | 32 |
| Rejected replies | 0 | 36 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 16 | 16 | 15 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 33221 | 26082 | 25320 | 25320 |
| Correct on Phase 21 initial reviews | 0/3 (0.0%) | 0/3 (0.0%) | 0/3 (0.0%) | 0/3 (0.0%) | 0/3 (0.0%) |
| Required reviews retained | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) |
| Reviews avoided with correct action | 1 | 0 | 0 | 0 | 0 |
| Reviews avoided with incorrect action | 1 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 5 | 8 | 0 | 0 | 3 |
| Clarification prompts | 0 | 0 | 2 | 2 | 2 |
| Model calls before retries | 0 | 42 | 33 | 32 | 32 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/1 (0.0%) | 0/1 (0.0%) | 0/1 (0.0%) |
| Correct action in Egyptian Arabic | 3/8 (37.5%) | 2/8 (25.0%) | 3/8 (37.5%) | 3/8 (37.5%) | 2/8 (25.0%) |
| Correct action in English | 3/8 (37.5%) | 2/8 (25.0%) | 3/8 (37.5%) | 3/8 (37.5%) | 3/8 (37.5%) |
| Correct action in Mixed | 2/8 (25.0%) | 2/8 (25.0%) | 7/8 (87.5%) | 7/8 (87.5%) | 5/8 (62.5%) |
| district | 24/43 (55.8%), 0 extra | 6/43 (14.0%), 0 extra | 43/43 (100.0%), 0 extra | 43/43 (100.0%), 0 extra | 40/43 (93.0%), 0 extra |
| bedrooms | 16/40 (40.0%), 0 extra | 4/40 (10.0%), 0 extra | 40/40 (100.0%), 0 extra | 40/40 (100.0%), 0 extra | 37/40 (92.5%), 0 extra |
| price_max | 11/36 (30.6%), 0 extra | 4/36 (11.1%), 0 extra | 34/36 (94.4%), 0 extra | 34/36 (94.4%), 0 extra | 25/36 (69.4%), 0 extra |
| down_max | 13/32 (40.6%), 0 extra | 4/32 (12.5%), 0 extra | 27/32 (84.4%), 0 extra | 26/32 (81.2%), 0 extra | 24/32 (75.0%), 0 extra |
| installment_max | 10/28 (35.7%), 0 extra | 2/28 (7.1%), 0 extra | 23/28 (82.1%), 0 extra | 24/28 (85.7%), 0 extra | 24/28 (85.7%), 0 extra |
| cadence | 10/28 (35.7%), 0 extra | 2/28 (7.1%), 0 extra | 23/28 (82.1%), 0 extra | 24/28 (85.7%), 0 extra | 24/28 (85.7%), 0 extra |
| handover_by | 10/32 (31.2%), 0 extra | 6/32 (18.8%), 0 extra | 30/32 (93.8%), 0 extra | 30/32 (93.8%), 0 extra | 31/32 (96.9%), 0 extra |
| wants_visit | 8/25 (32.0%), 0 extra | 0/25 (0.0%), 0 extra | 19/25 (76.0%), 0 extra | 17/25 (68.0%), 0 extra | 20/25 (80.0%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
