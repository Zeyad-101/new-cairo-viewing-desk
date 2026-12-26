# Reasoning benchmark

All four pipelines replayed 60 synthetic conversations with 109 fixed buyer turns. Each eligible history was sent individually to gemini-3.5-flash-lite. The shared capture covers 105 distinct histories and 133 recorded attempts including 28 retries. See the [paired predictions](reasoning-initial.json).

| Measure | Rules | Gemini | Phase 16 hybrid | Phase 17 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 12/60 (20.0%) | 15/60 (25.0%) | 24/60 (40.0%) | 24/60 (40.0%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 2/15 (13.3%) | 2/15 (13.3%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 4/6 (66.7%) | 4/6 (66.7%) | 4/6 (66.7%) | 4/6 (66.7%) |
| Final reviews | 44 | 54 | 45 | 45 |
| Recovered after review | 0/21 (0.0%) | 0/32 (0.0%) | 0/21 (0.0%) | 0/21 (0.0%) |
| Financial fields | 65/254 (25.6%) | 12/254 (4.7%) | 213/254 (83.9%) | 213/254 (83.9%) |
| Exact installment and cadence | 12/48 (25.0%) | 2/48 (4.2%) | 35/48 (72.9%) | 35/48 (72.9%) |
| Useful questions | 2/25 (8.0%) | 0/11 (0.0%) | 10/16 (62.5%) | 10/16 (62.5%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 105 | 102 | 102 |
| Grounded model turns | 0 | 0 | 45 | 45 |
| Parsed replies | 0 | 105 | 102 | 102 |
| Rejected replies | 0 | 85 | 0 | 0 |
| Incomplete replies | 0 | 0 | 57 | 57 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | 80066 | 77733 | 77733 |
| Correct on Phase 16 initial reviews | 0/21 (0.0%) | 0/21 (0.0%) | 0/21 (0.0%) | 0/21 (0.0%) |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/1 (0.0%) | 0/1 (0.0%) |
| Correct action in Egyptian Arabic | 4/20 (20.0%) | 4/20 (20.0%) | 6/20 (30.0%) | 6/20 (30.0%) |
| Correct action in English | 4/20 (20.0%) | 6/20 (30.0%) | 8/20 (40.0%) | 8/20 (40.0%) |
| Correct action in Mixed | 4/20 (20.0%) | 5/20 (25.0%) | 10/20 (50.0%) | 10/20 (50.0%) |
| district | 54/105 (51.4%), 0 extra | 24/105 (22.9%), 0 extra | 103/105 (98.1%), 0 extra | 103/105 (98.1%), 0 extra |
| bedrooms | 34/98 (34.7%), 1 extra | 20/98 (20.4%), 0 extra | 91/98 (92.9%), 0 extra | 91/98 (92.9%), 0 extra |
| price_max | 19/80 (23.8%), 0 extra | 5/80 (6.2%), 0 extra | 76/80 (95.0%), 0 extra | 76/80 (95.0%), 0 extra |
| down_max | 20/73 (27.4%), 1 extra | 3/73 (4.1%), 1 extra | 66/73 (90.4%), 0 extra | 66/73 (90.4%), 0 extra |
| installment_max | 12/52 (23.1%), 0 extra | 2/52 (3.8%), 0 extra | 35/52 (67.3%), 0 extra | 35/52 (67.3%), 0 extra |
| cadence | 14/49 (28.6%), 0 extra | 2/49 (4.1%), 0 extra | 36/49 (73.5%), 0 extra | 36/49 (73.5%), 0 extra |
| handover_by | 5/58 (8.6%), 0 extra | 1/58 (1.7%), 0 extra | 56/58 (96.6%), 0 extra | 56/58 (96.6%), 0 extra |
| wants_visit | 15/54 (27.8%), 0 extra | 3/54 (5.6%), 0 extra | 48/54 (88.9%), 0 extra | 48/54 (88.9%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 16, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count model use per pipeline. Both hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
