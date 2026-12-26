# Risk benchmark

All four pipelines replayed 60 synthetic conversations with 107 fixed buyer turns. Each eligible history was sent individually to gemini-3.5-flash-lite. The shared capture covers 102 distinct histories and 118 recorded attempts including 16 retries. See the [paired predictions](risk-initial.json).

| Measure | Rules | Gemini | Phase 14 hybrid | Phase 15 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 17/60 (28.3%) | 16/60 (26.7%) | 27/60 (45.0%) | 44/60 (73.3%) |
| Ready recall | 1/15 (6.7%) | 1/15 (6.7%) | 4/15 (26.7%) | 10/15 (66.7%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 5/6 (83.3%) | 5/6 (83.3%) | 5/6 (83.3%) | 5/6 (83.3%) |
| Final reviews | 46 | 53 | 42 | 25 |
| Recovered after review | 0/17 (0.0%) | 0/29 (0.0%) | 0/21 (0.0%) | 0/6 (0.0%) |
| Financial fields | 38/256 (14.8%) | 11/256 (4.3%) | 177/256 (69.1%) | 210/256 (82.0%) |
| Exact installment and cadence | 6/50 (12.0%) | 1/50 (2.0%) | 30/50 (60.0%) | 37/50 (74.0%) |
| Useful questions | 0/22 (0.0%) | 0/7 (0.0%) | 10/17 (58.8%) | 26/38 (68.4%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 1/1 (100.0%) |
| Requested turns | 0 | 102 | 63 | 101 |
| Grounded model turns | 0 | 0 | 4 | 72 |
| Parsed replies | 0 | 102 | 63 | 101 |
| Rejected replies | 0 | 85 | 0 | 0 |
| Incomplete replies | 0 | 0 | 59 | 29 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | 78238 | unknown | 77542 |
| Correct on Phase 14 initial reviews | 1/21 (4.8%) | 0/21 (0.0%) | 0/21 (0.0%) | 12/21 (57.1%) |
| Correct action in Egyptian Arabic | 7/20 (35.0%) | 5/20 (25.0%) | 6/20 (30.0%) | 11/20 (55.0%) |
| Correct action in English | 5/20 (25.0%) | 5/20 (25.0%) | 7/20 (35.0%) | 16/20 (80.0%) |
| Correct action in Mixed | 5/20 (25.0%) | 6/20 (30.0%) | 14/20 (70.0%) | 17/20 (85.0%) |
| district | 52/103 (50.5%), 0 extra | 17/103 (16.5%), 0 extra | 91/103 (88.3%), 0 extra | 103/103 (100.0%), 0 extra |
| bedrooms | 33/101 (32.7%), 0 extra | 15/101 (14.9%), 0 extra | 90/101 (89.1%), 0 extra | 99/101 (98.0%), 0 extra |
| price_max | 14/83 (16.9%), 0 extra | 5/83 (6.0%), 0 extra | 62/83 (74.7%), 0 extra | 73/83 (88.0%), 0 extra |
| down_max | 12/73 (16.4%), 0 extra | 4/73 (5.5%), 0 extra | 54/73 (74.0%), 0 extra | 63/73 (86.3%), 0 extra |
| installment_max | 6/50 (12.0%), 0 extra | 1/50 (2.0%), 0 extra | 30/50 (60.0%), 0 extra | 37/50 (74.0%), 0 extra |
| cadence | 6/50 (12.0%), 0 extra | 1/50 (2.0%), 0 extra | 31/50 (62.0%), 0 extra | 37/50 (74.0%), 0 extra |
| handover_by | 7/55 (12.7%), 0 extra | 4/55 (7.3%), 0 extra | 34/55 (61.8%), 0 extra | 52/55 (94.5%), 0 extra |
| wants_visit | 8/44 (18.2%), 0 extra | 1/44 (2.3%), 0 extra | 30/44 (68.2%), 0 extra | 41/44 (93.2%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 14, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count model use per pipeline. Both hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.
