# Qualification benchmark

**Post-fix replay.** The [initial run](qualification-initial.md) preceded inspection of the first 30 scripts and an opt-out correction. The first 30 informed development. The remaining 30 were reserved for a follow-up check after the initial aggregate scores were known. One previously captured opt-out was removed before replay. Group totals include that original call.

Each pipeline replayed the same 60 synthetic conversations (148 buyer turns) with the current opt-out detector. Model calls used the same frozen gemini-3.7-flash + gemini-3-flash-preview replies across 142 distinct eligible histories with 5 recorded retries. The Phase 12 hybrid is the prior control. Questions may differ across pipelines. Buyer messages are fixed, with no dynamic buyer simulation.

Gemini processed 8 groups with 35552 tokens across completed responses. gemini-3.7-flash handled 7 of 8 groups. gemini-3-flash-preview handled 1 of 8 groups. Each group contained independent histories, with at most one turn per conversation. Grouping can affect model output. Per-turn cost and live request latency cannot be inferred from this run.

| Measure | Rules | Gemini | Phase 12 hybrid | Phase 13 hybrid |
|---|---:|---:|---:|---:|
| Correct final action | 15/60 (25.0%) | 16/60 (26.7%) | 16/60 (26.7%) | 30/60 (50.0%) |
| Ready recall | 0/15 (0.0%) | 0/15 (0.0%) | 0/15 (0.0%) | 5/15 (33.3%) |
| False ready | 0 | 0 | 0 | 0 |
| Opt-out recall | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| Final reviews | 47 | 53 | 53 | 39 |
| Recovered after review | 0/23 (0.0%) | 0/36 (0.0%) | 0/33 (0.0%) | 1/23 (4.3%) |
| Financial fields | 80/328 (24.4%) | 25/328 (7.6%) | 225/328 (68.6%) | 230/328 (70.1%) |
| Exact installment and cadence | 16/60 (26.7%) | 1/60 (1.7%) | 52/60 (86.7%) | 48/60 (80.0%) |
| Useful questions | 1/39 (2.6%) | 1/15 (6.7%) | 7/24 (29.2%) | 31/42 (73.8%) |
| Correct contextual answers | 0/0 (unscored) | 0/0 (unscored) | 1/1 (100.0%) | 12/12 (100.0%) |
| Correct on Phase 12 initial reviews | 0/33 (0.0%) | 0/33 (0.0%) | 0/33 (0.0%) | 10/33 (30.3%) |
| Correct action using only gemini-3.7-flash | 13/43 (30.2%) | 14/43 (32.6%) | 14/43 (32.6%) | 23/43 (53.5%) |
| Correct action on cases 31–60 | 7/30 (23.3%) | 8/30 (26.7%) | 8/30 (26.7%) | 8/30 (26.7%) |
| Ready recall on cases 31–60 | 0/9 (0.0%) | 0/9 (0.0%) | 0/9 (0.0%) | 0/9 (0.0%) |
| False ready on cases 31–60 | 0 | 0 | 0 | 0 |
| Recovered after review on cases 31–60 | 0/15 (0.0%) | 0/21 (0.0%) | 0/17 (0.0%) | 0/15 (0.0%) |
| Correct action in Egyptian Arabic | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) | 10/20 (50.0%) |
| Correct action in English | 5/20 (25.0%) | 5/20 (25.0%) | 5/20 (25.0%) | 11/20 (55.0%) |
| Correct action in Mixed | 5/20 (25.0%) | 6/20 (30.0%) | 6/20 (30.0%) | 9/20 (45.0%) |
| district | 78/135 (57.8%), 0 extra | 35/135 (25.9%), 0 extra | 127/135 (94.1%), 0 extra | 103/135 (76.3%), 0 extra |
| bedrooms | 53/132 (40.2%), 0 extra | 32/132 (24.2%), 0 extra | 128/132 (97.0%), 0 extra | 103/132 (78.0%), 0 extra |
| price_max | 17/113 (15.0%), 0 extra | 15/113 (13.3%), 0 extra | 57/113 (50.4%), 0 extra | 70/113 (61.9%), 0 extra |
| down_max | 29/93 (31.2%), 0 extra | 6/93 (6.5%), 0 extra | 62/93 (66.7%), 0 extra | 64/93 (68.8%), 0 extra |
| installment_max | 16/60 (26.7%), 0 extra | 1/60 (1.7%), 0 extra | 52/60 (86.7%), 0 extra | 48/60 (80.0%), 0 extra |
| cadence | 18/62 (29.0%), 0 extra | 3/62 (4.8%), 0 extra | 54/62 (87.1%), 0 extra | 48/62 (77.4%), 0 extra |
| handover_by | 4/57 (7.0%), 0 extra | 0/57 (0.0%), 0 extra | 18/57 (31.6%), 0 extra | 37/57 (64.9%), 0 extra |
| wants_visit | 15/49 (30.6%), 0 extra | 6/49 (12.2%), 0 extra | 10/49 (20.4%), 0 extra | 31/49 (63.3%), 0 extra |
| Requested turns | 0 | 142 | 107 | 46 |
| Parsed replies | 0 | 142 | 107 | 46 |
| Rejected replies | 0 | 105 | 0 | 0 |
| Incomplete replies | 0 | 0 | 85 | 43 |
| Timeouts | 0 | 0 | 0 | 0 |
| Tokens | 0 | unknown | unknown | unknown |

Ready and opt-out recall use expected final actions. False ready counts incorrect final ready decisions. Recovery measures correct final actions after initial review in multi-turn cases with a target other than review or stopped.

A useful question asks for missing information that the next gold label supplies and the pipeline confirms exactly. Payment questions require both amount and cadence. Only questions with a following turn count. Contextual accuracy applies this test to short answers interpreted using the preceding question.

Field scores count exact matches on known cumulative labels and extras on absent labels. Financial accuracy pools total price, down payment, installment and cadence.

Requested turns count each pipeline independently. Failed calls remain in the scores. Token counts cover final attempts and are unknown for missing usage. These scores describe the replay including any failures, with no estimate of production performance.

The common comparison uses eligible conversations that Phase 12 initially sent to review. A correct final action here can reflect avoiding a review or recovering from one. Each pipeline's own recovery rate uses its own initial reviews, so the denominators differ.
