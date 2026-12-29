# Recognizing buyers who qualify for a viewing in Egyptian Arabic

Compare the archived hybrid from `0c2c3dd` with the new policy in the [paired final decisions](followup_actions.csv) and [turn-by-turn questions](followup_turns.csv). The tables below include Phase 20 as an additional historical control. All policies receive the same scripted buyer messages, even when their questions differ.

Five policies replayed the same 100 synthetic conversations and 159 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.5-flash-lite covering 153 eligible histories in 188 recorded attempts, including 35 retries. See the [paired predictions](followup.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 153/1117 | 20 | 847 | 2 | 0 |
| Gemini with strict validation | 0/1117 | 0 | 980 | 0 | 0 |
| Phase 20 hybrid | 997/1117 | 18 | 1 | 1 | 1 |
| Phase 21 hybrid | 980/1117 | 0 | 0 | 2 | 1 |
| Clarification hybrid | 984/1117 | 82 | 78 | 0 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 40 |
| Gemini with strict validation | 0 | 0 | 55 |
| Phase 20 hybrid | 0 | 0 | 43 |
| Phase 21 hybrid | 1 | 0 | 42 |
| Clarification hybrid | 1 | 0 | 34 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini with strict validation | Phase 20 hybrid | Phase 21 hybrid | Clarification hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 28/100 (28.0%) | 30/100 (30.0%) | 56/100 (56.0%) | 57/100 (57.0%) | 71/100 (71.0%) |
| Ready recall | 0/34 (0.0%) | 0/34 (0.0%) | 8/34 (23.5%) | 8/34 (23.5%) | 15/34 (44.1%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 82 | 94 | 68 | 67 | 53 |
| Recovered after review | 0/31 (0.0%) | 0/40 (0.0%) | 0/26 (0.0%) | 1/26 (3.8%) | 1/20 (5.0%) |
| Financial fields | 65/535 (12.1%) | 0/535 (0.0%) | 448/535 (83.7%) | 433/535 (80.9%) | 451/535 (84.3%) |
| Exact installment and cadence | 28/129 (21.7%) | 0/129 (0.0%) | 106/129 (82.2%) | 101/129 (78.3%) | 112/129 (86.8%) |
| Useful questions | 0/16 (0.0%) | 0/0 (unscored) | 10/16 (62.5%) | 10/16 (62.5%) | 16/24 (66.7%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 4/4 (100.0%) |
| Requested turns | 0 | 153 | 118 | 118 | 111 |
| Grounded model turns | 0 | 0 | 36 | 36 | 54 |
| Parsed replies | 0 | 153 | 118 | 118 | 111 |
| Rejected replies | 0 | 140 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 82 | 82 | 57 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 129728 | 104562 | 104562 | 98089 |
| Correct on Phase 21 initial reviews | 0/26 (0.0%) | 0/26 (0.0%) | 0/26 (0.0%) | 1/26 (3.8%) | 6/26 (23.1%) |
| Required reviews retained | 21/24 (87.5%) | 24/24 (100.0%) | 24/24 (100.0%) | 24/24 (100.0%) | 24/24 (100.0%) |
| Reviews avoided with correct action | 1 | 0 | 0 | 0 | 14 |
| Reviews avoided with incorrect action | 8 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 24 | 27 | 1 | 0 | 0 |
| Clarification prompts | 0 | 0 | 1 | 1 | 7 |
| Model calls before retries | 0 | 153 | 118 | 118 | 111 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 4/7 (57.1%) |
| Correct action in Egyptian Arabic | 28/100 (28.0%) | 30/100 (30.0%) | 56/100 (56.0%) | 57/100 (57.0%) | 71/100 (71.0%) |
| district | 42/154 (27.3%), 0 extra | 0/154 (0.0%), 0 extra | 154/154 (100.0%), 0 extra | 154/154 (100.0%), 0 extra | 144/154 (93.5%), 0 extra |
| bedrooms | 14/154 (9.1%), 0 extra | 0/154 (0.0%), 0 extra | 139/154 (90.3%), 0 extra | 139/154 (90.3%), 0 extra | 130/154 (84.4%), 0 extra |
| price_max | 0/143 (0.0%), 0 extra | 0/143 (0.0%), 0 extra | 123/143 (86.0%), 0 extra | 120/143 (83.9%), 0 extra | 117/143 (81.8%), 0 extra |
| down_max | 8/134 (6.0%), 0 extra | 0/134 (0.0%), 0 extra | 113/134 (84.3%), 0 extra | 111/134 (82.8%), 0 extra | 110/134 (82.1%), 0 extra |
| installment_max | 28/129 (21.7%), 0 extra | 0/129 (0.0%), 0 extra | 106/129 (82.2%), 0 extra | 101/129 (78.3%), 0 extra | 112/129 (86.8%), 0 extra |
| cadence | 29/129 (22.5%), 0 extra | 0/129 (0.0%), 0 extra | 106/129 (82.2%), 0 extra | 101/129 (78.3%), 0 extra | 112/129 (86.8%), 0 extra |
| handover_by | 17/142 (12.0%), 0 extra | 0/142 (0.0%), 0 extra | 141/142 (99.3%), 0 extra | 141/142 (99.3%), 0 extra | 134/142 (94.4%), 0 extra |
| wants_visit | 15/132 (11.4%), 0 extra | 0/132 (0.0%), 0 extra | 115/132 (87.1%), 1 extra | 113/132 (85.6%), 1 extra | 125/132 (94.7%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
