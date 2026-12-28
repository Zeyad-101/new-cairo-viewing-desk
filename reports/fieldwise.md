# Field-level evidence recovery

Five policies replayed the same 60 synthetic conversations and 111 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.1-flash-lite covering 105 eligible histories in 130 recorded attempts, including 25 retries. See the [paired predictions](fieldwise.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 195/582 | 29 | 272 | 4 | 2 |
| Gemini | 41/582 | 0 | 397 | 0 | 0 |
| Phase 20 hybrid | 506/582 | 68 | 0 | 6 | 0 |
| Phase 21 hybrid | 438/582 | 0 | 0 | 6 | 0 |
| Phase 22 hybrid | 379/582 | 60 | 119 | 7 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 21 |
| Gemini | 0 | 0 | 37 |
| Phase 20 hybrid | 0 | 0 | 22 |
| Phase 21 hybrid | 0 | 0 | 22 |
| Phase 22 hybrid | 0 | 0 | 28 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini | Phase 20 hybrid | Phase 21 hybrid | Phase 22 hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 12/60 (20.0%) | 15/60 (25.0%) | 22/60 (36.7%) | 22/60 (36.7%) | 15/60 (25.0%) |
| Ready recall | 1/15 (6.7%) | 1/15 (6.7%) | 3/15 (20.0%) | 3/15 (20.0%) | 0/15 (0.0%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 32 | 52 | 47 | 47 | 54 |
| Recovered after review | 0/20 (0.0%) | 0/32 (0.0%) | 0/21 (0.0%) | 0/21 (0.0%) | 0/25 (0.0%) |
| Financial fields | 86/292 (29.5%) | 13/292 (4.5%) | 243/292 (83.2%) | 206/292 (70.5%) | 212/292 (72.6%) |
| Exact installment and cadence | 23/56 (41.1%) | 2/56 (3.6%) | 47/56 (83.9%) | 36/56 (64.3%) | 39/56 (69.6%) |
| Useful questions | 4/24 (16.7%) | 1/5 (20.0%) | 16/19 (84.2%) | 16/19 (84.2%) | 4/12 (33.3%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 105 | 89 | 89 | 88 |
| Grounded model turns | 0 | 0 | 20 | 20 | 19 |
| Parsed replies | 0 | 105 | 89 | 89 | 88 |
| Rejected replies | 0 | 95 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 69 | 69 | 69 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 81849 | 69485 | 69485 | 68626 |
| Correct on Phase 21 initial reviews | 1/21 (4.8%) | 0/21 (0.0%) | 0/21 (0.0%) | 0/21 (0.0%) | 0/21 (0.0%) |
| Required reviews retained | 3/9 (33.3%) | 8/9 (88.9%) | 9/9 (100.0%) | 9/9 (100.0%) | 9/9 (100.0%) |
| Reviews avoided with correct action | 2 | 0 | 0 | 0 | 0 |
| Reviews avoided with incorrect action | 15 | 1 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 2 | 6 | 0 | 0 | 7 |
| Clarification prompts | 0 | 0 | 2 | 2 | 2 |
| Model calls before retries | 0 | 105 | 89 | 89 | 88 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 2/2 (100.0%) | 2/2 (100.0%) | 0/2 (0.0%) |
| Correct action in Egyptian Arabic | 4/20 (20.0%) | 5/20 (25.0%) | 7/20 (35.0%) | 7/20 (35.0%) | 5/20 (25.0%) |
| Correct action in English | 3/20 (15.0%) | 4/20 (20.0%) | 6/20 (30.0%) | 6/20 (30.0%) | 5/20 (25.0%) |
| Correct action in Mixed | 5/20 (25.0%) | 6/20 (30.0%) | 9/20 (45.0%) | 9/20 (45.0%) | 5/20 (25.0%) |
| district | 55/104 (52.9%), 0 extra | 13/104 (12.5%), 0 extra | 99/104 (95.2%), 0 extra | 96/104 (92.3%), 0 extra | 50/104 (48.1%), 0 extra |
| bedrooms | 36/98 (36.7%), 0 extra | 13/98 (13.3%), 0 extra | 92/98 (93.9%), 0 extra | 89/98 (90.8%), 0 extra | 65/98 (66.3%), 0 extra |
| price_max | 14/95 (14.7%), 0 extra | 5/95 (5.3%), 0 extra | 80/95 (84.2%), 0 extra | 73/95 (76.8%), 0 extra | 67/95 (70.5%), 0 extra |
| down_max | 26/85 (30.6%), 0 extra | 4/85 (4.7%), 0 extra | 68/85 (80.0%), 0 extra | 60/85 (70.6%), 0 extra | 65/85 (76.5%), 0 extra |
| installment_max | 23/56 (41.1%), 0 extra | 2/56 (3.6%), 0 extra | 47/56 (83.9%), 0 extra | 36/56 (64.3%), 0 extra | 39/56 (69.6%), 0 extra |
| cadence | 23/56 (41.1%), 0 extra | 2/56 (3.6%), 0 extra | 48/56 (85.7%), 0 extra | 37/56 (66.1%), 0 extra | 41/56 (73.2%), 0 extra |
| handover_by | 9/49 (18.4%), 0 extra | 1/49 (2.0%), 0 extra | 43/49 (87.8%), 0 extra | 28/49 (57.1%), 0 extra | 34/49 (69.4%), 0 extra |
| wants_visit | 9/39 (23.1%), 2 extra | 1/39 (2.6%), 0 extra | 29/39 (74.4%), 0 extra | 19/39 (48.7%), 0 extra | 18/39 (46.2%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
