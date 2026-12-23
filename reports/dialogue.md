# Dialogue benchmark

**Interim results.** Captured 232/257 histories. Excluded 12 entire conversations with missing histories from every column. This subset follows capture order and may be biased. Rules scored 38/120 (31.7%) on the full dataset. The [prediction file](dialogue.json) lists excluded IDs.

Each pipeline replayed the same 108 synthetic conversations (244 buyer turns) with the current opt-out detector. Model calls used the same frozen gemini-3.5-flash-lite replies across 230 distinct eligible histories with 65 recorded retries. The Phase 11 hybrid is the prior control. Questions may differ across pipelines. Buyer messages are fixed, with no dynamic buyer simulation.

| Measure | Rules | Gemini | Phase 11 hybrid | Dialogue hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 33/108 (30.6%) | 30/108 (27.8%) | 32/108 (29.6%) | 34/108 (31.5%) |
| Ready recall | 0/27 (0.0%) | 0/27 (0.0%) | 1/27 (3.7%) | 2/27 (7.4%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 14/14 (100.0%) | 14/14 (100.0%) | 14/14 (100.0%) | 14/14 (100.0%) |
| Final reviews | 83 | 93 | 91 | 89 |
| Recovered after review | 0/32 (0.0%) | 0/54 (0.0%) | 0/47 (0.0%) | 0/47 (0.0%) |
| Financial fields | 100/516 (19.4%) | 56/516 (10.9%) | 269/516 (52.1%) | 276/516 (53.5%) |
| Exact installment and cadence | 21/98 (21.4%) | 11/98 (11.2%) | 62/98 (63.3%) | 62/98 (63.3%) |
| Useful questions | 7/51 (13.7%) | 3/23 (13.0%) | 9/34 (26.5%) | 20/42 (47.6%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 0/0 (unscored) | 9/9 (100.0%) |
| Correct action in Egyptian Arabic | 11/36 (30.6%) | 9/36 (25.0%) | 10/36 (27.8%) | 10/36 (27.8%) |
| Correct action in English | 12/36 (33.3%) | 10/36 (27.8%) | 11/36 (30.6%) | 12/36 (33.3%) |
| Correct action in Mixed | 10/36 (27.8%) | 11/36 (30.6%) | 11/36 (30.6%) | 12/36 (33.3%) |
| district | 111/203 (54.7%), 0 extra | 48/203 (23.6%), 0 extra | 190/203 (93.6%), 0 extra | 190/203 (93.6%), 0 extra |
| bedrooms | 72/197 (36.5%), 0 extra | 34/197 (17.3%), 0 extra | 180/197 (91.4%), 0 extra | 187/197 (94.9%), 0 extra |
| price_max | 28/174 (16.1%), 0 extra | 20/174 (11.5%), 0 extra | 79/174 (45.4%), 0 extra | 81/174 (46.6%), 0 extra |
| down_max | 27/140 (19.3%), 0 extra | 14/140 (10.0%), 0 extra | 66/140 (47.1%), 0 extra | 71/140 (50.7%), 0 extra |
| installment_max | 24/101 (23.8%), 0 extra | 11/101 (10.9%), 0 extra | 62/101 (61.4%), 0 extra | 62/101 (61.4%), 0 extra |
| cadence | 21/101 (20.8%), 0 extra | 11/101 (10.9%), 0 extra | 62/101 (61.4%), 0 extra | 62/101 (61.4%), 0 extra |
| handover_by | 10/97 (10.3%), 0 extra | 0/97 (0.0%), 0 extra | 44/97 (45.4%), 0 extra | 44/97 (45.4%), 0 extra |
| wants_visit | 25/92 (27.2%), 0 extra | 4/92 (4.3%), 0 extra | 19/92 (20.7%), 0 extra | 21/92 (22.8%), 0 extra |
| Requested turns | 0 | 230 | 176 | 170 |
| Parsed replies | 0 | 230 | 176 | 170 |
| Rejected replies | 0 | 189 | 0 | 0 |
| Incomplete replies | 0 | 0 | 146 | 140 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | 121635 | 94936 | 92546 |

Ready and opt-out recall use expected final actions. False ready counts incorrect final ready decisions. Recovery measures correct final actions after initial review in multi-turn cases with a target other than review or stopped.

A useful question asks for missing information that the next gold label supplies and the pipeline confirms exactly. Payment questions require both amount and cadence. Only questions with a following turn count. Contextual accuracy applies this test to short answers interpreted using the preceding question.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial accuracy pools total price, down payment, installment and cadence.

Requested turns count each pipeline independently. Failed calls remain in the scores. Token counts cover final attempts and are unknown for missing usage. These scores describe the replay including any failures, with no estimate of production performance.
