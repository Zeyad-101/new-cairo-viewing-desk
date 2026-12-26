# Clarification benchmark

All four pipelines replayed 60 synthetic conversations with 115 fixed buyer turns. Each eligible history was sent individually to gemini-3.5-flash-lite. The shared capture covers 109 distinct histories and 127 recorded attempts including 18 retries. See the [paired predictions](clarification-initial.json).

| Measure | Rules | Gemini | Phase 15 hybrid | Phase 16 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 18/60 (30.0%) | 14/60 (23.3%) | 25/60 (41.7%) | 28/60 (46.7%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 2/15 (13.3%) | 3/15 (20.0%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 42 | 53 | 44 | 41 |
| Recovered after review | 0/28 (0.0%) | 0/32 (0.0%) | 2/33 (6.1%) | 0/24 (0.0%) |
| Financial fields | 36/227 (15.9%) | 8/227 (3.5%) | 179/227 (78.9%) | 191/227 (84.1%) |
| Exact installment and cadence | 5/42 (11.9%) | 0/42 (0.0%) | 31/42 (73.8%) | 33/42 (78.6%) |
| Useful questions | 2/19 (10.5%) | 1/10 (10.0%) | 4/9 (44.4%) | 8/16 (50.0%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 109 | 108 | 100 |
| Grounded model turns | 0 | 0 | 36 | 36 |
| Parsed replies | 0 | 109 | 108 | 100 |
| Rejected replies | 0 | 91 | 0 | 0 |
| Incomplete replies | 0 | 0 | 72 | 64 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | 81223 | unknown | 74782 |
| Correct on Phase 15 initial reviews | 0/33 (0.0%) | 0/33 (0.0%) | 2/33 (6.1%) | 5/33 (15.2%) |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 7/9 (77.8%) |
| Correct action in Egyptian Arabic | 6/20 (30.0%) | 5/20 (25.0%) | 7/20 (35.0%) | 7/20 (35.0%) |
| Correct action in English | 5/20 (25.0%) | 4/20 (20.0%) | 9/20 (45.0%) | 10/20 (50.0%) |
| Correct action in Mixed | 7/20 (35.0%) | 5/20 (25.0%) | 9/20 (45.0%) | 11/20 (55.0%) |
| district | 45/108 (41.7%), 0 extra | 20/108 (18.5%), 0 extra | 104/108 (96.3%), 0 extra | 104/108 (96.3%), 0 extra |
| bedrooms | 22/92 (23.9%), 1 extra | 13/92 (14.1%), 0 extra | 87/92 (94.6%), 0 extra | 87/92 (94.6%), 0 extra |
| price_max | 12/73 (16.4%), 0 extra | 4/73 (5.5%), 0 extra | 60/73 (82.2%), 0 extra | 66/73 (90.4%), 0 extra |
| down_max | 13/61 (21.3%), 0 extra | 2/61 (3.3%), 0 extra | 57/61 (93.4%), 0 extra | 59/61 (96.7%), 0 extra |
| installment_max | 5/47 (10.6%), 0 extra | 0/47 (0.0%), 0 extra | 31/47 (66.0%), 0 extra | 33/47 (70.2%), 0 extra |
| cadence | 6/46 (13.0%), 0 extra | 2/46 (4.3%), 0 extra | 31/46 (67.4%), 0 extra | 33/46 (71.7%), 0 extra |
| handover_by | 2/47 (4.3%), 0 extra | 0/47 (0.0%), 0 extra | 45/47 (95.7%), 0 extra | 45/47 (95.7%), 0 extra |
| wants_visit | 3/41 (7.3%), 0 extra | 0/41 (0.0%), 0 extra | 36/41 (87.8%), 0 extra | 36/41 (87.8%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 15, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count model use per pipeline. Both hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
