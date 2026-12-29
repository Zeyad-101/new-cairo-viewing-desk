# Midan · New Cairo viewing desk

Two apartments cost EGP 9.8 million each. The buyer can afford only one of them.

I built Midan to help a New Cairo property consultant qualify buyers in Egyptian Arabic, English, or a mix of both. The consultant can trace each number to the buyer’s own words before offering a viewing.

**Python · FastAPI · n8n · PostgreSQL · Gemini · Docker · Playwright**

[Watch the two-minute demo](docs/media/viewing.mp4) · [Run it locally](#run-it-locally) · [Read the test results](#how-well-does-it-work)

![Consultant inbox showing the buyer's Arabic messages and a side-by-side payment comparison](docs/media/desk.png)

## Engineering decisions

| Problem | Design | Evidence |
| --- | --- | --- |
| A model can quote the right number but assign it to the wrong field. | Gemini proposes values. Python checks the quote, the payment role and the frequency before updating the buyer profile. | [Field validation](src/desk/fieldwise.py) · [Egyptian Arabic results](reports/followup.md) |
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

The default `EXTRACT_MODE=replay` recognizes exact scripted messages. Other wording goes to review. [Hybrid and live modes](docs/extraction.md) can send conversation history to Gemini and incur charges.

Use `docker compose stop` to stop the services and `docker compose up -d --wait` to resume. [Setup and troubleshooting](docs/local-intake.md) covers ports, credentials and integration tests.

## How it works

The [workflow diagram](docs/local-intake.md#how-an-inquiry-moves) follows an inquiry from the webhook to the reservation. The buyer gets a receipt as soon as the message is stored. Qualification can finish later.

| Component | Responsibility |
| --- | --- |
| [n8n workflows](workflows) | Receive inquiries, retry delivery, recover queued work and schedule reminders. |
| [FastAPI and Python](src/desk) | Record each event once, extract buyer requirements and check the quoted evidence. |
| [Payment matching](src/desk/match.py) | Compare the deposit, installment amount, payment frequency and handover date against inventory. |
| [PostgreSQL](db) | Keep the conversation history and enforce reservation constraints when buyers compete for a slot. |

A buyer can say “10m. 1m down. Must include parking.” after a budget question. The [experimental field-level policy](docs/extraction.md#field-level-evidence-recovery) keeps the two amounts and sends the parking requirement to a consultant. A stop request suppresses further replies.

## How well does it work?

A buyer looking for a three-bedroom apartment in the Fifth Settlement hadn’t decided on an installment limit. Midan asked how much they could pay and how often.

> ١٤٠ ألف شهري

That’s EGP 140,000 a month. None of the available plans met the buyer’s requirements. The previous release sent this case to a consultant. Midan now gives the buyer a direct answer.

I tested [100 new Egyptian Arabic conversations](evals/followup/cases.jsonl) with 34 qualified buyers. **The first run found 13 buyers and made 69 correct decisions.** Four buyers had corrected a figure or deadline, and Midan was still showing the old value. After fixing that bug, I replayed the same messages and Gemini responses.

| Workflow | Qualified buyers found | False approvals | Correct final actions | Sent to review |
| --- | ---: | ---: | ---: | ---: |
| Rules | 0/34 | 0 | 28/100 | 82 |
| Gemini with strict validation | 0/34 | 0 | 30/100 | 94 |
| Phase 21 conversation state tracking | 8/34 | 0 | 57/100 | 67 |
| [Previous hybrid](https://github.com/Zeyad-101/new-cairo-viewing-desk/commit/0c2c3dd3627754bf222542979eee3ca5de60b441) | 13/34 | 0 | 68/100 | 56 |
| Clarification hybrid after the fix | **15/34** | **0** | **71/100** | **53** |

**Where it still falls short.** Midan kept all 24 mandatory reviews and honored all six opt-outs. It also sent 19 qualified buyers to review. Only one of 35 conversations already in review reached an automatic decision, a correct no-match.

The buyers followed fixed scripts, so this test can’t tell us whether a real buyer would answer a follow-up. The strict validator rejected 140 of 153 Gemini 3.5 Flash-Lite responses. That row measures the full integration.

[First run](reports/followup_first_actions.csv) · [Paired decisions](reports/followup_actions.csv) · [Turn history](reports/followup_turns.csv) · [Full report](reports/followup.md) · [Evaluation history](docs/evaluation-history.md) · [Reproduction steps](evals/README.md#clarification-and-review-recovery)

All buyers, listings and appointments are synthetic. The [market notes](docs/research/new-cairo.md) explain the pricing assumptions. The calendar and messaging are local simulations. Keep the demo on localhost because anyone with access can assume either role.

[Evaluation history](docs/evaluation-history.md) · [Reproduce the benchmarks](evals/README.md) · [Reservation logic](docs/viewings.md) · [CI runs](https://github.com/Zeyad-101/new-cairo-viewing-desk/actions)
