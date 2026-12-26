# Conversation state and review recovery

**Partial sample.** 32 of 60 frozen conversations had every eligible history captured before the daily quota stopped collection. All five policies use those same complete scripts. Capture order can affect the mix of cases, so the scores apply only to this subset.

Five policies replayed 32 synthetic conversations with 66 buyer messages. Rules ran offline. Gemini and all hybrids shared one [qualification prompt](../prompts/qualify.txt) capture from gemini-3.5-flash-lite covering 63 eligible histories in 75 attempts, including 12 retries. See the [paired predictions](stateful.json).

## Where reviewed conversations ended

Each policy has its own set of conversations that entered review before the final turn. Each counts once, even after several holds. A correct exit matches the expected final action. An incorrect exit includes leaving a required review. Cases labeled as opt-outs are excluded here. The last three columns compare final reviews against the same Phase 20 decisions, including any avoided before a hold began.

| Policy | Correct exits | Incorrect exits | Still held | Correctly avoided | Incorrectly avoided | New reviews |
|---|---:|---:|---:|---:|---:|---:|
| Rules | 0 | 0 | 12 | 0 | 4 | 3 |
| Gemini | 0 | 0 | 22 | 0 | 0 | 4 |
| Phase 17 hybrid | 0 | 0 | 20 | 0 | 0 | 2 |
| Phase 20 hybrid | 0 | 0 | 14 | 0 | 0 | 0 |
| Phase 21 hybrid | 0 | 0 | 14 | 0 | 0 | 0 |

## Comparison with Phase 17

The avoided and new review rows below use Phase 17 as the reference. Required reviews count final actions labeled for a consultant.

| Measure | Rules | Gemini | Phase 17 hybrid | Phase 20 hybrid | Phase 21 hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 7/32 (21.9%) | 8/32 (25.0%) | 10/32 (31.2%) | 12/32 (37.5%) | 12/32 (37.5%) |
| Ready recall | 0/7 (0.0%) | 0/7 (0.0%) | 1/7 (14.3%) | 3/7 (42.9%) | 3/7 (42.9%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) |
| Final reviews | 24 | 29 | 27 | 25 | 25 |
| Recovered after review | 0/7 (0.0%) | 0/17 (0.0%) | 0/14 (0.0%) | 0/7 (0.0%) | 0/7 (0.0%) |
| Financial fields | 60/166 (36.1%) | 15/166 (9.0%) | 140/166 (84.3%) | 154/166 (92.8%) | 145/166 (87.3%) |
| Exact installment and cadence | 13/33 (39.4%) | 3/33 (9.1%) | 25/33 (75.8%) | 27/33 (81.8%) | 25/33 (75.8%) |
| Useful questions | 0/17 (0.0%) | 0/5 (0.0%) | 4/9 (44.4%) | 7/16 (43.8%) | 7/16 (43.8%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 2/2 (100.0%) | 2/2 (100.0%) |
| Requested turns | 0 | 63 | 62 | 44 | 44 |
| Grounded model turns | 0 | 0 | 20 | 9 | 9 |
| Parsed replies | 0 | 62 | 61 | 44 | 44 |
| Rejected replies | 0 | 57 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 41 | 35 | 35 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | unknown | unknown | 32905 | 32905 |
| Correct on Phase 17 initial reviews | 0/14 (0.0%) | 0/14 (0.0%) | 0/14 (0.0%) | 2/14 (14.3%) | 2/14 (14.3%) |
| Required reviews retained | 3/5 (60.0%) | 5/5 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) | 5/5 (100.0%) |
| Reviews avoided with correct action | 0 | 0 | 0 | 2 | 2 |
| Reviews avoided with incorrect action | 4 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 17 | 1 | 2 | 0 | 0 | 0 |
| Clarification prompts | 0 | 0 | 0 | 6 | 6 |
| Model calls before retries | 0 | 63 | 62 | 44 | 44 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 2/6 (33.3%) | 2/6 (33.3%) |
| Correct action in Egyptian Arabic | 2/10 (20.0%) | 2/10 (20.0%) | 3/10 (30.0%) | 3/10 (30.0%) | 3/10 (30.0%) |
| Correct action in English | 4/12 (33.3%) | 4/12 (33.3%) | 5/12 (41.7%) | 5/12 (41.7%) | 5/12 (41.7%) |
| Correct action in Mixed | 1/10 (10.0%) | 2/10 (20.0%) | 2/10 (20.0%) | 4/10 (40.0%) | 4/10 (40.0%) |
| district | 38/63 (60.3%), 0 extra | 11/63 (17.5%), 0 extra | 59/63 (93.7%), 0 extra | 61/63 (96.8%), 0 extra | 61/63 (96.8%), 0 extra |
| bedrooms | 24/59 (40.7%), 0 extra | 7/59 (11.9%), 0 extra | 54/59 (91.5%), 0 extra | 56/59 (94.9%), 0 extra | 54/59 (91.5%), 0 extra |
| price_max | 16/57 (28.1%), 0 extra | 4/57 (7.0%), 0 extra | 52/57 (91.2%), 0 extra | 56/57 (98.2%), 0 extra | 53/57 (93.0%), 0 extra |
| down_max | 17/43 (39.5%), 0 extra | 5/43 (11.6%), 0 extra | 37/43 (86.0%), 0 extra | 42/43 (97.7%), 0 extra | 40/43 (93.0%), 0 extra |
| installment_max | 13/33 (39.4%), 0 extra | 3/33 (9.1%), 0 extra | 25/33 (75.8%), 0 extra | 27/33 (81.8%), 0 extra | 25/33 (75.8%), 0 extra |
| cadence | 14/33 (42.4%), 0 extra | 3/33 (9.1%), 0 extra | 26/33 (78.8%), 0 extra | 29/33 (87.9%), 0 extra | 27/33 (81.8%), 0 extra |
| handover_by | 2/34 (5.9%), 0 extra | 0/34 (0.0%), 0 extra | 27/34 (79.4%), 0 extra | 25/34 (73.5%), 0 extra | 22/34 (64.7%), 0 extra |
| wants_visit | 3/24 (12.5%), 0 extra | 0/24 (0.0%), 0 extra | 18/24 (75.0%), 0 extra | 17/24 (70.8%), 0 extra | 16/24 (66.7%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 17, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
