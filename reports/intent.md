# Recognizing buyers who qualify for a viewing in Egyptian Arabic

The [paired decisions](intent_actions.csv) include the archived hybrid from `9b7b7b5`. The tables below include Phase 20 as an additional historical control. All policies use the same synthetic inventory and opt-out filter.

Five policies replayed the same 100 synthetic conversations and 134 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.5-flash-lite covering 128 eligible histories in 137 recorded attempts, including 9 retries. See the [paired predictions](intent.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 60/883 | 9 | 659 | 0 | 0 |
| Gemini with strict validation | 0/883 | 0 | 710 | 0 | 0 |
| Phase 20 hybrid | 741/883 | 31 | 0 | 0 | 1 |
| Phase 21 hybrid | 710/883 | 0 | 0 | 0 | 1 |
| AI-led hybrid | 709/883 | 114 | 115 | 0 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 23 |
| Gemini with strict validation | 0 | 0 | 30 |
| Phase 20 hybrid | 0 | 0 | 9 |
| Phase 21 hybrid | 0 | 0 | 9 |
| AI-led hybrid | 0 | 0 | 11 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini with strict validation | Phase 20 hybrid | Phase 21 hybrid | AI-led hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 31/100 (31.0%) | 30/100 (30.0%) | 57/100 (57.0%) | 57/100 (57.0%) | 57/100 (57.0%) |
| Ready recall | 0/34 (0.0%) | 0/34 (0.0%) | 10/34 (29.4%) | 10/34 (29.4%) | 14/34 (41.2%) |
| False ready | 0 | 0 | 1 | 1 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 79 | 94 | 65 | 65 | 67 |
| Recovered after review | 0/18 (0.0%) | 0/21 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 0/7 (0.0%) |
| Financial fields | 10/438 (2.3%) | 0/438 (0.0%) | 327/438 (74.7%) | 313/438 (71.5%) | 301/438 (68.7%) |
| Exact installment and cadence | 5/110 (4.5%) | 0/110 (0.0%) | 83/110 (75.5%) | 80/110 (72.7%) | 73/110 (66.4%) |
| Useful questions | 2/9 (22.2%) | 0/0 (unscored) | 18/24 (75.0%) | 18/24 (75.0%) | 17/23 (73.9%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 128 | 120 | 120 | 113 |
| Grounded model turns | 0 | 0 | 50 | 50 | 63 |
| Parsed replies | 0 | 128 | 120 | 120 | 113 |
| Rejected replies | 0 | 127 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 70 | 70 | 50 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 113882 | 108078 | 108078 | 101438 |
| Correct on Phase 21 initial reviews | 0/5 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 2/5 (40.0%) |
| Required reviews retained | 21/24 (87.5%) | 24/24 (100.0%) | 23/24 (95.8%) | 23/24 (95.8%) | 24/24 (100.0%) |
| Reviews avoided with correct action | 3 | 0 | 0 | 0 | 11 |
| Reviews avoided with incorrect action | 10 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 27 | 29 | 0 | 0 | 13 |
| Clarification prompts | 0 | 0 | 0 | 0 | 0 |
| Model calls before retries | 0 | 128 | 120 | 120 | 113 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Correct action in Egyptian Arabic | 31/100 (31.0%) | 30/100 (30.0%) | 57/100 (57.0%) | 57/100 (57.0%) | 57/100 (57.0%) |
| district | 26/117 (22.2%), 0 extra | 0/117 (0.0%), 0 extra | 115/117 (98.3%), 0 extra | 111/117 (94.9%), 0 extra | 109/117 (93.2%), 0 extra |
| bedrooms | 5/117 (4.3%), 0 extra | 0/117 (0.0%), 0 extra | 115/117 (98.3%), 0 extra | 111/117 (94.9%), 0 extra | 111/117 (94.9%), 0 extra |
| price_max | 0/110 (0.0%), 0 extra | 0/110 (0.0%), 0 extra | 79/110 (71.8%), 0 extra | 76/110 (69.1%), 0 extra | 79/110 (71.8%), 0 extra |
| down_max | 0/108 (0.0%), 0 extra | 0/108 (0.0%), 0 extra | 82/108 (75.9%), 0 extra | 77/108 (71.3%), 0 extra | 76/108 (70.4%), 0 extra |
| installment_max | 5/110 (4.5%), 0 extra | 0/110 (0.0%), 0 extra | 83/110 (75.5%), 0 extra | 80/110 (72.7%), 0 extra | 73/110 (66.4%), 0 extra |
| cadence | 5/110 (4.5%), 0 extra | 0/110 (0.0%), 0 extra | 83/110 (75.5%), 0 extra | 80/110 (72.7%), 0 extra | 73/110 (66.4%), 0 extra |
| handover_by | 10/115 (8.7%), 0 extra | 0/115 (0.0%), 0 extra | 108/115 (93.9%), 0 extra | 103/115 (89.6%), 0 extra | 108/115 (93.9%), 0 extra |
| wants_visit | 9/96 (9.4%), 0 extra | 0/96 (0.0%), 0 extra | 76/96 (79.2%), 1 extra | 72/96 (75.0%), 1 extra | 80/96 (83.3%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
