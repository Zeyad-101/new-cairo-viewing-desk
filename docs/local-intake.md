# Run Midan locally

Use Docker Compose and uv. All messages must be fictional.

Run `uv run --locked python scripts/bootstrap.py` from the repository root. It fills missing secrets in `.env`, applies migrations, creates the test database, seeds viewing slots and publishes three workflows. Keep the file private and retain its encryption key with the n8n volume. The default replay mode needs no provider credentials.

Open [Midan](http://127.0.0.1:18080/) and follow the [viewing walkthrough](consultant-desk.md). The [API reference](http://127.0.0.1:18080/docs) and [n8n editor](http://127.0.0.1:15678/) are local. If ports conflict, change API_PORT, N8N_PORT or DB_PORT in `.env` and rerun setup. The editor can prompt for a local owner account. The simulator works without opening the editor.

Setup briefly stops this project's n8n instance and replaces the three managed workflows from `workflows/`. Save any editor changes there first. Setup checks the published IDs and sends a blank inquiry to confirm Python rejects it through the registered webhook.

## Replay a message

Send this JSON twice to `POST http://127.0.0.1:15678/webhook/inquiry` with the local `WEBHOOK_TOKEN` in the `X-Webhook-Token` header.

```json
{"event_id":"demo-1","conversation_id":"buyer-1","text":"بدور على شقة غرفتين في التجمع"}
```

Both requests should return HTTP 202 and the same sequence number. Change only the text and retry to see HTTP 409. A new turn needs a fresh event ID. The receipt means PostgreSQL stored the message for processing. This endpoint does not contact a buyer.

## Recovery and reminders

Intake retries connection failures and server errors twice with the original event ID. If it returns 503, retry with that same ID. After a 202 response, n8n asks Python to process one event. Every minute a separate workflow checks for queued work and expired leases, processing up to 20 events. Check `docker compose logs api` for execution IDs and event outcomes. n8n execution payload storage is disabled.

Every 15 minutes the reminder workflow checks for standard questions unanswered for 24 hours. Targeted clarification prompts do not trigger reminders. It adds one local reminder only if the conversation revision still matches, the latest event produced the question and contact is still allowed. Questions created before migration 003 lack a recorded revision and expire silently.

## Verify the installation

Run these commands in PowerShell. The last suite starts a separate Docker project on temporary ports, simulates outages and removes its own volumes on teardown.

```powershell
uv run --locked playwright install chromium
uv run --locked --env-file .env pytest -q
$env:RUN_STACK_TESTS = "1"
try { uv run --locked pytest tests/test_flows.py -q } finally { Remove-Item Env:RUN_STACK_TESTS }
```

Run `docker compose stop` to stop the services while keeping local data.

## How an inquiry moves

```mermaid
flowchart LR
    Buyer[Buyer simulator] -->|Inquiry| Relay[FastAPI relay]
    Relay --> Hook[n8n webhook]
    Hook -->|Store once| API[FastAPI]
    Hook -->|Drain after receipt| API
    Timer[n8n schedules] -->|Recovery and reminders| API
    API --> Worker[Python worker]
    Worker -->|Proposed facts| Check[Evidence validation]
    Check --> Rules[Payment and eligibility rules]
    Rules --> Desk[Consultant desk]
    Desk -->|Approved times| Buyer
    Buyer -->|Choose a slot| API
    API <--> DB[(PostgreSQL)]
    Worker <--> DB
```

- [Intake](../workflows/intake.json) authenticates the request and retries temporary failures with the same event ID. The receipt acknowledges storage. Qualification can finish later.
- [Recovery](../workflows/drain.json) checks queued work and expired claims every minute. [Reminders](../workflows/reminders.json) recheck unanswered standard questions every 15 minutes after a 24-hour wait. A stop request suppresses further replies.
- [Extraction](../src/desk/extract.py) proposes facts with source quotes. [Validation](../src/desk/fields.py) checks those quotes. [Payment calculations](../src/desk/match.py) use whole EGP and require matching payment frequencies. Ambiguous evidence needs a consultant.
- [Booking](../src/desk/visits.py) checks the approved conversation revision. Two buyers can receive the same option. Only one can reserve it. Retrying the same selection returns its original receipt.
