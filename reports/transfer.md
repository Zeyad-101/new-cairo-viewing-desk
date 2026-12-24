# Transfer benchmark

All four pipelines replayed 60 synthetic conversations with 109 fixed buyer turns. Each eligible history was sent individually to gemini-3.5-flash-lite. The shared capture covers 103 distinct histories and 130 recorded attempts including 27 retries. See the [paired predictions](transfer.json).

| Measure | Rules | Gemini | Phase 13 hybrid | Phase 14 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 14/60 (23.3%) | 15/60 (25.0%) | 16/60 (26.7%) | 16/60 (26.7%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 1/15 (6.7%) | 1/15 (6.7%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 50 | 54 | 53 | 53 |
| Recovered after review | 0/11 (0.0%) | 0/31 (0.0%) | 0/31 (0.0%) | 0/31 (0.0%) |
| Financial fields | 23/240 (9.6%) | 10/240 (4.2%) | 76/240 (31.7%) | 74/240 (30.8%) |
| Exact installment and cadence | 3/47 (6.4%) | 0/47 (0.0%) | 16/47 (34.0%) | 13/47 (27.7%) |
| Useful questions | 1/29 (3.4%) | 0/6 (0.0%) | 1/8 (12.5%) | 1/8 (12.5%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 103 | 81 | 80 |
| Grounded model turns | 0 | 0 | 0 | 0 |
| Parsed replies | 0 | 103 | 81 | 80 |
| Rejected replies | 0 | 95 | 0 | 0 |
| Incomplete replies | 0 | 0 | 80 | 80 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | 77591 | unknown | unknown |
| Correct on Phase 13 initial reviews | 0/31 (0.0%) | 0/31 (0.0%) | 0/31 (0.0%) | 0/31 (0.0%) |
| Correct action in Egyptian Arabic | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) |
| Correct action in English | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) |
| Correct action in Mixed | 4/20 (20.0%) | 5/20 (25.0%) | 6/20 (30.0%) | 6/20 (30.0%) |
| district | 62/98 (63.3%), 0 extra | 12/98 (12.2%), 0 extra | 85/98 (86.7%), 0 extra | 74/98 (75.5%), 0 extra |
| bedrooms | 40/91 (44.0%), 0 extra | 10/91 (11.0%), 0 extra | 83/91 (91.2%), 0 extra | 71/91 (78.0%), 0 extra |
| price_max | 11/79 (13.9%), 0 extra | 6/79 (7.6%), 0 extra | 24/79 (30.4%), 0 extra | 29/79 (36.7%), 0 extra |
| down_max | 4/64 (6.2%), 0 extra | 2/64 (3.1%), 0 extra | 20/64 (31.2%), 0 extra | 19/64 (29.7%), 0 extra |
| installment_max | 5/50 (10.0%), 0 extra | 2/50 (4.0%), 0 extra | 16/50 (32.0%), 0 extra | 13/50 (26.0%), 0 extra |
| cadence | 3/47 (6.4%), 0 extra | 0/47 (0.0%), 0 extra | 16/47 (34.0%), 0 extra | 13/47 (27.7%), 0 extra |
| handover_by | 0/58 (0.0%), 0 extra | 0/58 (0.0%), 0 extra | 9/58 (15.5%), 0 extra | 13/58 (22.4%), 0 extra |
| wants_visit | 3/39 (7.7%), 0 extra | 0/39 (0.0%), 0 extra | 6/39 (15.4%), 0 extra | 12/39 (30.8%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 13, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count model use per pipeline. Only Phase 14 tracks fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.
