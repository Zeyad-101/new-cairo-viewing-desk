# Recognizing buyers who qualify for a viewing in Egyptian Arabic (development replay)

Five policies replayed the same 30 synthetic conversations and 53 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.1-flash-lite covering 50 eligible histories in 58 recorded attempts, including 8 retries. See the [paired predictions](egyptian_payment_replay.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 34/329 | 0 | 252 | 0 | 0 |
| Gemini | 4/329 | 0 | 282 | 0 | 0 |
| Phase 20 hybrid | 296/329 | 10 | 0 | 0 | 0 |
| Phase 21 hybrid | 286/329 | 0 | 0 | 0 | 0 |
| Revised fieldwise hybrid | 304/329 | 35 | 17 | 0 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 15 |
| Gemini | 0 | 0 | 19 |
| Phase 20 hybrid | 0 | 0 | 6 |
| Phase 21 hybrid | 0 | 0 | 6 |
| Revised fieldwise hybrid | 0 | 0 | 1 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini | Phase 20 hybrid | Phase 21 hybrid | Revised fieldwise hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 11/30 (36.7%) | 11/30 (36.7%) | 17/30 (56.7%) | 17/30 (56.7%) | 25/30 (83.3%) |
| Ready recall | 0/10 (0.0%) | 0/10 (0.0%) | 2/10 (20.0%) | 2/10 (20.0%) | 10/10 (100.0%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) | 3/3 (100.0%) |
| Final reviews | 26 | 27 | 20 | 20 | 13 |
| Recovered after review | 0/9 (0.0%) | 0/13 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 0/0 (unscored) |
| Financial fields | 8/160 (5.0%) | 0/160 (0.0%) | 137/160 (85.6%) | 132/160 (82.5%) | 149/160 (93.1%) |
| Exact installment and cadence | 2/35 (5.7%) | 0/35 (0.0%) | 29/35 (82.9%) | 27/35 (77.1%) | 31/35 (88.6%) |
| Useful questions | 0/7 (0.0%) | 0/1 (0.0%) | 9/14 (64.3%) | 9/14 (64.3%) | 11/19 (57.9%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 50 | 44 | 44 | 41 |
| Grounded model turns | 0 | 0 | 20 | 20 | 29 |
| Parsed replies | 0 | 50 | 44 | 44 | 41 |
| Rejected replies | 0 | 46 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 24 | 24 | 12 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 40379 | 35067 | 35067 | 32558 |
| Correct on Phase 21 initial reviews | 0/5 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 0/5 (0.0%) | 3/5 (60.0%) |
| Required reviews retained | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) |
| Reviews avoided with correct action | 0 | 0 | 0 | 0 | 7 |
| Reviews avoided with incorrect action | 1 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 7 | 7 | 0 | 0 | 0 |
| Clarification prompts | 0 | 0 | 1 | 1 | 0 |
| Model calls before retries | 0 | 50 | 44 | 44 | 41 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Correct action in Egyptian Arabic | 11/30 (36.7%) | 11/30 (36.7%) | 17/30 (56.7%) | 17/30 (56.7%) | 25/30 (83.3%) |
| district | 15/52 (28.8%), 0 extra | 2/52 (3.8%), 0 extra | 52/52 (100.0%), 0 extra | 52/52 (100.0%), 0 extra | 49/52 (94.2%), 0 extra |
| bedrooms | 4/47 (8.5%), 0 extra | 2/47 (4.3%), 0 extra | 47/47 (100.0%), 0 extra | 47/47 (100.0%), 0 extra | 45/47 (95.7%), 0 extra |
| price_max | 4/49 (8.2%), 0 extra | 0/49 (0.0%), 0 extra | 43/49 (87.8%), 0 extra | 43/49 (87.8%), 0 extra | 48/49 (98.0%), 0 extra |
| down_max | 0/41 (0.0%), 0 extra | 0/41 (0.0%), 0 extra | 36/41 (87.8%), 0 extra | 35/41 (85.4%), 0 extra | 39/41 (95.1%), 0 extra |
| installment_max | 2/35 (5.7%), 0 extra | 0/35 (0.0%), 0 extra | 29/35 (82.9%), 0 extra | 27/35 (77.1%), 0 extra | 31/35 (88.6%), 0 extra |
| cadence | 2/35 (5.7%), 0 extra | 0/35 (0.0%), 0 extra | 29/35 (82.9%), 0 extra | 27/35 (77.1%), 0 extra | 31/35 (88.6%), 0 extra |
| handover_by | 4/39 (10.3%), 0 extra | 0/39 (0.0%), 0 extra | 35/39 (89.7%), 0 extra | 34/39 (87.2%), 0 extra | 35/39 (89.7%), 0 extra |
| wants_visit | 3/31 (9.7%), 0 extra | 0/31 (0.0%), 0 extra | 25/31 (80.6%), 0 extra | 21/31 (67.7%), 0 extra | 26/31 (83.9%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
