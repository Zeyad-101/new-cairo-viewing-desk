# Recognizing buyers who qualify for a viewing (development replay)

Five policies replayed the same 36 synthetic conversations and 63 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.1-flash-lite covering 60 eligible histories in 73 recorded attempts, including 13 retries. See the [paired predictions](readiness_replay.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 114/360 | 5 | 209 | 1 | 0 |
| Gemini | 23/360 | 0 | 295 | 0 | 0 |
| Phase 20 hybrid | 335/360 | 17 | 0 | 1 | 0 |
| Phase 21 hybrid | 318/360 | 0 | 0 | 1 | 0 |
| Revised fieldwise hybrid | 301/360 | 21 | 38 | 1 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 12 |
| Gemini | 0 | 0 | 19 |
| Phase 20 hybrid | 0 | 0 | 7 |
| Phase 21 hybrid | 0 | 0 | 7 |
| Revised fieldwise hybrid | 0 | 0 | 9 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini | Phase 20 hybrid | Phase 21 hybrid | Revised fieldwise hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 10/36 (27.8%) | 9/36 (25.0%) | 17/36 (47.2%) | 17/36 (47.2%) | 18/36 (50.0%) |
| Ready recall | 0/12 (0.0%) | 0/12 (0.0%) | 4/12 (33.3%) | 4/12 (33.3%) | 7/12 (58.3%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) |
| Final reviews | 25 | 33 | 25 | 25 | 24 |
| Recovered after review | 0/7 (0.0%) | 0/15 (0.0%) | 0/6 (0.0%) | 0/6 (0.0%) | 0/7 (0.0%) |
| Financial fields | 47/165 (28.5%) | 7/165 (4.2%) | 153/165 (92.7%) | 139/165 (84.2%) | 141/165 (85.5%) |
| Exact installment and cadence | 9/31 (29.0%) | 0/31 (0.0%) | 28/31 (90.3%) | 24/31 (77.4%) | 27/31 (87.1%) |
| Useful questions | 1/14 (7.1%) | 0/3 (0.0%) | 8/15 (53.3%) | 8/15 (53.3%) | 8/14 (57.1%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 60 | 48 | 48 | 48 |
| Grounded model turns | 0 | 0 | 17 | 17 | 21 |
| Parsed replies | 0 | 60 | 48 | 48 | 48 |
| Rejected replies | 0 | 52 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 31 | 31 | 27 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 47128 | 37495 | 37495 | 37495 |
| Correct on Phase 21 initial reviews | 0/6 (0.0%) | 0/6 (0.0%) | 0/6 (0.0%) | 0/6 (0.0%) | 1/6 (16.7%) |
| Required reviews retained | 5/6 (83.3%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Reviews avoided with correct action | 2 | 0 | 0 | 0 | 3 |
| Reviews avoided with incorrect action | 5 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 7 | 8 | 0 | 0 | 2 |
| Clarification prompts | 0 | 0 | 0 | 0 | 0 |
| Model calls before retries | 0 | 60 | 48 | 48 | 48 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Correct action in Egyptian Arabic | 3/12 (25.0%) | 3/12 (25.0%) | 7/12 (58.3%) | 7/12 (58.3%) | 7/12 (58.3%) |
| Correct action in English | 3/12 (25.0%) | 3/12 (25.0%) | 4/12 (33.3%) | 4/12 (33.3%) | 5/12 (41.7%) |
| Correct action in Mixed | 4/12 (33.3%) | 3/12 (25.0%) | 6/12 (50.0%) | 6/12 (50.0%) | 6/12 (50.0%) |
| district | 35/63 (55.6%), 0 extra | 7/63 (11.1%), 0 extra | 59/63 (93.7%), 0 extra | 59/63 (93.7%), 0 extra | 43/63 (68.3%), 0 extra |
| bedrooms | 20/60 (33.3%), 0 extra | 7/60 (11.7%), 0 extra | 56/60 (93.3%), 0 extra | 55/60 (91.7%), 0 extra | 50/60 (83.3%), 0 extra |
| price_max | 13/53 (24.5%), 0 extra | 5/53 (9.4%), 0 extra | 49/53 (92.5%), 0 extra | 47/53 (88.7%), 0 extra | 44/53 (83.0%), 0 extra |
| down_max | 15/49 (30.6%), 0 extra | 2/49 (4.1%), 0 extra | 47/49 (95.9%), 0 extra | 43/49 (87.8%), 0 extra | 42/49 (85.7%), 0 extra |
| installment_max | 10/32 (31.2%), 0 extra | 0/32 (0.0%), 0 extra | 29/32 (90.6%), 0 extra | 25/32 (78.1%), 0 extra | 28/32 (87.5%), 0 extra |
| cadence | 9/31 (29.0%), 0 extra | 0/31 (0.0%), 0 extra | 28/31 (90.3%), 0 extra | 24/31 (77.4%), 0 extra | 27/31 (87.1%), 0 extra |
| handover_by | 2/41 (4.9%), 0 extra | 0/41 (0.0%), 0 extra | 41/41 (100.0%), 0 extra | 40/41 (97.6%), 0 extra | 41/41 (100.0%), 0 extra |
| wants_visit | 10/31 (32.3%), 0 extra | 2/31 (6.5%), 0 extra | 26/31 (83.9%), 0 extra | 25/31 (80.6%), 0 extra | 26/31 (83.9%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
