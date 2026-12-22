# Viewing reservations

A consultant offers a shortlist of viewing times after the buyer qualifies. Offering a time leaves it available to other buyers. The first successful reservation claims it.

## Local calendar

Fresh Compose volumes run `db/002.sql` automatically. On an older demo volume with only the intake schema, apply this migration once before starting the new API.

```powershell
docker compose exec -T db psql -U desk -d desk -v ON_ERROR_STOP=1 -1 -f /docker-entrypoint-initdb.d/002.sql
docker compose up -d --build --wait api
```

Each available model apartment has its own fictional gallery room. The initial schedule covers the next two Saturdays at 11:00 and 14:00 in Africa/Cairo. PostgreSQL stores the instants with time zones. Extend the calendar as weeks pass with the following command. Repeated runs preserve existing slots and reservations.

```powershell
docker compose exec -T db psql -U desk -d desk -c "SELECT seed_viewing_slots()"
```

## API behavior

Both writes require a signed browser session and its matching `X-CSRF-Token`. The internal workflow credential cannot approve an offer. Until the browser entry forms are available, the automated tests supply signed sessions.

| Request | Expected behavior |
| --- | --- |
| Consultant sends `POST /desk/{conversation_id}/offers` with `revision`, `unit_id` and `slot_ids` | Recheck buyer facts, available inventory, outstanding events and the selected times. A successful response contains `offer_id` and advances the conversation revision. |
| Buyer sends `POST /sim/{conversation_id}/select` with a fresh `event_id`, `offer_id` and `slot_id` | Reserve the chosen time and store one local confirmation in the same transaction. Return HTTP 201 with `booking_id`. |
| Another buyer already took that slot | Return HTTP 409 with `remaining_slot_ids` restricted to the buyer's approved alternatives. |
| Buyer retries the same successful selection | Return the original booking ID without a second confirmation. |
| Buyer sends a message before selection | The new revision invalidates the earlier offer. |
| Buyer asks to change a confirmed visit | Flag the event for agent review. Keep the reservation until the agent handles the request. |

Each conversation can have one reservation. Opting out stops messages and preserves any existing booking. No external calendar or messaging provider is connected.

## Verification

After [local setup](local-intake.md), run `uv run --locked --env-file .env pytest tests/test_visits.py tests/test_reservations.py -q`. The race test uses two independent buyer sessions and the same slot. The database must contain exactly one booking and one confirmation. A separate rollback test forces confirmation delivery to fail and verifies the slot can still be reserved.
