# New Cairo buyer qualification

The frozen set contains 120 synthetic conversations. Each starts with an empty profile. The baseline uses regular expressions and aliases. Both modes use the same inventory and routing rules.

Each language group has 40 conversations with the same mix of decisions. The examples were written around the desk’s supported vocabulary and checked against its evidence rules. This tests behavior on controlled inputs. Accuracy on real buyer traffic remains unknown. See the [dataset notes](../evals/README.md) for labeling decisions and limitations.

**Live performance is unverified.** No comparable provider run is available. Replay examples are excluded.

Each turn is scored against the cumulative buyer profile. The installment amount and frequency must both match on turns where both are known. Missing predictions count as errors. Only the last decision counts toward routing accuracy.

Timing starts when the evaluation process receives a turn and ends at its routing decision. It excludes the browser, n8n, queue and database. The baseline uses no paid model calls.

Release requires zero [invented listing prices](../tests/test_corpus.py), [duplicate reservations](../tests/test_reservations.py) and [messages after opt-out](../tests/test_stops.py). These checks run separately. The field tables measure buyer limits.

## Rules baseline

| Measure | Correct | Target | Result |
|---|---:|---:|---|
| Installment and cadence | 106/106 (100.0%) | 95% | Pass |
| Final action | 119/120 (99.2%) | 90% | Pass |

Across 213 turns, median decision time was 0.635 ms and nearest-rank p95 was 1.330 ms. Timeouts occurred on 0 turns.

### Field agreement

| Field | Exact on known values | Extra predictions / absent labels |
|---|---:|---:|
| district | 155/156 (99.4%) | 0/57 |
| bedrooms | 161/161 (100.0%) | 0/52 |
| price_max | 125/125 (100.0%) | 0/88 |
| down_max | 125/125 (100.0%) | 0/88 |
| installment_max | 116/116 (100.0%) | 0/97 |
| cadence | 106/107 (99.1%) | 0/106 |
| handover_by | 96/96 (100.0%) | 0/117 |
| wants_visit | 104/104 (100.0%) | 0/109 |

### Final actions by language

Rows give the expected action. Columns give the predicted action.

#### Egyptian Arabic

| Expected | ready | ask | review | no_match | nurture | stopped | abstain |
|---|---:|---:|---:|---:|---:|---:|---:|
| ready | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| ask | 0 | 8 | 0 | 0 | 0 | 0 | 0 |
| review | 0 | 0 | 6 | 0 | 0 | 0 | 0 |
| no_match | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| nurture | 0 | 0 | 0 | 0 | 5 | 0 | 0 |
| stopped | 0 | 0 | 0 | 0 | 0 | 5 | 0 |

#### English

| Expected | ready | ask | review | no_match | nurture | stopped | abstain |
|---|---:|---:|---:|---:|---:|---:|---:|
| ready | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| ask | 0 | 8 | 0 | 0 | 0 | 0 | 0 |
| review | 0 | 0 | 6 | 0 | 0 | 0 | 0 |
| no_match | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| nurture | 0 | 0 | 0 | 0 | 5 | 0 | 0 |
| stopped | 0 | 0 | 0 | 0 | 0 | 5 | 0 |

#### Mixed

| Expected | ready | ask | review | no_match | nurture | stopped | abstain |
|---|---:|---:|---:|---:|---:|---:|---:|
| ready | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| ask | 0 | 7 | 1 | 0 | 0 | 0 | 0 |
| review | 0 | 0 | 6 | 0 | 0 | 0 | 0 |
| no_match | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| nurture | 0 | 0 | 0 | 0 | 5 | 0 | 0 |
| stopped | 0 | 0 | 0 | 0 | 0 | 5 | 0 |

### Disagreements and processing errors (16 conversations)

T1 means the first buyer turn. An arrow shows an incorrect final action. A field name marks a missing or incorrect value. Extra means the buyer gave no definite value. An extraction rejection can still lead to the correct human review decision.

- **ar-15** — T1 Invalid or unsupported extraction
- **ar-17** — T1 Invalid or unsupported extraction
- **ar-21** — T1 No supported facts
- **ar-30** — T2 Invalid or unsupported extraction
- **ar-32** — T1 Invalid or unsupported extraction
- **en-25** — T1 Invalid or unsupported extraction
- **en-26** — T2 Invalid or unsupported extraction
- **en-27** — T1 Invalid or unsupported extraction
- **en-31** — T1 No supported facts
- **en-32** — T1 No supported facts
- **mixed-06** — T1 Invalid or unsupported extraction
- **mixed-17** — T1 Invalid or unsupported extraction
- **mixed-23** — T1 No supported facts
- **mixed-24** — ask → review · T1 Invalid or unsupported extraction, district, cadence
- **mixed-31** — T2 Invalid or unsupported extraction
- **mixed-38** — T2 Invalid or unsupported extraction

[Predictions and run metadata](baseline.json)

## Reproduce

Run from the repository root with uv. Live evaluation sends synthetic messages to the configured provider and may incur charges.

```powershell
uv run --locked python -m evals.run --mode baseline
uv run --locked --env-file .env python -m evals.run --mode live
```

The [file hashes](../evals/hashes.json) identify the reviewed messages and expected answers. The report compares runs only when the data, source, inventory, prompt and lockfile hashes agree.
