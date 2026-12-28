# Recognizing buyers who qualify for a viewing in Egyptian Arabic (development replay)

Five policies replayed the same 100 synthetic conversations and 138 buyer messages. Rules ran offline. Gemini and all hybrids shared one [prompt](../prompts/qualify.txt) capture from gemini-3.1-flash-lite covering 132 eligible histories in 151 recorded attempts, including 19 retries. See the [paired predictions](meaning_intent_replay.json).

## What changed in the buyer profiles?

Each field counts once per buyer turn, including turns held for review. Gains count correct values Phase 21 missed. Losses count correct values Phase 21 retained that the other policy missed. Wrong values disagree with a known label. Unsupported values have no label. Missing values count against accuracy.

| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |
|---|---:|---:|---:|---:|---:|
| Rules | 164/927 | 21 | 528 | 0 | 1 |
| Gemini with strict validation | 20/927 | 0 | 651 | 0 | 0 |
| Phase 20 hybrid | 706/927 | 35 | 0 | 0 | 3 |
| Phase 21 hybrid | 671/927 | 0 | 0 | 0 | 1 |
| AI-led hybrid | 745/927 | 183 | 109 | 0 | 0 |

## Where reviewed conversations ended

Each conversation that entered review before the final turn counts once. Opt-outs are excluded. Correct exits match the expected final action.

| Policy | Correct exits | Incorrect exits | Still held |
|---|---:|---:|---:|
| Rules | 0 | 0 | 18 |
| Gemini with strict validation | 0 | 0 | 33 |
| Phase 20 hybrid | 0 | 0 | 22 |
| Phase 21 hybrid | 0 | 0 | 22 |
| AI-led hybrid | 0 | 0 | 13 |

## Decisions, safety and usage

Avoided and new review counts use Phase 21 as the reference.

| Measure | Rules | Gemini with strict validation | Phase 20 hybrid | Phase 21 hybrid | AI-led hybrid |
|---|---:|---:|---:|---:|---:|
| Correct final action | 29/100 (29.0%) | 30/100 (30.0%) | 42/100 (42.0%) | 42/100 (42.0%) | 65/100 (65.0%) |
| Ready recall | 0/34 (0.0%) | 0/34 (0.0%) | 5/34 (14.7%) | 5/34 (14.7%) | 18/34 (52.9%) |
| False ready | 0 | 0 | 1 | 1 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 69 | 94 | 80 | 80 | 59 |
| Recovered after review | 0/12 (0.0%) | 0/24 (0.0%) | 0/15 (0.0%) | 0/15 (0.0%) | 0/9 (0.0%) |
| Financial fields | 55/451 (12.2%) | 7/451 (1.6%) | 292/451 (64.7%) | 270/451 (59.9%) | 326/451 (72.3%) |
| Exact installment and cadence | 18/103 (17.5%) | 0/103 (0.0%) | 69/103 (67.0%) | 61/103 (59.2%) | 80/103 (77.7%) |
| Useful questions | 2/19 (10.5%) | 0/2 (0.0%) | 9/15 (60.0%) | 9/15 (60.0%) | 16/24 (66.7%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Requested turns | 0 | 132 | 125 | 125 | 116 |
| Grounded model turns | 0 | 0 | 29 | 29 | 67 |
| Parsed replies | 0 | 132 | 125 | 125 | 116 |
| Rejected replies | 0 | 128 | 0 | 0 | 0 |
| Incomplete replies | 0 | 0 | 96 | 96 | 49 |
| Timeouts | 0 | 0 | 0 | 0 | 0 |
| Tokens | 0 | 117017 | 111938 | 111938 | 103695 |
| Correct on Phase 21 initial reviews | 0/15 (0.0%) | 0/15 (0.0%) | 0/15 (0.0%) | 0/15 (0.0%) | 5/15 (33.3%) |
| Required reviews retained | 19/24 (79.2%) | 24/24 (100.0%) | 23/24 (95.8%) | 23/24 (95.8%) | 24/24 (100.0%) |
| Reviews avoided with correct action | 4 | 0 | 0 | 0 | 25 |
| Reviews avoided with incorrect action | 18 | 0 | 0 | 0 | 0 |
| New reviews relative to Phase 21 | 11 | 14 | 0 | 0 | 4 |
| Clarification prompts | 0 | 0 | 0 | 0 | 0 |
| Model calls before retries | 0 | 132 | 125 | 125 | 116 |
| Clarifications resolved on the next turn | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) |
| Correct action in Egyptian Arabic | 29/100 (29.0%) | 30/100 (30.0%) | 42/100 (42.0%) | 42/100 (42.0%) | 65/100 (65.0%) |
| district | 54/132 (40.9%), 0 extra | 5/132 (3.8%), 0 extra | 132/132 (100.0%), 0 extra | 132/132 (100.0%), 0 extra | 120/132 (90.9%), 0 extra |
| bedrooms | 21/131 (16.0%), 0 extra | 5/131 (3.8%), 0 extra | 115/131 (87.8%), 0 extra | 115/131 (87.8%), 0 extra | 115/131 (87.8%), 0 extra |
| price_max | 9/127 (7.1%), 0 extra | 2/127 (1.6%), 0 extra | 81/127 (63.8%), 0 extra | 80/127 (63.0%), 0 extra | 86/127 (67.7%), 0 extra |
| down_max | 10/117 (8.5%), 0 extra | 5/117 (4.3%), 0 extra | 73/117 (62.4%), 0 extra | 68/117 (58.1%), 0 extra | 80/117 (68.4%), 0 extra |
| installment_max | 18/104 (17.3%), 0 extra | 0/104 (0.0%), 0 extra | 69/104 (66.3%), 0 extra | 61/104 (58.7%), 0 extra | 80/104 (76.9%), 0 extra |
| cadence | 18/103 (17.5%), 0 extra | 0/103 (0.0%), 0 extra | 69/103 (67.0%), 0 extra | 61/103 (59.2%), 0 extra | 80/103 (77.7%), 0 extra |
| handover_by | 24/125 (19.2%), 0 extra | 3/125 (2.4%), 0 extra | 103/125 (82.4%), 0 extra | 100/125 (80.0%), 0 extra | 109/125 (87.2%), 0 extra |
| wants_visit | 10/88 (11.4%), 1 extra | 0/88 (0.0%), 0 extra | 64/88 (72.7%), 3 extra | 54/88 (61.4%), 1 extra | 75/88 (85.2%), 0 extra |

Recovery counts correct final actions on multi-turn cases initially sent to review where the target was neither review nor stopped. Each pipeline has its own denominator. The shared comparison fixes that subset using Phase 21, so avoiding review can also count.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial scores pool price, down payment, installment and cadence. Useful questions ask for missing information supplied and correctly captured on the next turn. Payment answers need both amount and cadence. Contextual answers use this test on replies interpreted in context.

Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.

Clarification scores include only prompts followed by a buyer turn. The reply must supply the missing value correctly without entering review or stopping. Unlabeled amounts require a newly confirmed financial role. The useful-question row counts only questions with a known target field.
