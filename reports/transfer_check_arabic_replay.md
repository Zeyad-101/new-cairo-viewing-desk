# Recognizing buyers who qualify for a viewing (development replay)

Five policies replayed the same 36 synthetic conversations and 63 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.1-flash-lite covering 60 eligible histories in 68 recorded attempts, including 8 retries. See the [paired predictions](transfer_check_arabic_replay.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 125/387 | 5 | 220 | 1 | 0 |
| Gemini | 8/387 | 0 | 332 | 0 | 0 |
| Phase 20 hybrid | 357/387 | 17 | 0 | 0 | 0 |
| Phase 21 hybrid | 340/387 | 0 | 0 | 0 | 0 |
| Revised fieldwise hybrid | 365/387 | 46 | 21 | 0 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 9 |
| Gemini | 0 | 0 | 22 |
| Phase 20 hybrid | 0 | 0 | 7 |
| Phase 21 hybrid | 0 | 0 | 7 |
| Revised fieldwise hybrid | 1 | 0 | 2 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini | Phase 20 hybrid | Phase 21 hybrid | Revised fieldwise hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 10/36 (27.8%) | 13/36 (36.1%) | 24/36 (66.7%) | 24/36 (66.7%) | 34/36 (94.4%) |
| Ready recall | 0/12 (0.0%) | 0/12 (0.0%) | 2/12 (16.7%) | 2/12 (16.7%) | 11/12 (91.7%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) |
| Final reviews | 21 | 32 | 20 | 20 | 11 |
| Recovered after review | 0/7 (0.0%) | 0/16 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 0/0 (unscored) |
| Financial fields | 48/182 (26.4%) | 4/182 (2.2%) | 165/182 (90.7%) | 152/182 (83.5%) | 176/182 (96.7%) |
| Exact installment and cadence | 9/39 (23.1%) | 1/39 (2.6%) | 36/39 (92.3%) | 31/39 (79.5%) | 38/39 (97.4%) |
| Useful questions | 1/14 (7.1%) | 0/0 (unscored) | 14/19 (73.7%) | 14/19 (73.7%) | 19/23 (82.6%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 60 | 41 | 41 | 40 |
| Grounded model turns | 0 | 0 | 16 | 16 | 29 |
| Parsed replies | 0 | 60 | 41 | 41 | 40 |
| Rejected replies | 0 | 52 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 25 | 25 | 11 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 48657 | 33397 | 33397 | 32413 |
| Correct on Phase 21 initial reviews | 0/5 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 5/5 (100.0%) |
| Required reviews retained | 5/9 (55.6%) | 9/9 (100.0%) | 9/9 (100.0%) | 9/9 (100.0%) | 9/9 (100.0%) |
| Reviews avoided with correct action | 1 | 1 | 0 | 0 | 10 |
| Reviews avoided with incorrect action | 5 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 7 | 13 | 0 | 0 | 1 |
| Clarification prompts | 0 | 0 | 1 | 1 | 0 |
| Model calls before retries | 0 | 60 | 41 | 41 | 40 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Correct action in Egyptian Arabic | 3/12 (25.0%) | 4/12 (33.3%) | 8/12 (66.7%) | 8/12 (66.7%) | 11/12 (91.7%) |
| Correct action in English | 4/12 (33.3%) | 5/12 (41.7%) | 8/12 (66.7%) | 8/12 (66.7%) | 11/12 (91.7%) |
| Correct action in Mixed | 3/12 (25.0%) | 4/12 (33.3%) | 8/12 (66.7%) | 8/12 (66.7%) | 12/12 (100.0%) |
| district | 32/60 (53.3%), 0 extra | 1/60 (1.7%), 0 extra | 60/60 (100.0%), 0 extra | 59/60 (98.3%), 0 extra | 54/60 (90.0%), 0 extra |
| bedrooms | 18/57 (31.6%), 0 extra | 1/57 (1.8%), 0 extra | 57/57 (100.0%), 0 extra | 56/57 (98.2%), 0 extra | 55/57 (96.5%), 0 extra |
| price_max | 13/55 (23.6%), 0 extra | 1/55 (1.8%), 0 extra | 48/55 (87.3%), 0 extra | 47/55 (85.5%), 0 extra | 52/55 (94.5%), 0 extra |
| down_max | 17/49 (34.7%), 0 extra | 1/49 (2.0%), 0 extra | 45/49 (91.8%), 0 extra | 43/49 (87.8%), 0 extra | 48/49 (98.0%), 0 extra |
| installment_max | 9/39 (23.1%), 0 extra | 1/39 (2.6%), 0 extra | 36/39 (92.3%), 0 extra | 31/39 (79.5%), 0 extra | 38/39 (97.4%), 0 extra |
| cadence | 9/39 (23.1%), 0 extra | 1/39 (2.6%), 0 extra | 36/39 (92.3%), 0 extra | 31/39 (79.5%), 0 extra | 38/39 (97.4%), 0 extra |
| handover_by | 13/48 (27.1%), 0 extra | 1/48 (2.1%), 0 extra | 42/48 (87.5%), 0 extra | 42/48 (87.5%), 0 extra | 47/48 (97.9%), 0 extra |
| wants_visit | 14/40 (35.0%), 0 extra | 1/40 (2.5%), 0 extra | 33/40 (82.5%), 0 extra | 31/40 (77.5%), 0 extra | 33/40 (82.5%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
