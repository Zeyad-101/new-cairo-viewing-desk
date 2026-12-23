# Recovery benchmark

The 120 synthetic conversations contain 220 buyer turns. Both model pipelines replayed the same captured gemini-3.5-flash-lite proposals. The capture covered 209 distinct eligible histories with 78 recorded retries.

For a direct comparison, the previous hybrid used the same messages, stop detector and model replies. Its whole-turn validation and review hold produced 33/120 (27.5%) correct actions and 5/84 (6.0%) correct payment pairs.

| Pipeline | Correct action | Exact installment and cadence | False ready | Reviews | Recovered |
|---|---:|---:|---:|---:|---:|
| Rules | 41/120 (34.2%) | 17/84 (20.2%) | 0 | 90 | 0/30 (0.0%) |
| Gemini | 31/120 (25.8%) | 4/84 (4.8%) | 0 | 107 | 0/50 (0.0%) |
| Hybrid | 31/120 (25.8%) | 50/84 (59.5%) | 0 | 107 | 0/46 (0.0%) |

False ready counts incorrect final ready decisions. Recovery counts correct final actions among multi-turn conversations initially routed to review whose expected final action was neither review nor stopped.

## Final action by language

| Pipeline | Egyptian Arabic | English | Mixed |
|---|---:|---:|---:|
| Rules | 10/40 (25.0%) | 15/40 (37.5%) | 16/40 (40.0%) |
| Gemini | 8/40 (20.0%) | 11/40 (27.5%) | 12/40 (30.0%) |
| Hybrid | 8/40 (20.0%) | 11/40 (27.5%) | 12/40 (30.0%) |

## Confirmed fields

Each cell shows exact agreement on known values, followed by extra values on absent labels. Payment pairs require both values on the same cumulative turn.

| Field | Rules | Gemini | Hybrid |
|---|---:|---:|---:|
| district | 66/127 (52.0%), 0 extra | 30/127 (23.6%), 0 extra | 119/127 (93.7%), 2 extra |
| bedrooms | 58/140 (41.4%), 0 extra | 33/140 (23.6%), 0 extra | 133/140 (95.0%), 0 extra |
| price_max | 24/114 (21.1%), 0 extra | 12/114 (10.5%), 0 extra | 56/114 (49.1%), 0 extra |
| down_max | 26/110 (23.6%), 0 extra | 11/110 (10.0%), 0 extra | 67/110 (60.9%), 0 extra |
| installment_max | 20/88 (22.7%), 0 extra | 4/88 (4.5%), 0 extra | 50/88 (56.8%), 0 extra |
| cadence | 18/88 (20.5%), 0 extra | 4/88 (4.5%), 0 extra | 51/88 (58.0%), 0 extra |
| handover_by | 10/78 (12.8%), 0 extra | 2/78 (2.6%), 0 extra | 26/78 (33.3%), 0 extra |
| wants_visit | 40/110 (36.4%), 0 extra | 10/110 (9.1%), 0 extra | 23/110 (20.9%), 0 extra |

## Provider use and validation

| Pipeline | Requests | Parsed replies | Rejected replies | Incomplete replies | Timeouts | Tokens |
|---|---:|---:|---:|---:|---:|---:|
| Rules | 0 | 0 | 0 | 0 | 0 | 0 |
| Gemini | 209 | 208 | 173 | 0 | 0 | unknown |
| Hybrid | 166 | 166 | 0 | 148 | 0 | 95152 |

Requests count turns each pipeline would send independently. Rejections count parsed replies rejected in full. Incomplete replies triggered hybrid review and may retain supported facts. Timeouts and tokens cover final attempts. Failed turns remain in the scores.
