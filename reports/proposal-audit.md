# Gemini suggestions before validation

This offline audit covers 103 eligible buyer histories from the [transfer replay](transfer.md) using gemini-3.5-flash-lite. Each field must appear once in the reply, pass the type check and quote an exact substring of the latest buyer message.

| Field | Matched new or changed values | Proposals | Wrong value | Extra |
|---|---:|---:|---:|---:|
| district | 51/51 (100.0%) | 51 | 0 | 0 |
| bedrooms | 48/48 (100.0%) | 48 | 0 | 0 |
| price_max | 43/46 (93.5%) | 44 | 1 | 0 |
| down_max | 38/41 (92.7%) | 39 | 1 | 0 |
| installment_max | 39/40 (97.5%) | 39 | 0 | 0 |
| cadence | 37/37 (100.0%) | 38 | 0 | 0 |
| handover_by | 37/38 (97.4%) | 38 | 1 | 0 |
| wants_visit | 36/37 (97.3%) | 36 | 0 | 0 |
| Total | 329/338 (97.3%) | 333 | 3 | 0 |

Coverage counts each newly supplied or revised reference value on the turn it first appears or changes. The main evaluation also scores retained values on subsequent turns. Their denominators differ.

The last three columns include repeated proposals, even when the model flags uncertainty. Wrong values disagree with the cumulative reference. Extras have no reference value for that field on that turn. A matching quote can still refer to another person or payment. These suggestions remain unverified and cannot authorize a viewing.
