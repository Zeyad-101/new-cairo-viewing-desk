# Recognizing buyers who qualify for a viewing in Egyptian Arabic (development replay)

Five policies replayed the same 60 synthetic conversations and 92 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.1-flash-lite covering 88 eligible histories in 101 recorded attempts, including 13 retries. See the [paired predictions](payment_meaning_replay.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 41/619 | 6 | 491 | 0 | 0 |
| Gemini | 0/619 | 0 | 526 | 0 | 0 |
| Phase 20 hybrid | 539/619 | 13 | 0 | 0 | 1 |
| Phase 21 hybrid | 526/619 | 0 | 0 | 0 | 0 |
| Revised fieldwise hybrid | 547/619 | 62 | 41 | 0 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 24 |
| Gemini | 0 | 0 | 27 |
| Phase 20 hybrid | 0 | 0 | 8 |
| Phase 21 hybrid | 0 | 0 | 8 |
| Revised fieldwise hybrid | 0 | 0 | 4 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini | Phase 20 hybrid | Phase 21 hybrid | Revised fieldwise hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 19/60 (31.7%) | 18/60 (30.0%) | 37/60 (61.7%) | 37/60 (61.7%) | 41/60 (68.3%) |
| Ready recall | 0/20 (0.0%) | 0/20 (0.0%) | 10/20 (50.0%) | 10/20 (50.0%) | 16/20 (80.0%) |
| False ready | 0 | 0 | 0 | 0 | 0 |
| Opt-out recall | 4/4 (100.0%) | 4/4 (100.0%) | 4/4 (100.0%) | 4/4 (100.0%) | 4/4 (100.0%) |
| Final reviews | 51 | 56 | 37 | 37 | 33 |
| Recovered after review | 0/16 (0.0%) | 0/20 (0.0%) | 0/6 (0.0%) | 0/6 (0.0%) | 0/3 (0.0%) |
| Financial fields | 9/298 (3.0%) | 0/298 (0.0%) | 241/298 (80.9%) | 234/298 (78.5%) | 258/298 (86.6%) |
| Exact installment and cadence | 2/65 (3.1%) | 0/65 (0.0%) | 55/65 (84.6%) | 52/65 (80.0%) | 56/65 (86.2%) |
| Useful questions | 0/7 (0.0%) | 0/0 (unscored) | 13/22 (59.1%) | 13/22 (59.1%) | 15/27 (55.6%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 88 | 77 | 77 | 74 |
| Grounded model turns | 0 | 0 | 34 | 34 | 45 |
| Parsed replies | 0 | 88 | 77 | 77 | 74 |
| Rejected replies | 0 | 85 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 43 | 43 | 29 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 74666 | 65472 | 65472 | 62819 |
| Correct on Phase 21 initial reviews | 0/6 (0.0%) | 0/6 (0.0%) | 0/6 (0.0%) | 0/6 (0.0%) | 2/6 (33.3%) |
| Required reviews retained | 14/14 (100.0%) | 14/14 (100.0%) | 14/14 (100.0%) | 14/14 (100.0%) | 14/14 (100.0%) |
| Reviews avoided with correct action | 1 | 0 | 0 | 0 | 9 |
| Reviews avoided with incorrect action | 2 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 17 | 19 | 0 | 0 | 5 |
| Clarification prompts | 0 | 0 | 1 | 1 | 0 |
| Model calls before retries | 0 | 88 | 77 | 77 | 74 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Correct action in Egyptian Arabic | 19/60 (31.7%) | 18/60 (30.0%) | 37/60 (61.7%) | 37/60 (61.7%) | 41/60 (68.3%) |
| district | 19/91 (20.9%), 0 extra | 0/91 (0.0%), 0 extra | 90/91 (98.9%), 0 extra | 90/91 (98.9%), 0 extra | 82/91 (90.1%), 0 extra |
| bedrooms | 6/89 (6.7%), 0 extra | 0/89 (0.0%), 0 extra | 88/89 (98.9%), 0 extra | 87/89 (97.8%), 0 extra | 79/89 (88.8%), 0 extra |
| price_max | 0/85 (0.0%), 0 extra | 0/85 (0.0%), 0 extra | 66/85 (77.6%), 0 extra | 66/85 (77.6%), 0 extra | 73/85 (85.9%), 0 extra |
| down_max | 5/80 (6.2%), 0 extra | 0/80 (0.0%), 0 extra | 64/80 (80.0%), 0 extra | 64/80 (80.0%), 0 extra | 73/80 (91.2%), 0 extra |
| installment_max | 2/66 (3.0%), 0 extra | 0/66 (0.0%), 0 extra | 55/66 (83.3%), 1 extra | 52/66 (78.8%), 0 extra | 56/66 (84.8%), 0 extra |
| cadence | 2/67 (3.0%), 0 extra | 0/67 (0.0%), 0 extra | 56/67 (83.6%), 0 extra | 52/67 (77.6%), 0 extra | 56/67 (83.6%), 0 extra |
| handover_by | 4/78 (5.1%), 0 extra | 0/78 (0.0%), 0 extra | 71/78 (91.0%), 0 extra | 70/78 (89.7%), 0 extra | 73/78 (93.6%), 0 extra |
| wants_visit | 3/63 (4.8%), 0 extra | 0/63 (0.0%), 0 extra | 49/63 (77.8%), 0 extra | 45/63 (71.4%), 0 extra | 55/63 (87.3%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
