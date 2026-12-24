# Generalization benchmark

All four pipelines replayed 60 synthetic conversations with 103 fixed buyer turns. Each eligible history was sent individually to gemini-3.5-flash-lite. The shared capture covers 100 distinct histories and 126 recorded attempts including 26 retries. See the [paired predictions](generalization.json).

| Measure | Rules | Gemini | Phase 13 hybrid | Phase 14 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 15/60 (25.0%) | 14/60 (23.3%) | 15/60 (25.0%) | 15/60 (25.0%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 1/15 (6.7%) | 1/15 (6.7%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 3/6 (50.0%) | 3/6 (50.0%) | 3/6 (50.0%) | 3/6 (50.0%) |
| Final reviews | 46 | 55 | 53 | 53 |
| Recovered after review | 0/11 (0.0%) | 0/23 (0.0%) | 0/19 (0.0%) | 0/20 (0.0%) |
| Financial fields | 43/218 (19.7%) | 5/218 (2.3%) | 110/218 (50.5%) | 94/218 (43.1%) |
| Exact installment and cadence | 9/46 (19.6%) | 0/46 (0.0%) | 17/46 (37.0%) | 13/46 (28.3%) |
| Useful questions | 3/22 (13.6%) | 1/8 (12.5%) | 3/16 (18.8%) | 2/14 (14.3%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 100 | 71 | 70 |
| Grounded model turns | 0 | 0 | 0 | 2 |
| Parsed replies | 0 | 100 | 71 | 70 |
| Rejected replies | 0 | 85 | 0 | 0 |
| Incomplete replies | 0 | 0 | 68 | 68 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | 56539 | unknown | unknown |
| Correct on Phase 13 initial reviews | 1/19 (5.3%) | 1/19 (5.3%) | 0/19 (0.0%) | 0/19 (0.0%) |
| Correct action in Egyptian Arabic | 4/20 (20.0%) | 4/20 (20.0%) | 4/20 (20.0%) | 4/20 (20.0%) |
| Correct action in English | 5/20 (25.0%) | 5/20 (25.0%) | 4/20 (20.0%) | 4/20 (20.0%) |
| Correct action in Mixed | 6/20 (30.0%) | 5/20 (25.0%) | 7/20 (35.0%) | 7/20 (35.0%) |
| district | 55/86 (64.0%), 0 extra | 16/86 (18.6%), 0 extra | 84/86 (97.7%), 0 extra | 48/86 (55.8%), 0 extra |
| bedrooms | 32/77 (41.6%), 0 extra | 12/77 (15.6%), 0 extra | 73/77 (94.8%), 0 extra | 56/77 (72.7%), 0 extra |
| price_max | 11/68 (16.2%), 0 extra | 5/68 (7.4%), 0 extra | 38/68 (55.9%), 0 extra | 40/68 (58.8%), 0 extra |
| down_max | 14/58 (24.1%), 0 extra | 0/58 (0.0%), 0 extra | 38/58 (65.5%), 0 extra | 28/58 (48.3%), 0 extra |
| installment_max | 9/46 (19.6%), 0 extra | 0/46 (0.0%), 0 extra | 17/46 (37.0%), 0 extra | 13/46 (28.3%), 0 extra |
| cadence | 9/46 (19.6%), 0 extra | 0/46 (0.0%), 0 extra | 17/46 (37.0%), 0 extra | 13/46 (28.3%), 0 extra |
| handover_by | 10/47 (21.3%), 0 extra | 0/47 (0.0%), 0 extra | 15/47 (31.9%), 0 extra | 13/47 (27.7%), 0 extra |
| wants_visit | 16/46 (34.8%), 0 extra | 6/46 (13.0%), 0 extra | 14/46 (30.4%), 0 extra | 18/46 (39.1%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 13, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count model use per pipeline. Only Phase 14 tracks fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.
