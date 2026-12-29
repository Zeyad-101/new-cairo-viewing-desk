# Recognizing buyers who qualify for a viewing in Egyptian Arabic

Compare the archived hybrid from `7303b7c` with the new policy in the [paired final decisions](recall_actions.csv) and [turn-by-turn questions](recall_turns.csv). The tables below include Phase 20 as an additional historical control. All policies receive the same scripted buyer messages, even when their questions differ.

Five policies replayed the same 100 synthetic conversations and 168 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.5-flash-lite covering 162 eligible histories in 185 recorded attempts, including 23 retries. See the [paired predictions](recall.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 117/1101 | 6 | 774 | 1 | 0 |
| Gemini with strict validation | 2/1101 | 0 | 883 | 0 | 0 |
| Phase 20 hybrid | 938/1101 | 53 | 0 | 2 | 0 |
| Phase 21 hybrid | 885/1101 | 0 | 0 | 3 | 0 |
| Recovery hybrid | 975/1101 | 146 | 56 | 0 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 45 |
| Gemini with strict validation | 0 | 0 | 60 |
| Phase 20 hybrid | 0 | 0 | 37 |
| Phase 21 hybrid | 0 | 0 | 37 |
| Recovery hybrid | 1 | 0 | 30 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini with strict validation | Phase 20 hybrid | Phase 21 hybrid | Recovery hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 32/100 (32.0%) | 30/100 (30.0%) | 61/100 (61.0%) | 61/100 (61.0%) | 72/100 (72.0%) |
| Ready recall | 0/34 (0.0%) | 0/34 (0.0%) | 10/34 (29.4%) | 10/34 (29.4%) | 16/34 (47.1%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 85 | 94 | 63 | 63 | 52 |
| Recovered after review | 0/32 (0.0%) | 0/47 (0.0%) | 0/27 (0.0%) | 0/27 (0.0%) | 1/20 (5.0%) |
| Financial fields | 23/528 (4.4%) | 0/528 (0.0%) | 398/528 (75.4%) | 371/528 (70.3%) | 427/528 (80.9%) |
| Exact installment and cadence | 11/122 (9.0%) | 0/122 (0.0%) | 94/122 (77.0%) | 85/122 (69.7%) | 102/122 (83.6%) |
| Useful questions | 1/20 (5.0%) | 0/1 (0.0%) | 19/26 (73.1%) | 18/26 (69.2%) | 25/33 (75.8%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 4/4 (100.0%) |
| Requested turns | 0 | 162 | 132 | 131 | 124 |
| Grounded model turns | 0 | 0 | 57 | 57 | 77 |
| Parsed replies | 0 | 162 | 132 | 131 | 124 |
| Rejected replies | 0 | 151 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 75 | 74 | 47 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 135278 | 113465 | 112615 | 107291 |
| Correct on Phase 21 initial reviews | 0/27 (0.0%) | 0/27 (0.0%) | 0/27 (0.0%) | 0/27 (0.0%) | 10/27 (37.0%) |
| Required reviews retained | 24/24 (100.0%) | 24/24 (100.0%) | 24/24 (100.0%) | 24/24 (100.0%) | 24/24 (100.0%) |
| Reviews avoided with correct action | 1 | 0 | 0 | 0 | 16 |
| Reviews avoided with incorrect action | 1 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 24 | 31 | 0 | 0 | 5 |
| Clarification prompts | 0 | 0 | 0 | 0 | 4 |
| Model calls before retries | 0 | 162 | 132 | 131 | 124 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 4/4 (100.0%) |
| Correct action in Egyptian Arabic | 32/100 (32.0%) | 30/100 (30.0%) | 61/100 (61.0%) | 61/100 (61.0%) | 72/100 (72.0%) |
| district | 42/147 (28.6%), 0 extra | 0/147 (0.0%), 0 extra | 147/147 (100.0%), 0 extra | 140/147 (95.2%), 0 extra | 141/147 (95.9%), 0 extra |
| bedrooms | 20/147 (13.6%), 0 extra | 0/147 (0.0%), 0 extra | 131/147 (89.1%), 0 extra | 125/147 (85.0%), 0 extra | 141/147 (95.9%), 0 extra |
| price_max | 0/148 (0.0%), 0 extra | 0/148 (0.0%), 0 extra | 104/148 (70.3%), 0 extra | 102/148 (68.9%), 0 extra | 110/148 (74.3%), 0 extra |
| down_max | 0/136 (0.0%), 0 extra | 0/136 (0.0%), 0 extra | 106/136 (77.9%), 0 extra | 99/136 (72.8%), 0 extra | 113/136 (83.1%), 0 extra |
| installment_max | 11/122 (9.0%), 0 extra | 0/122 (0.0%), 0 extra | 94/122 (77.0%), 0 extra | 85/122 (69.7%), 0 extra | 102/122 (83.6%), 0 extra |
| cadence | 12/122 (9.8%), 0 extra | 0/122 (0.0%), 0 extra | 94/122 (77.0%), 0 extra | 85/122 (69.7%), 0 extra | 102/122 (83.6%), 0 extra |
| handover_by | 16/141 (11.3%), 0 extra | 2/141 (1.4%), 0 extra | 135/141 (95.7%), 0 extra | 129/141 (91.5%), 0 extra | 135/141 (95.7%), 0 extra |
| wants_visit | 16/138 (11.6%), 0 extra | 0/138 (0.0%), 0 extra | 127/138 (92.0%), 0 extra | 120/138 (87.0%), 0 extra | 131/138 (94.9%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
