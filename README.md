# Midan · New Cairo viewing desk

Two apartments cost EGP 9.8 million each. The buyer can afford only one of them.

I built Midan to help a New Cairo property consultant qualify buyers in Egyptian Arabic, English, or a mix of both. The consultant can trace each number to the buyer’s own words before offering a viewing.

**Python · FastAPI · n8n · PostgreSQL · Gemini · Docker · Playwright**

[Watch the two-minute demo](docs/media/viewing.mp4) · [Run it locally](#run-it-locally) · [Read the test results](#how-well-does-it-work)

![Consultant inbox showing the buyer's Arabic messages and a side-by-side payment comparison](docs/media/desk.png)

## Engineering decisions

| Problem | Design | Evidence |
| --- | --- | --- |
| A model can quote the right number but assign it to the wrong field. | Gemini proposes values. Python checks the quote, the payment role and the frequency before updating the buyer profile. | [Field validation](src/desk/fieldwise.py) · [Independent comparison](reports/transfer_check.md) |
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

On [36 new synthetic inquiries](evals/transfer_check/cases.jsonl), Midan found **7 of 12 buyers** who wanted a viewing and could afford a matching apartment. It sent the other five to a consultant. None of the 24 other inquiries was incorrectly marked ready. A ready decision lets a consultant offer a slot. It never books one automatically.

| Workflow | Ready buyers found | False ready | Correct final actions | Sent to review |
| --- | ---: | ---: | ---: | ---: |
| Rules | 0/12 | 0 | 10/36 | 21 |
| Gemini with strict validation | 0/12 | 0 | 13/36 | 32 |
| Selective clarification | 2/12 | 0 | 24/36 | 20 |
| Conversation state tracking | 2/12 | 0 | 24/36 | 20 |
| [Previous release](https://github.com/Zeyad-101/new-cairo-viewing-desk/commit/bc17d11a67cdcaf3f6077b5fd72712b1e5b56d98) | 6/12 | 0 | 30/36 | 14 |
| Current field-level hybrid | **7/12** | **0** | **31/36** | **14** |

The [one decision that changed](reports/transfer_check_actions.csv) came down to “ممكن أعاين؟” (“Can I view it?”). The previous release asked whether the buyer wanted a viewing. The current version recognizes the direct request once it has checked the rest of the message.

The current hybrid kept all nine required reviews and honored all three opt-outs. It got 9 of 12 actions right in Egyptian Arabic, 11 of 12 in English and 11 of 12 in mixed conversations. This is a small test, and the improvement over the last release was one buyer. Consultant approval stays in place.

All model-backed workflows shared Gemini 3.1 Flash-Lite responses. The strict validator rejected 52 of 60 replies, so the Gemini row measures the model and validator together. [Full comparison](reports/transfer_check.md) · [Predictions](reports/transfer_check.json) · [Reproduction steps](evals/README.md#generalization-check)

### Why did the earlier version miss all 15 ready buyers?

In the [original test](reports/fieldwise_holdout.md), 12 profiles lost at least one correct detail during validation. Three had every field right and still stayed in review. For example, one buyer couldn’t agree on an area, then wrote “Let's do Fifth Settlement.” Midan recorded the district but left the earlier question open.

I changed the [evidence checks](src/desk/ready_evidence.py) to verify each clause separately and the [review logic](src/desk/ledger.py) to close a specific open question when a later message answers it. On the same Gemini responses, the revised workflow found [11 of the original 15 buyers](reports/fieldwise_holdout_replay.md) with no false-ready decisions.

A second set of 36 conversations exposed more gaps in payment wording and joint viewing requests. The result went from [2/12 on first use](reports/readiness.md) to [7/12 on replay](reports/readiness_replay.md). Both sets informed development. The next [24 conversations](reports/confirmation.md) became development data for this release. On those same responses, the [current replay](reports/confirmation_development.md) found 7 of 9 ready buyers, up from 3. The 36 inquiries in the table above were held back from development.

All buyers, listings and appointments are synthetic. The [market notes](docs/research/new-cairo.md) explain the pricing assumptions. The calendar and messaging are local simulations. Keep the demo on localhost because anyone with access can assume either role.

[Evaluation history](docs/evaluation-history.md) · [Reproduce the benchmarks](evals/README.md) · [Reservation logic](docs/viewings.md) · [CI runs](https://github.com/Zeyad-101/new-cairo-viewing-desk/actions)
