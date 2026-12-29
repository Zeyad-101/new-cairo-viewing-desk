# Midan · New Cairo viewing desk

Two apartments cost EGP 9.8 million each. The buyer can afford only one of them.

I built Midan to help a New Cairo property consultant qualify buyers in Egyptian Arabic, English, or a mix of both. The consultant can trace each number to the buyer’s own words before offering a viewing.

**Python · FastAPI · n8n · PostgreSQL · Gemini · Docker · Playwright**

[Watch the two-minute demo](docs/media/viewing.mp4) · [One-page case study](docs/media/Midan-Case-Study.pdf) · [Run it locally](#run-it-locally) · [Read the test results](#how-well-does-it-work) · [v1.0.0 release notes](docs/releases/v1.0.0.md)

![Consultant view of an inquiry showing the buyer's Arabic messages and a side-by-side payment comparison](docs/media/desk.png)

## Engineering decisions

| Problem | Design | Evidence |
| --- | --- | --- |
| A model can quote the right number but assign it to the wrong field. | Gemini proposes values. Python checks the quote, the payment role and the frequency before updating the buyer profile. | [Field validation](src/desk/fieldwise.py) · [Egyptian Arabic results](reports/acceptance.md) |
| A webhook can arrive twice or a worker can stop mid-task. | n8n retries with the same event ID. PostgreSQL tracks the work so a later worker can pick up an expired claim. | [Recovery workflow](workflows/drain.json) · [Restart tests](tests/test_flows.py) |
| Two buyers can choose the same slot. | The consultant approves options. A database transaction decides which reservation succeeds. | [Booking code](src/desk/visits.py) · [Concurrency tests](tests/test_reservations.py) |

## Why the payment schedule matters

> بدور على شقة غرفتين في التجمع، آخري ١٠ مليون ومعايا مليون مقدم. الاستلام قبل ٢٠٢٩. ينفع أعاين السبت؟

The buyer wants two bedrooms in the Fifth Settlement, delivery before 2029 and a Saturday viewing. They have EGP 1 million for the down payment and a total budget of EGP 10 million. Both apartments fit so far.

Midan asks how much they can pay and how often.

> ٢٨٠ ألف كل ٣ شهور بالكتير.

That's a ceiling of **EGP 280,000 per quarter**. Both apartments require EGP 980,000 down, leaving EGP 8,820,000 to pay.

| Apartment | Quarterly payments | Against the buyer's limit |
| --- | ---: | ---: |
| A | 32 × EGP 275,625 | EGP 4,375 under |
| B | 28 × EGP 315,000 | EGP 35,000 over |

The consultant can offer a Saturday slot for A. The slot stays open until the buyer confirms. In the [recorded demo](docs/demo.md#walkthrough-timestamps), the first confirmation response gets lost. The browser retries and receives the same booking ID.

## Run it locally

You'll need Git, [uv](https://docs.astral.sh/uv/) and Docker with Compose v2 running Linux containers. The repository pins Python 3.12. **The demo runs without an API key.**

```sh
git clone https://github.com/Zeyad-101/new-cairo-viewing-desk.git
cd new-cairo-viewing-desk
uv sync --frozen
uv run --frozen python scripts/bootstrap.py
```

Open [Midan](http://127.0.0.1:18080/) and choose **Open consultant inbox**.

- **To inspect the calculation**, choose **Load examples**, then open **NC-104**.
- **To try the full workflow**, choose **New inquiry** and send the two suggested Arabic messages in order. Wait for the payment question between messages. [Follow the booking steps](docs/demo.md#try-both-sides) to switch between consultant and buyer.

The default `EXTRACT_MODE=replay` recognizes exact scripted messages. Other wording goes to review. [Hybrid and live modes](docs/extraction.md#field-level-evidence-recovery) can send conversation history to Gemini and incur charges.

Use `docker compose stop` to stop the services and `docker compose up -d --wait` to resume. [Setup and troubleshooting](docs/local-intake.md) covers ports, credentials and integration tests.

## How it works

The [workflow diagram](docs/local-intake.md#how-an-inquiry-moves) follows an inquiry from the webhook to the reservation. The buyer gets a receipt as soon as the message is stored. Qualification can finish later.

```mermaid
flowchart TD
    A[Buyer message] --> B[n8n webhook]
    B --> C[FastAPI stores the event in PostgreSQL]
    C --> D[Python worker]
    D --> E[Replay or optional Gemini extraction]
    E --> F{Can Python verify the evidence?}
    F -->|One detail missing| G[Ask the buyer]
    G --> A
    F -->|Unresolved condition| H[Consultant review]
    F -->|Complete| I[Compare payment schedules and delivery dates]
    I -->|Eligible and wants a visit| J[Consultant approves times]
    I -->|No fit or no visit requested| K[Record the outcome]
    J --> L[Buyer confirms one slot]
    L --> M[PostgreSQL reserves it once]
```

| Component | Responsibility |
| --- | --- |
| [n8n workflows](workflows) | Receive inquiries, retry delivery, recover queued work and schedule reminders. |
| [FastAPI and Python](src/desk) | Record each event once, extract buyer requirements and check the quoted evidence. |
| [Payment matching](src/desk/match.py) | Compare the deposit, installment amount, payment frequency and handover date against inventory. |
| [PostgreSQL](db) | Keep the conversation history and enforce reservation constraints when buyers compete for a slot. |

A buyer can say “10m. 1m down. Must include parking.” after a budget question. The [hybrid worker](docs/extraction.md#field-level-evidence-recovery) keeps the two amounts and sends the parking requirement to a consultant. A stop request suppresses further replies.

## How well does it work?

Midan identified **26 of 34 qualified buyers** in [100 new synthetic conversations](evals/acceptance/cases.jsonl) in Egyptian Arabic. It sent the other eight to a consultant. None of the 66 remaining buyers was marked ready. A ready decision lets a consultant offer a viewing. It does not book a slot.

| Workflow | Qualified buyers found | False approvals | Correct final actions | Sent to review |
| --- | ---: | ---: | ---: | ---: |
| Rules | 0/34 | 0 | 29/100 | 81 |
| Gemini with strict validation | 0/34 | 0 | 30/100 | 94 |
| Phase 21 conversation state tracking | 12/34 | 0 | 57/100 | 67 |
| [Previous hybrid](https://github.com/Zeyad-101/new-cairo-viewing-desk/commit/b1f4a9082573bf0a7da3b4a86ecb6ca477b2365e) | 26/34 | 0 | 83/100 | 41 |
| Release hybrid | **26/34** | **0** | **83/100** | **41** |

**What changed?** On the [development replay](reports/recall_acceptance_replay.md), the release recovered 14 of 18 previously missed buyers. One buyer needed time to work out both the deposit and the quarterly payment. Midan kept the inquiry in review until separate messages supplied both limits. On the new set, both releases made the same 100 final decisions. The development gains didn’t carry over to this sample.

**What still needs a consultant?** All 24 mandatory reviews stayed in review. Another 17 buyers went to review unnecessarily, including the eight qualified buyers. All six opt-outs stopped further contact. After the run I corrected two handover dates in held profiles. Neither fix changed a final decision.

The model-backed workflows shared Gemini 3.5 Flash-Lite replies. The strict validator rejected 155 of 160 responses, so that row measures the full integration. Fixed scripts and a small inventory limit what these results say about real buyers.

[Paired decisions](reports/acceptance_actions.csv) · [Turn history](reports/acceptance_turns.csv) · [Full report](reports/acceptance.md) · [Evaluation history](docs/evaluation-history.md) · [Reproduction steps](evals/README.md#release-verification)

## Verify the release

Run these checks after setup. They use the published predictions and require no Gemini key.

```sh
uv run --frozen pytest -q tests/test_acceptance_safety.py tests/test_meaning_results.py tests/test_fieldwise_run.py tests/test_readiness_report.py
```

The [browser tests](tests/test_release_ui.py) cover the consultant and buyer screens. The [integration suite](tests/test_flows.py) starts an isolated Compose project to exercise the actual n8n webhooks, retries and worker recovery. [CI](.github/workflows/ci.yml) runs both suites and rejects unexpected skips.

## Demo boundaries

All buyers, listings and appointments are synthetic. The [market notes](docs/research/new-cairo.md) explain the pricing assumptions. The calendar and messaging are local simulations. Keep the demo on localhost because anyone with access can assume either role.

[Evaluation history](docs/evaluation-history.md) · [Reproduce the benchmarks](evals/README.md) · [Reservation logic](docs/viewings.md) · [CI runs](https://github.com/Zeyad-101/new-cairo-viewing-desk/actions)
