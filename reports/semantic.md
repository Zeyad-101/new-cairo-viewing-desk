# Semantic benchmark

All four policies replayed 60 synthetic conversations with 104 fixed buyer turns. Rules ran offline. Strict Gemini and Phase 17 shared responses from the qualification prompt. Phase 18 used an independent capture with the semantic prompt. The comparison measures both prompt and policy changes. See the [paired predictions](semantic.json).

Each prompt ran on the same 98 distinct eligible histories using gemini-3.5-flash-lite. The table below counts all capture attempts. The pipeline metrics count only the histories each policy requested during replay.

| Prompt | Attempts | Retries |
|---|---:|---:|
| [standard](../prompts/qualify.txt) | 116 | 18 |
| [semantic](../prompts/semantic.txt) | 118 | 20 |

| Measure | Rules | Gemini | Phase 17 hybrid | Phase 18 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 17/60 (28.3%) | 16/60 (26.7%) | 32/60 (53.3%) | 24/60 (40.0%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 6/15 (40.0%) | 5/15 (33.3%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 42 | 53 | 37 | 45 |
| Recovered after review | 0/15 (0.0%) | 0/31 (0.0%) | 0/17 (0.0%) | 1/15 (6.7%) |
| Financial fields | 72/230 (31.3%) | 5/230 (2.2%) | 209/230 (90.9%) | 196/230 (85.2%) |
| Exact installment and cadence | 13/46 (28.3%) | 0/46 (0.0%) | 39/46 (84.8%) | 36/46 (78.3%) |
| Useful questions | 2/27 (7.4%) | 1/7 (14.3%) | 13/25 (52.0%) | 9/26 (34.6%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 98 | 97 | 97 |
| Grounded model turns | 0 | 0 | 51 | 40 |
| Parsed replies | 0 | 98 | 97 | 97 |
| Rejected replies | 0 | 85 | 0 | 16 |
| Incomplete replies | 0 | 0 | 46 | 41 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | 74398 | 73731 | 90318 |
| Correct on Phase 17 initial reviews | 2/17 (11.8%) | 1/17 (5.9%) | 0/17 (0.0%) | 3/17 (17.6%) |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Correct action in Egyptian Arabic | 5/20 (25.0%) | 5/20 (25.0%) | 10/20 (50.0%) | 7/20 (35.0%) |
| Correct action in English | 5/20 (25.0%) | 5/20 (25.0%) | 10/20 (50.0%) | 8/20 (40.0%) |
| Correct action in Mixed | 7/20 (35.0%) | 6/20 (30.0%) | 12/20 (60.0%) | 9/20 (45.0%) |
| district | 58/100 (58.0%), 0 extra | 14/100 (14.0%), 0 extra | 98/100 (98.0%), 0 extra | 94/100 (94.0%), 0 extra |
| bedrooms | 36/93 (38.7%), 0 extra | 11/93 (11.8%), 0 extra | 85/93 (91.4%), 0 extra | 82/93 (88.2%), 0 extra |
| price_max | 26/74 (35.1%), 0 extra | 5/74 (6.8%), 0 extra | 72/74 (97.3%), 0 extra | 66/74 (89.2%), 0 extra |
| down_max | 19/62 (30.6%), 0 extra | 0/62 (0.0%), 0 extra | 59/62 (95.2%), 0 extra | 58/62 (93.5%), 0 extra |
| installment_max | 13/47 (27.7%), 0 extra | 0/47 (0.0%), 0 extra | 39/47 (83.0%), 0 extra | 36/47 (76.6%), 0 extra |
| cadence | 14/47 (29.8%), 0 extra | 0/47 (0.0%), 0 extra | 39/47 (83.0%), 0 extra | 36/47 (76.6%), 0 extra |
| handover_by | 6/55 (10.9%), 0 extra | 0/55 (0.0%), 0 extra | 44/55 (80.0%), 0 extra | 43/55 (78.2%), 0 extra |
| wants_visit | 15/43 (34.9%), 0 extra | 0/43 (0.0%), 0 extra | 36/43 (83.7%), 0 extra | 32/43 (74.4%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 17, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count model use per pipeline. Both hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
