# Qualification benchmark

Each pipeline replayed the same 60 synthetic conversations (148 buyer turns) with the current opt-out detector. Model calls used the same frozen gemini-3.7-flash + gemini-3-flash-preview replies across 143 distinct eligible histories with 5 recorded retries. The Phase 12 hybrid is the prior control. Questions may differ across pipelines. Buyer messages are fixed, with no dynamic buyer simulation.

Gemini processed 8 groups with 35552 tokens across completed responses. gemini-3.7-flash handled 7 of 8 groups. gemini-3-flash-preview handled 1 of 8 groups. Each group contained independent histories, with at most one turn per conversation. Grouping can affect model output. Per-turn cost and live request latency cannot be inferred from this run.

| Measure | Rules | Gemini | Phase 12 hybrid | Phase 13 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 14/60 (23.3%) | 15/60 (25.0%) | 15/60 (25.0%) | 15/60 (25.0%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 0/15 (0.0%) | 0/15 (0.0%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 5/6 (83.3%) | 5/6 (83.3%) | 5/6 (83.3%) | 5/6 (83.3%) |
| Final reviews | 48 | 54 | 54 | 54 |
| Recovered after review | 0/23 (0.0%) | 0/36 (0.0%) | 0/33 (0.0%) | 0/32 (0.0%) |
| Financial fields | 80/328 (24.4%) | 25/328 (7.6%) | 225/328 (68.6%) | 226/328 (68.9%) |
| Exact installment and cadence | 16/60 (26.7%) | 1/60 (1.7%) | 52/60 (86.7%) | 51/60 (85.0%) |
| Useful questions | 1/39 (2.6%) | 1/15 (6.7%) | 7/24 (29.2%) | 8/26 (30.8%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 1/1 (100.0%) | 2/2 (100.0%) |
| Correct on Phase 12 initial reviews | 0/33 (0.0%) | 0/33 (0.0%) | 0/33 (0.0%) | 0/33 (0.0%) |
| Correct action using only gemini-3.7-flash | 13/43 (30.2%) | 14/43 (32.6%) | 14/43 (32.6%) | 14/43 (32.6%) |
| Correct action in Egyptian Arabic | 4/20 (20.0%) | 4/20 (20.0%) | 4/20 (20.0%) | 4/20 (20.0%) |
| Correct action in English | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) |
| Correct action in Mixed | 5/20 (25.0%) | 6/20 (30.0%) | 6/20 (30.0%) | 6/20 (30.0%) |
| district | 78/135 (57.8%), 0 extra | 35/135 (25.9%), 0 extra | 127/135 (94.1%), 0 extra | 123/135 (91.1%), 0 extra |
| bedrooms | 53/132 (40.2%), 0 extra | 32/132 (24.2%), 0 extra | 128/132 (97.0%), 0 extra | 124/132 (93.9%), 0 extra |
| price_max | 17/113 (15.0%), 0 extra | 15/113 (13.3%), 0 extra | 57/113 (50.4%), 0 extra | 60/113 (53.1%), 0 extra |
| down_max | 29/93 (31.2%), 0 extra | 6/93 (6.5%), 0 extra | 62/93 (66.7%), 0 extra | 62/93 (66.7%), 0 extra |
| installment_max | 16/60 (26.7%), 0 extra | 1/60 (1.7%), 0 extra | 52/60 (86.7%), 0 extra | 51/60 (85.0%), 0 extra |
| cadence | 18/62 (29.0%), 0 extra | 3/62 (4.8%), 0 extra | 54/62 (87.1%), 0 extra | 53/62 (85.5%), 0 extra |
| handover_by | 4/57 (7.0%), 0 extra | 0/57 (0.0%), 0 extra | 18/57 (31.6%), 0 extra | 20/57 (35.1%), 0 extra |
| wants_visit | 15/49 (30.6%), 0 extra | 6/49 (12.2%), 0 extra | 10/49 (20.4%), 0 extra | 10/49 (20.4%), 0 extra |
| Requested turns | 0 | 143 | 108 | 92 |
| Parsed replies | 0 | 143 | 108 | 92 |
| Rejected replies | 0 | 106 | 0 | 0 |
| Incomplete replies | 0 | 0 | 86 | 81 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | unknown | unknown | unknown |

Ready and opt-out recall use expected final actions. False ready counts incorrect final ready decisions. Recovery measures correct final actions after initial review in multi-turn cases with a target other than review or stopped.

A useful question asks for missing information that the next gold label supplies and the pipeline confirms exactly. Payment questions require both amount and cadence. Only questions with a following turn count. Contextual accuracy applies this test to short answers interpreted using the preceding question.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial accuracy pools total price, down payment, installment and cadence.

Requested turns count each pipeline independently. Failed calls remain in the scores. Token counts cover final attempts and are unknown for missing usage. These scores describe the replay including any failures, with no estimate of production performance.

The common comparison uses eligible conversations that Phase 12 initially sent to review. A correct final action here can reflect avoiding a review or recovering from one. Each pipeline's own recovery rate uses its own initial reviews, so the denominators differ.
