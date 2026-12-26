# Selective clarification benchmark

Five policies replayed 60 synthetic conversations with 105 buyer turns. Rules ran offline. Strict Gemini and all hybrids shared the standard responses from gemini-3.5-flash-lite. Only Phase 19 could request the semantic prompt as a second opinion. See the [paired predictions](selective.json).

Each prompt ran on the same 99 eligible histories. The capture totals include all attempts, even when a policy handled a turn locally.

| Capture | Attempts | Retries |
|---|---:|---:|
| [standard](../prompts/qualify.txt) | 129 | 30 |
| [semantic](../prompts/semantic.txt) | 126 | 27 |

Phase 19 requested 30 additional interpretations, accepted 2 and spent 27,835 tokens on those secondary calls. Its model call and token totals include both passes.

## Reviews and decisions

Of 38 conversations that ended in review under Phase 17, Phase 20 moved 1 to the correct action and 0 to an incorrect action. It added 3 new reviews. Required reviews are conversations labeled for a consultant. An avoided review counts as correct only when the final action matches the label.

| Measure | Rules | Gemini | Phase 17 hybrid | Phase 19 hybrid | Phase 20 hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 13/60 (21.7%) | 14/60 (23.3%) | 31/60 (51.7%) | 29/60 (48.3%) | 29/60 (48.3%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 4/15 (26.7%) | 4/15 (26.7%) | 4/15 (26.7%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 49 | 51 | 38 | 40 | 40 |
| Recovered after review | 0/24 (0.0%) | 0/30 (0.0%) | 0/14 (0.0%) | 0/14 (0.0%) | 0/14 (0.0%) |
| Financial fields | 40/249 (16.1%) | 19/249 (7.6%) | 231/249 (92.8%) | 216/249 (86.7%) | 231/249 (92.8%) |
| Exact installment and cadence | 8/48 (16.7%) | 3/48 (6.2%) | 44/48 (91.7%) | 41/48 (85.4%) | 44/48 (91.7%) |
| Useful questions | 1/16 (6.2%) | 1/5 (20.0%) | 15/26 (57.7%) | 13/27 (48.1%) | 15/28 (53.6%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 1/1 (100.0%) | 1/1 (100.0%) | 1/1 (100.0%) |
| Requested turns | 0 | 99 | 93 | 93 | 76 |
| Grounded model turns | 0 | 0 | 45 | 44 | 27 |
| Parsed replies | 0 | 98 | 92 | 92 | 75 |
| Rejected replies | 0 | 86 | 0 | 7 | 0 |
| Incomplete replies | 0 | 0 | 47 | 41 | 48 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | unknown | unknown | unknown | unknown |
| Correct on Phase 17 initial reviews | 0/14 (0.0%) | 0/14 (0.0%) | 0/14 (0.0%) | 0/14 (0.0%) | 0/14 (0.0%) |
| Required reviews retained | 6/9 (66.7%) | 7/9 (77.8%) | 9/9 (100.0%) | 9/9 (100.0%) | 9/9 (100.0%) |
| Reviews avoided with correct action | 0 | 0 | 0 | 1 | 1 |
| Reviews avoided with incorrect action | 3 | 2 | 0 | 0 | 0 |
| New reviews relative to Phase 17 | 14 | 15 | 0 | 3 | 3 |
| Clarification prompts | 0 | 0 | 4 | 4 | 5 |
| Model calls before retries | 0 | 99 | 93 | 123 | 76 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 1/4 (25.0%) | 1/4 (25.0%) | 1/5 (20.0%) |
| Correct action in Egyptian Arabic | 4/20 (20.0%) | 5/20 (25.0%) | 10/20 (50.0%) | 10/20 (50.0%) | 10/20 (50.0%) |
| Correct action in English | 5/20 (25.0%) | 5/20 (25.0%) | 10/20 (50.0%) | 9/20 (45.0%) | 9/20 (45.0%) |
| Correct action in Mixed | 4/20 (20.0%) | 4/20 (20.0%) | 11/20 (55.0%) | 10/20 (50.0%) | 10/20 (50.0%) |
| district | 37/102 (36.3%), 0 extra | 12/102 (11.8%), 0 extra | 100/102 (98.0%), 0 extra | 97/102 (95.1%), 0 extra | 100/102 (98.0%), 0 extra |
| bedrooms | 21/92 (22.8%), 1 extra | 12/92 (13.0%), 0 extra | 83/92 (90.2%), 0 extra | 81/92 (88.0%), 0 extra | 83/92 (90.2%), 0 extra |
| price_max | 17/85 (20.0%), 0 extra | 7/85 (8.2%), 0 extra | 82/85 (96.5%), 0 extra | 77/85 (90.6%), 0 extra | 82/85 (96.5%), 0 extra |
| down_max | 7/63 (11.1%), 0 extra | 4/63 (6.3%), 0 extra | 61/63 (96.8%), 0 extra | 57/63 (90.5%), 0 extra | 61/63 (96.8%), 0 extra |
| installment_max | 8/50 (16.0%), 0 extra | 3/50 (6.0%), 0 extra | 44/50 (88.0%), 0 extra | 41/50 (82.0%), 0 extra | 44/50 (88.0%), 0 extra |
| cadence | 8/51 (15.7%), 0 extra | 5/51 (9.8%), 0 extra | 44/51 (86.3%), 0 extra | 41/51 (80.4%), 0 extra | 44/51 (86.3%), 0 extra |
| handover_by | 3/51 (5.9%), 0 extra | 3/51 (5.9%), 0 extra | 45/51 (88.2%), 0 extra | 44/51 (86.3%), 0 extra | 47/51 (92.2%), 0 extra |
| wants_visit | 8/40 (20.0%), 0 extra | 5/40 (12.5%), 0 extra | 35/40 (87.5%), 1 extra | 31/40 (77.5%), 1 extra | 35/40 (87.5%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 17, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
