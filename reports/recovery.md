# Recovery benchmark

This is a follow-up replay after inspecting the first results. The [independent first pass](https://github.com/Zeyad-101/new-cairo-viewing-desk/blob/7587c49116e81a0b1dcf06463b41c751dbe118b7/reports/recovery.md) includes four opt-outs missed by the original detector. The revised detector filters them before extraction. Clarification and validation rules also changed. These scores measure regression performance on known examples.

The 120 synthetic conversations contain 220 buyer turns. Both model pipelines replayed the same captured gemini-3.5-flash-lite proposals. The capture covered 205 distinct eligible histories with 78 recorded retries.

For a direct comparison, the previous hybrid used the same messages, stop detector and model replies. Its whole-turn validation and review hold produced 37/120 (30.8%) correct actions and 5/84 (6.0%) correct payment pairs.

| Pipeline | Correct action | Exact installment and cadence | False ready | Reviews | Recovered |
|---|---:|---:|---:|---:|---:|
| Rules | 45/120 (37.5%) | 17/84 (20.2%) | 0 | 86 | 0/30 (0.0%) |
| Gemini | 35/120 (29.2%) | 4/84 (4.8%) | 0 | 103 | 0/50 (0.0%) |
| Hybrid | 37/120 (30.8%) | 54/84 (64.3%) | 0 | 101 | 2/45 (4.4%) |

False ready counts incorrect final ready decisions. Recovery counts correct final actions among multi-turn conversations initially routed to review whose expected final action was neither review nor stopped.

## Final action by language

| Pipeline | Egyptian Arabic | English | Mixed |
|---|---:|---:|---:|
| Rules | 13/40 (32.5%) | 16/40 (40.0%) | 16/40 (40.0%) |
| Gemini | 11/40 (27.5%) | 12/40 (30.0%) | 12/40 (30.0%) |
| Hybrid | 11/40 (27.5%) | 14/40 (35.0%) | 12/40 (30.0%) |

## Confirmed fields

Each cell shows exact agreement on known values, followed by extra values on absent labels. Payment pairs require both values on the same cumulative turn.

| Field | Rules | Gemini | Hybrid |
|---|---:|---:|---:|
| district | 66/127 (52.0%), 0 extra | 30/127 (23.6%), 0 extra | 119/127 (93.7%), 2 extra |
| bedrooms | 58/140 (41.4%), 0 extra | 33/140 (23.6%), 0 extra | 133/140 (95.0%), 0 extra |
| price_max | 24/114 (21.1%), 0 extra | 12/114 (10.5%), 0 extra | 64/114 (56.1%), 0 extra |
| down_max | 26/110 (23.6%), 0 extra | 11/110 (10.0%), 0 extra | 68/110 (61.8%), 0 extra |
| installment_max | 20/88 (22.7%), 0 extra | 4/88 (4.5%), 0 extra | 54/88 (61.4%), 0 extra |
| cadence | 18/88 (20.5%), 0 extra | 4/88 (4.5%), 0 extra | 55/88 (62.5%), 0 extra |
| handover_by | 10/78 (12.8%), 0 extra | 2/78 (2.6%), 0 extra | 43/78 (55.1%), 1 extra |
| wants_visit | 40/110 (36.4%), 0 extra | 10/110 (9.1%), 0 extra | 28/110 (25.5%), 0 extra |

## Provider use and validation

| Pipeline | Requests | Parsed replies | Rejected replies | Incomplete replies | Timeouts | Tokens |
|---|---:|---:|---:|---:|---:|---:|
| Rules | 0 | 0 | 0 | 0 | 0 | 0 |
| Gemini | 205 | 204 | 169 | 0 | 0 | unknown |
| Hybrid | 162 | 162 | 0 | 139 | 0 | 93568 |

Requests count turns each pipeline would send independently. Rejections count parsed replies rejected in full. Incomplete replies triggered hybrid review and may retain supported facts. Timeouts and tokens cover final attempts. Failed turns remain in the scores.
