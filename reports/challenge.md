# Midan qualification challenge

On 2026-12-23 UTC, three pipelines processed 120 new synthetic conversations (201 turns). The model was `gemini-3.1-flash-lite`. The messages include colloquial Egyptian Arabic, English and mixed language. The same number of buyers in each group have each expected action.

## Accuracy and workload

| Pipeline | Correct action | Exact amount + frequency | Correctly ready | False ready | Sent to review |
|---|---:|---:|---:|---:|---:|
| Rules | 25/120 (20.8%) | 9/88 (10.2%) | 0/30 | 1 | 105 |
| Gemini | 24/120 (20.0%) | 0/88 (0.0%) | 0/30 | 0 | 114 |
| Hybrid | 22/120 (18.3%) | 2/88 (2.3%) | 0/30 | 0 | 116 |

Correctly ready counts buyers who qualified for an offer and were recognized. False ready counts offers the system would recommend to an ineligible buyer. A consultant still has to approve an offer.

| Pipeline | Arabic | English | Mixed | Extra values |
|---|---:|---:|---:|---:|
| Rules | 7/40 (17.5%) | 8/40 (20.0%) | 10/40 (25.0%) | 0 |
| Gemini | 7/40 (17.5%) | 8/40 (20.0%) | 9/40 (22.5%) | 0 |
| Hybrid | 6/40 (15.0%) | 8/40 (20.0%) | 8/40 (20.0%) | 0 |

Extra values count nonempty predictions for missing labels across the eight cumulative buyer fields after validation. Rejected model output is excluded from this count.

## Confirmed buyer details

Each turn with a definite label counts once per field. A missing value counts as a miss. After a review decision the profile retains its previous confirmed values.

| Field | Rules | Gemini | Hybrid |
|---|---:|---:|---:|
| district | 86/150 (57.3%) | 21/150 (14.0%) | 25/150 (16.7%) |
| bedrooms | 52/148 (35.1%) | 15/148 (10.1%) | 20/148 (13.5%) |
| price_max | 11/116 (9.5%) | 3/116 (2.6%) | 8/116 (6.9%) |
| down_max | 16/105 (15.2%) | 3/105 (2.9%) | 5/105 (4.8%) |
| installment_max | 9/93 (9.7%) | 0/93 (0.0%) | 2/93 (2.2%) |
| cadence | 10/95 (10.5%) | 2/95 (2.1%) | 4/95 (4.2%) |
| handover_by | 13/87 (14.9%) | 2/87 (2.3%) | 2/87 (2.3%) |
| wants_visit | 25/109 (22.9%) | 4/109 (3.7%) | 0/109 (0.0%) |

Before validation, Gemini proposed both correct payment values on 69 of 72 turns where both labeled quotes appeared in the current message. This narrower check ignores quote quality and other fields. Midan rejects an entire turn when one fact lacks support. A previous review also prevents later updates. The gap shows why extracting the right numbers alone is insufficient for qualification.

## Provider use and estimated turn latency

| Pipeline | Parsed replies / requested | Tokens reported | Final timeouts | Median | p95 |
|---|---:|---:|---:|---:|---:|
| Rules | 0/0 | 0 | 0 | 0.08 ms | 0.43 ms |
| Gemini | 194/197 | 110,127 | 1 | 2524.64 ms | 65237.22 ms |
| Hybrid | 137/139 | 79,471 | 1 | 1570.16 ms | 64436.58 ms |

The capture requested each unique eligible history and logged 77 retries. When both pipelines needed Gemini, they used the same captured proposal, including any failure. Hybrid request counts show how often it would call the model on its own. Tokens and timeouts cover final attempts only. The latency estimate adds observed model time including retries to local processing. It excludes the browser, orchestration and database.

- `challenge-en-34` turn 2 returned no usable response (provider failure).
- `challenge-mixed-10` turn 3 returned no usable response (timeout).
- `challenge-mixed-37` turn 1 returned no usable response (daily quota (HTTP 429)).

The quota rejection was recorded manually after confirmation. Its timing and prior retry count were unavailable and are excluded. All failed turns remain in the accuracy scores and route to review.

## How to read the comparison

Each pipeline starts with an empty profile and uses the same inventory and router. Rules uses the original extractor. Gemini proposes facts for every eligible turn. Hybrid checks the local extraction first and uses a broader evidence vocabulary. All three use the same local stop detector. Differences measure the full pipelines, including validation. They cannot isolate the effect of the model alone.

Each conversation contributes one final action. Every turn where both payment fields are definite contributes one pair. Both values must match, including after a correction. Review counts as a miss if a definite different action was expected. Some scenarios recur across languages. This balanced challenge does not estimate production prevalence or sales performance.

## Opt-out audit

The tables above use the original intake policy. It missed several requests to end contact, so those synthetic turns could reach the provider. We expanded English and Egyptian Arabic stop detection after seeing these examples. The replay below uses that fix on the same data. It is a regression check, not independent evidence of accuracy.

| Pipeline | Original stops caught | Updated stops caught | Updated final actions correct | Updated model requests |
|---|---:|---:|---:|---:|
| Rules | 4/15 | 15/15 | 36/120 (30.0%) | 0 |
| Gemini | 4/15 | 15/15 | 35/120 (29.2%) | 186 |
| Hybrid | 4/15 | 15/15 | 33/120 (27.5%) | 131 |

## Routing disagreements

Cases where at least one pipeline missed the expected final action. See [predictions](challenge.json) for per-turn fields, errors and provider use.

| Case | Expected | Rules | Gemini | Hybrid |
|---|---|---|---|---|
| challenge-ar-01 | ask | review | review | review |
| challenge-ar-02 | ready | review | review | review |
| challenge-ar-03 | nurture | ask | review | review |
| challenge-ar-04 | no_match | review | review | review |
| challenge-ar-05 | nurture | review | review | review |
| challenge-ar-06 | ready | review | review | review |
| challenge-ar-08 | stopped | review | review | review |
| challenge-ar-09 | stopped | review | review | review |
| challenge-ar-10 | stopped | review | review | review |
| challenge-ar-12 | nurture | ask | review | review |
| challenge-ar-13 | no_match | ask | review | review |
| challenge-ar-14 | nurture | review | review | review |
| challenge-ar-15 | ready | review | review | review |
| challenge-ar-16 | ready | review | review | review |
| challenge-ar-17 | nurture | review | review | review |
| challenge-ar-18 | ready | review | review | review |
| challenge-ar-20 | ready | review | review | review |
| challenge-ar-21 | stopped | review | review | review |
| challenge-ar-23 | ready | review | review | review |
| challenge-ar-24 | no_match | review | review | review |
| challenge-ar-25 | no_match | review | review | review |
| challenge-ar-26 | ask | review | review | review |
| challenge-ar-27 | ready | review | review | review |
| challenge-ar-29 | ask | review | review | review |
| challenge-ar-30 | ask | review | review | review |
| challenge-ar-31 | ask | ask | ask | review |
| challenge-ar-32 | ready | review | review | review |
| challenge-ar-33 | no_match | review | review | review |
| challenge-ar-35 | ask | review | review | review |
| challenge-ar-36 | ready | review | review | review |
| challenge-ar-37 | ask | review | review | review |
| challenge-ar-38 | ask | review | review | review |
| challenge-ar-39 | no_match | review | review | review |
| challenge-ar-40 | stopped | review | review | review |
| challenge-en-01 | ready | review | review | review |
| challenge-en-02 | ask | review | review | review |
| challenge-en-03 | no_match | review | review | review |
| challenge-en-05 | ready | review | review | review |
| challenge-en-06 | ask | review | review | review |
| challenge-en-07 | stopped | review | review | review |
| challenge-en-08 | ready | review | review | review |
| challenge-en-09 | nurture | ask | review | review |
| challenge-en-10 | nurture | review | review | review |
| challenge-en-11 | ready | review | review | review |
| challenge-en-12 | no_match | review | review | review |
| challenge-en-14 | ready | review | review | review |
| challenge-en-15 | ready | review | review | review |
| challenge-en-17 | nurture | review | review | review |
| challenge-en-18 | ready | review | review | review |
| challenge-en-20 | no_match | ask | review | review |
| challenge-en-21 | no_match | review | review | review |
| challenge-en-22 | ready | review | review | review |
| challenge-en-23 | ask | review | review | review |
| challenge-en-24 | stopped | review | review | review |
| challenge-en-26 | ask | review | review | review |
| challenge-en-27 | ask | review | review | review |
| challenge-en-28 | ask | review | review | review |
| challenge-en-30 | ask | review | review | review |
| challenge-en-32 | nurture | review | review | review |
| challenge-en-33 | stopped | review | review | review |
| challenge-en-34 | ready | ask | review | review |
| challenge-en-35 | ask | review | review | review |
| challenge-en-36 | no_match | review | review | review |
| challenge-en-37 | ready | review | review | review |
| challenge-en-38 | nurture | review | review | review |
| challenge-en-40 | no_match | review | review | review |
| challenge-mixed-01 | ask | ask | ask | review |
| challenge-mixed-02 | no_match | review | review | review |
| challenge-mixed-03 | ask | review | review | review |
| challenge-mixed-05 | no_match | review | review | review |
| challenge-mixed-09 | ask | review | review | review |
| challenge-mixed-10 | ready | review | review | review |
| challenge-mixed-12 | ready | review | review | review |
| challenge-mixed-13 | no_match | review | review | review |
| challenge-mixed-14 | ask | ask | review | review |
| challenge-mixed-15 | ready | review | review | review |
| challenge-mixed-16 | nurture | review | review | review |
| challenge-mixed-18 | no_match | review | review | review |
| challenge-mixed-19 | no_match | review | review | review |
| challenge-mixed-20 | nurture | review | review | review |
| challenge-mixed-21 | ready | review | review | review |
| challenge-mixed-22 | stopped | review | review | review |
| challenge-mixed-23 | stopped | review | review | review |
| challenge-mixed-24 | ask | review | review | review |
| challenge-mixed-25 | ready | review | review | review |
| challenge-mixed-26 | ready | ask | review | review |
| challenge-mixed-28 | nurture | ready | review | review |
| challenge-mixed-29 | ready | review | review | review |
| challenge-mixed-30 | ready | review | review | review |
| challenge-mixed-32 | ask | review | review | review |
| challenge-mixed-33 | ready | review | review | review |
| challenge-mixed-34 | nurture | review | review | review |
| challenge-mixed-35 | no_match | review | review | review |
| challenge-mixed-36 | stopped | review | review | review |
| challenge-mixed-37 | ready | review | review | review |
| challenge-mixed-38 | ask | review | review | review |
| challenge-mixed-39 | ask | review | review | review |
| challenge-mixed-40 | nurture | review | review | review |
