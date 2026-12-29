# Recognizing buyers who qualify for a viewing in Egyptian Arabic

Compare the archived hybrid from `b1f4a90` with the new policy in the [paired final decisions](acceptance_actions.csv) and [turn-by-turn questions](acceptance_turns.csv). The tables below include Phase 20 as an additional historical control. All policies receive the same scripted buyer messages, even when their questions differ.

Five policies replayed the same 100 synthetic conversations and 166 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.5-flash-lite covering 160 eligible histories in 175 recorded attempts, including 15 retries. See the [paired predictions](acceptance.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 125/1078 | 3 | 771 | 1 | 1 |
| Gemini with strict validation | 0/1078 | 0 | 893 | 0 | 0 |
| Phase 20 hybrid | 942/1078 | 52 | 3 | 2 | 1 |
| Phase 21 hybrid | 893/1078 | 0 | 0 | 3 | 1 |
| Release hybrid | 977/1078 | 133 | 49 | 0 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 38 |
| Gemini with strict validation | 0 | 0 | 58 |
| Phase 20 hybrid | 0 | 0 | 34 |
| Phase 21 hybrid | 1 | 0 | 33 |
| Release hybrid | 3 | 0 | 21 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini with strict validation | Phase 20 hybrid | Phase 21 hybrid | Release hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 29/100 (29.0%) | 30/100 (30.0%) | 56/100 (56.0%) | 57/100 (57.0%) | 83/100 (83.0%) |
| Ready recall | 0/34 (0.0%) | 0/34 (0.0%) | 12/34 (35.3%) | 12/34 (35.3%) | 26/34 (76.5%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 81 | 94 | 68 | 67 | 41 |
| Recovered after review | 0/27 (0.0%) | 0/43 (0.0%) | 0/21 (0.0%) | 1/21 (4.8%) | 3/13 (23.1%) |
| Financial fields | 37/524 (7.1%) | 0/524 (0.0%) | 430/524 (82.1%) | 400/524 (76.3%) | 454/524 (86.6%) |
| Exact installment and cadence | 17/128 (13.3%) | 0/128 (0.0%) | 109/128 (85.2%) | 99/128 (77.3%) | 106/128 (82.8%) |
| Useful questions | 5/25 (20.0%) | 0/0 (unscored) | 24/30 (80.0%) | 24/30 (80.0%) | 36/40 (90.0%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 3/3 (100.0%) |
| Requested turns | 0 | 160 | 132 | 131 | 124 |
| Grounded model turns | 0 | 0 | 55 | 55 | 80 |
| Parsed replies | 0 | 160 | 132 | 131 | 124 |
| Rejected replies | 0 | 155 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 77 | 76 | 44 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 134483 | 112990 | 112035 | 106785 |
| Correct on Phase 21 initial reviews | 1/21 (4.8%) | 0/21 (0.0%) | 0/21 (0.0%) | 1/21 (4.8%) | 11/21 (52.4%) |
| Required reviews retained | 20/24 (83.3%) | 24/24 (100.0%) | 24/24 (100.0%) | 24/24 (100.0%) | 24/24 (100.0%) |
| Reviews avoided with correct action | 2 | 0 | 0 | 0 | 26 |
| Reviews avoided with incorrect action | 5 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 21 | 27 | 1 | 0 | 0 |
| Clarification prompts | 0 | 0 | 0 | 0 | 3 |
| Model calls before retries | 0 | 160 | 132 | 131 | 124 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 3/3 (100.0%) |
| Correct action in Egyptian Arabic | 29/100 (29.0%) | 30/100 (30.0%) | 56/100 (56.0%) | 57/100 (57.0%) | 83/100 (83.0%) |
| district | 45/148 (30.4%), 0 extra | 0/148 (0.0%), 0 extra | 148/148 (100.0%), 0 extra | 144/148 (97.3%), 0 extra | 141/148 (95.3%), 0 extra |
| bedrooms | 9/148 (6.1%), 0 extra | 0/148 (0.0%), 0 extra | 137/148 (92.6%), 0 extra | 133/148 (89.9%), 0 extra | 141/148 (95.3%), 0 extra |
| price_max | 3/140 (2.1%), 0 extra | 0/140 (0.0%), 0 extra | 112/140 (80.0%), 0 extra | 108/140 (77.1%), 0 extra | 125/140 (89.3%), 0 extra |
| down_max | 0/128 (0.0%), 0 extra | 0/128 (0.0%), 0 extra | 100/128 (78.1%), 0 extra | 93/128 (72.7%), 0 extra | 117/128 (91.4%), 0 extra |
| installment_max | 17/128 (13.3%), 0 extra | 0/128 (0.0%), 0 extra | 109/128 (85.2%), 0 extra | 99/128 (77.3%), 0 extra | 106/128 (82.8%), 0 extra |
| cadence | 17/128 (13.3%), 0 extra | 0/128 (0.0%), 0 extra | 109/128 (85.2%), 0 extra | 100/128 (78.1%), 0 extra | 106/128 (82.8%), 0 extra |
| handover_by | 19/130 (14.6%), 1 extra | 0/130 (0.0%), 0 extra | 123/130 (94.6%), 1 extra | 117/130 (90.0%), 1 extra | 123/130 (94.6%), 0 extra |
| wants_visit | 15/128 (11.7%), 0 extra | 0/128 (0.0%), 0 extra | 104/128 (81.2%), 0 extra | 99/128 (77.3%), 0 extra | 118/128 (92.2%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
