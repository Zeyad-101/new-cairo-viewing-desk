# Transfer benchmark

All four pipelines replayed 60 synthetic conversations with 109 fixed buyer turns. Each eligible history was sent individually to gemini-3.5-flash-lite. The shared capture covers 105 distinct histories and 133 recorded attempts including 28 retries. See the [paired predictions](transfer-initial.json).

| Measure | Rules | Gemini | Phase 13 hybrid | Phase 14 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 12/60 (20.0%) | 13/60 (21.7%) | 14/60 (23.3%) | 14/60 (23.3%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 1/15 (6.7%) | 1/15 (6.7%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 4/6 (66.7%) | 4/6 (66.7%) | 4/6 (66.7%) | 4/6 (66.7%) |
| Final reviews | 52 | 56 | 55 | 55 |
| Recovered after review | 0/11 (0.0%) | 0/31 (0.0%) | 0/31 (0.0%) | 0/31 (0.0%) |
| Financial fields | 23/240 (9.6%) | 10/240 (4.2%) | 76/240 (31.7%) | 70/240 (29.2%) |
| Exact installment and cadence | 3/47 (6.4%) | 0/47 (0.0%) | 16/47 (34.0%) | 12/47 (25.5%) |
| Useful questions | 1/29 (3.4%) | 0/6 (0.0%) | 1/8 (12.5%) | 1/8 (12.5%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 105 | 83 | 82 |
| Grounded model turns | 0 | 0 | 0 | 0 |
| Parsed replies | 0 | 105 | 83 | 82 |
| Rejected replies | 0 | 97 | 0 | 0 |
| Incomplete replies | 0 | 0 | 82 | 82 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | 78751 | unknown | unknown |
| Correct on Phase 13 initial reviews | 0/31 (0.0%) | 0/31 (0.0%) | 0/31 (0.0%) | 0/31 (0.0%) |
| Correct action in Egyptian Arabic | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) |
| Correct action in English | 4/20 (20.0%) | 4/20 (20.0%) | 4/20 (20.0%) | 4/20 (20.0%) |
| Correct action in Mixed | 3/20 (15.0%) | 4/20 (20.0%) | 5/20 (25.0%) | 5/20 (25.0%) |
| district | 62/98 (63.3%), 0 extra | 12/98 (12.2%), 0 extra | 85/98 (86.7%), 0 extra | 48/98 (49.0%), 0 extra |
| bedrooms | 40/91 (44.0%), 0 extra | 10/91 (11.0%), 0 extra | 83/91 (91.2%), 0 extra | 54/91 (59.3%), 0 extra |
| price_max | 11/79 (13.9%), 0 extra | 6/79 (7.6%), 0 extra | 24/79 (30.4%), 0 extra | 29/79 (36.7%), 0 extra |
| down_max | 4/64 (6.2%), 0 extra | 2/64 (3.1%), 0 extra | 20/64 (31.2%), 0 extra | 17/64 (26.6%), 0 extra |
| installment_max | 5/50 (10.0%), 0 extra | 2/50 (4.0%), 0 extra | 16/50 (32.0%), 0 extra | 12/50 (24.0%), 0 extra |
| cadence | 3/47 (6.4%), 0 extra | 0/47 (0.0%), 0 extra | 16/47 (34.0%), 0 extra | 12/47 (25.5%), 0 extra |
| handover_by | 0/58 (0.0%), 0 extra | 0/58 (0.0%), 0 extra | 9/58 (15.5%), 0 extra | 12/58 (20.7%), 0 extra |
| wants_visit | 3/39 (7.7%), 0 extra | 0/39 (0.0%), 0 extra | 6/39 (15.4%), 0 extra | 12/39 (30.8%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 13, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count model use per pipeline. Only Phase 14 tracks fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.
