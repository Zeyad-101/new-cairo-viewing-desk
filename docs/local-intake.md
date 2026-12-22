# Run the inquiry API locally

Use Docker Compose and uv. All messages must be fictional.

1. Copy `.env.example` to `.env` if there is no local file yet. Fill each empty setting with a different random hex string, for example from `python -c "import secrets; print(secrets.token_hex(32))"`. Leave the two database URL templates intact.
2. Run `docker compose up -d --build --wait`. PostgreSQL applies the SQL files in `db/` when it creates the volume. Existing volumes need new migrations applied separately.
3. Open [the health endpoint](http://127.0.0.1:8000/health) and [the local API reference](http://127.0.0.1:8000/docs). If port 8000 is occupied, set `API_PORT=18080` in `.env`, repeat step 2 and use that port for both links.
4. Create the isolated test database once per volume with `docker compose exec -T db createdb -U desk desk_test`. Run `uv run --locked --env-file .env pytest -q` from the repository root.

## Replay a message

Send this JSON twice to `POST /internal/events` with the local `INTERNAL_TOKEN` in the `X-Internal-Token` header.

```json
{"event_id":"demo-1","conversation_id":"buyer-1","text":"بدور على شقة غرفتين في التجمع"}
```

Both requests should return HTTP 202 and the same sequence number. Change only the text and retry to see HTTP 409. A new turn needs a fresh event ID. The receipt means PostgreSQL stored the message for processing. This endpoint does not contact a buyer.

Run `docker compose stop` to stop the services while keeping local data.
