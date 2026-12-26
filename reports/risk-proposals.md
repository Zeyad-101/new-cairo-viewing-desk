# Gemini suggestions before validation

This offline audit covers 101 eligible buyer histories from the [risk replay](risk.md) using gemini-3.5-flash-lite. Each field must appear once in the reply, pass the type check and quote an exact substring of the latest buyer message.

| Field | Matched new or changed values | Proposals | Wrong value | Extra |
|---|---:|---:|---:|---:|
| district | 57/57 (100.0%) | 57 | 0 | 0 |
| bedrooms | 55/55 (100.0%) | 55 | 0 | 0 |
| price_max | 45/47 (95.7%) | 45 | 0 | 0 |
| down_max | 43/45 (95.6%) | 44 | 1 | 0 |
| installment_max | 40/41 (97.6%) | 40 | 0 | 0 |
| cadence | 40/40 (100.0%) | 41 | 0 | 0 |
| handover_by | 43/43 (100.0%) | 43 | 0 | 0 |
| wants_visit | 38/38 (100.0%) | 38 | 0 | 0 |
| Total | 361/366 (98.6%) | 363 | 1 | 0 |

Coverage counts each newly supplied or revised reference value on the turn it first appears or changes. The main evaluation also scores retained values on subsequent turns. Their denominators differ.

The last three columns include repeated proposals, even when the model flags uncertainty. Wrong values disagree with the cumulative reference. Extras have no reference value for that field on that turn. A matching quote can still refer to another person or payment. These suggestions remain unverified and cannot authorize a viewing.

## Correct values in the profile on the same turns

| Pipeline | Matched new or changed values |
|---|---:|
| Rules | 87/366 (23.8%) |
| Gemini | 29/366 (7.9%) |
| Phase 14 hybrid | 277/366 (75.7%) |
| Phase 15 hybrid | 328/366 (89.6%) |
