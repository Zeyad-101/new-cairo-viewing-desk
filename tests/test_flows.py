"""Opt in with RUN_STACK_TESTS=1. Uses a fresh local Compose project per run."""
import json
import os
import re
import socket
import subprocess
import time
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import httpx
import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[1]
REPLAYS = json.loads((ROOT / "data/replays.json").read_text(encoding="utf8"))
pytestmark = pytest.mark.skipif(os.getenv("RUN_STACK_TESTS") != "1", reason="requires Docker")


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    project = "deskflow-" + uuid4().hex
    path = tmp_path_factory.mktemp(project) / ".env"
    settings = {"EXTRACT_MODE": "replay"}
    with ExitStack() as ports:
        for name in ("API_PORT", "DB_PORT", "N8N_PORT"):
            sock = ports.enter_context(socket.socket())
            sock.bind(("127.0.0.1", 0))
            settings[name] = sock.getsockname()[1]
        path.write_text("".join(f"{k}={v}\n" for k, v in settings.items()), encoding="utf8")

    # Shell variables take precedence over --env-file. Keep local credentials out.
    env = os.environ.copy()
    for name in (*settings, "DATABASE_URL", "TEST_DATABASE_URL", "POSTGRES_PASSWORD",
                 "INTERNAL_TOKEN", "SESSION_SECRET", "WEBHOOK_TOKEN", "N8N_ENCRYPTION_KEY",
                 "MODEL_API_KEY", "MODEL_URL", "MODEL_ID", "COMPOSE_FILE", "COMPOSE_PROJECT_NAME"):
        env.pop(name, None)

    def compose(*args, mode="replay"):
        subprocess.run(["docker", "compose", "--env-file", str(path), "-p", project, *args],
                       cwd=ROOT, env=env | {"EXTRACT_MODE": mode}, check=True, timeout=120)

    try:
        subprocess.run(["uv", "run", "python", "scripts/bootstrap.py", "--env-file", str(path),
                        "--project", project], cwd=ROOT, env=env, check=True, timeout=900)
        values = dict(line.split("=", 1) for line in path.read_text(encoding="utf8").splitlines()
                      if "=" in line and not line.startswith("#"))
        api = f"http://127.0.0.1:{settings['API_PORT']}"
        webhook = f"http://127.0.0.1:{settings['N8N_PORT']}/webhook/inquiry"
        with psycopg.connect(host="127.0.0.1", port=settings["DB_PORT"], dbname="desk",
                             user="desk", password=values["POSTGRES_PASSWORD"], autocommit=True) as db:
            yield SimpleNamespace(db=db, api=api, compose=compose, webhook=webhook,
                                  auth={"X-Webhook-Token": values["WEBHOOK_TOKEN"]},
                                  internal={"X-Internal-Token": values["INTERNAL_TOKEN"]})
    finally:
        # Only the UUID project created by this fixture owns these volumes.
        compose("down", "--volumes")


def wait_for(read, expected, seconds=30):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            last = read()
        except httpx.TransportError as exc:
            last = str(exc)
        if last == expected:
            return
        time.sleep(0.3)
    assert last == expected


def wait_for_api(stack):
    wait_for(lambda: httpx.get(stack.api + "/health", timeout=2).status_code, 200)


def test_image_contains_all_extraction_assets_and_no_private_environment(stack):
    stack.compose("exec", "-T", "api", ".venv/bin/python", "-c", """
from pathlib import Path
import json
from desk import extract, calibration

for name in ("extract", "qualify", "semantic"):
    assert (extract._ROOT / "prompts" / (name + ".txt")).read_text("utf8").strip()
assert json.loads(calibration.ARTIFACT.read_text("utf8"))
assert not list(Path("/app").glob(".env*"))
assert not Path("/app/reports").exists()
""")


def start(client, role):
    client.get("/").raise_for_status()
    response = client.post("/start", data={"role": role, "token": client.cookies["entry_csrf"]})
    assert response.status_code == 303
    page = client.get(response.headers["location"]).raise_for_status()
    client.headers["X-CSRF-Token"] = re.search(r'data-token="([^"]+)"', page.text)[1]
    return page.url.path


@pytest.mark.parametrize("index", [1, 3, 5], ids=["arabic", "english", "mixed"])
def test_replay_after_restart(stack, index):
    with httpx.Client(base_url=stack.api, timeout=30) as buyer, httpx.Client(base_url=stack.api) as agent:
        sim = start(buyer, "buyer")
        cid = sim.split("/")[-1]
        start(agent, "consultant")
        for sequence, (text, decision) in enumerate(zip(REPLAYS[index]["turns"], ["ask", "ready"], strict=True), 1):
            event_id = uuid4().hex
            reply = buyer.post(sim + "/messages", json={"event_id": event_id, "text": text})
            assert reply.status_code == 202
            assert reply.json() == {"conversation_id": cid, "event_id": event_id, "sequence": sequence}
            wait_for(lambda: stack.db.execute(
                "SELECT status, revision FROM conversations WHERE id=%s", (cid,)
            ).fetchone(), (decision, sequence))

        desk = f"/desk/{cid}"
        detail = agent.get(desk).raise_for_status().text
        slot = re.search(r'name="unit_id" value="A">.*?name="slot_ids" value="([^"]+)"', detail, re.S)[1]
        offer = agent.post(desk + "/offers", json={"revision": 2, "unit_id": "A", "slot_ids": [slot]})
        assert offer.status_code == 201
        assert f'name="slot_id" value="{slot}"' in buyer.get(sim).raise_for_status().text
        selection = {"event_id": uuid4().hex, "offer_id": offer.json()["offer_id"], "slot_id": slot}
        receipt = buyer.post(sim + "/select", json=selection)
        assert receipt.status_code == 201 and receipt.json()["booking_id"]
        stack.compose("restart", "api")
        wait_for_api(stack)
        retry = buyer.post(sim + "/select", json=selection)
        assert retry.status_code == 201 and retry.json() == receipt.json()
        assert stack.db.execute("""
            SELECT (SELECT count(*) FROM bookings WHERE conversation_id=%s),
                   (SELECT count(*) FROM messages WHERE conversation_id=%s AND kind='confirmation')
        """, (cid, cid)).fetchone() == (1, 1)


def test_webhook_auth_validation_and_retry(stack, event):
    with httpx.Client(timeout=30) as client:
        assert client.post(stack.webhook, json=event).status_code in (401, 403)
        client.headers.update(stack.auth)
        assert client.post(stack.webhook, json=event | {"text": " "}).status_code == 422
        assert not stack.db.execute("SELECT 1 FROM events WHERE event_id='e1'").fetchall()
        for _ in range(2):
            reply = client.post(stack.webhook, json=event)
            assert reply.status_code == 202
            assert reply.json() == {"conversation_id": "c1", "event_id": "e1", "sequence": 1}
        assert client.post(stack.webhook, json=event | {"text": "new"}).status_code == 409
        wait_for(lambda: stack.db.execute(
            "SELECT status, revision FROM conversations WHERE id='c1'"
        ).fetchone(), ("ask", 1))
        stop = event | {"event_id": "end", "text": "stop"}
        assert client.post(stack.webhook, json=stop).status_code == 202

    stack.db.execute("UPDATE conversations SET due_at=now()-interval '1 day' WHERE id='c1'")
    response = httpx.post(stack.api + "/internal/reminders", headers=stack.internal, json={})
    assert response.status_code == 200 and response.json() == {"emitted": 0}
    assert stack.db.execute("SELECT kind FROM messages WHERE conversation_id='c1'").fetchall() == [("ask",)]


def test_webhook_reports_api_outage(stack, event):
    stack.compose("stop", "api")
    try:
        response = httpx.post(stack.webhook, headers=stack.auth, timeout=45,
                              json=event | {"event_id": "outage", "conversation_id": "outage"})
        assert response.status_code == 503
    finally:
        stack.compose("start", "api")
        wait_for_api(stack)


def test_scheduled_recovery_after_acceptance_and_lost_lease(stack, event):
    # Halt the scheduled worker so it cannot race the crash simulation.
    stack.compose("stop", "n8n")
    try:
        with httpx.Client(base_url=stack.api, timeout=30) as buyer:
            sim = start(buyer, "buyer")
            payload = {"event_id": "offline", "text": event["text"]}
            assert buyer.post(sim + "/messages", json=payload).status_code == 503
            assert not stack.db.execute("SELECT 1 FROM events WHERE event_id='offline'").fetchall()

        with httpx.Client(base_url=stack.api, headers=stack.internal) as api:
            for cid in ("leased", "queued"):
                payload = event | {"event_id": cid, "conversation_id": cid}
                assert api.post("/internal/events", json=payload).status_code == 202
                if cid == "leased":
                    stack.db.execute("""
                        UPDATE events SET state='processing', claim_token=gen_random_uuid(),
                               lease_until=now()+interval '5 minutes' WHERE event_id='leased'
                    """)
                    drain = api.post("/internal/drain", json={"limit": 20})
                    assert drain.raise_for_status().json() == {"processed": 0, "review": 0}
        stack.compose("restart", "api")
        wait_for_api(stack)
        stack.db.execute("UPDATE events SET lease_until=now()-interval '1 second' WHERE event_id='leased'")
    finally:
        stack.compose("start", "n8n")

    # A minute-based trigger can take a full interval after n8n becomes ready.
    wait_for(lambda: stack.db.execute("""
        SELECT event_id, state, claim_token, lease_until FROM events
        WHERE event_id IN ('leased', 'queued') ORDER BY event_id
    """).fetchall(), [("leased", "done", None, None), ("queued", "done", None, None)], seconds=90)
    assert stack.db.execute("""
        SELECT conversation_id, kind FROM messages
        WHERE conversation_id IN ('leased', 'queued') ORDER BY conversation_id
    """).fetchall() == [("leased", "ask"), ("queued", "ask")]


def test_guided_qualification_survives_restart(stack):
    """A real n8n delivery, one clarification, then a reply after an API restart."""
    try:
        stack.compose("up", "-d", "--wait", "api", mode="hybrid")
        with httpx.Client(base_url=stack.api, timeout=30) as buyer:
            sim = start(buyer, "buyer")
            cid = sim.split("/")[-1]
            turns = ["Fifth Settlement", "٢", "10m", "1m", "quarterly",
                     "280k quarterly", "before 2029", "yes"]
            for text in turns:
                if text == "yes":
                    stack.compose("restart", "api")
                    wait_for_api(stack)
                event_id = uuid4().hex
                body = {"event_id": event_id, "text": text}
                response = buyer.post(sim + "/messages", json=body)
                assert response.status_code == 202
                wait_for(lambda: stack.db.execute(
                    "SELECT state, extractor_mode FROM events WHERE event_id=%s", (event_id,)
                ).fetchone(), ("done", "hybrid"))
            assert stack.db.execute(
                "SELECT status FROM conversations WHERE id=%s", (cid,)
            ).fetchone() == ("ready",)
            assert stack.db.execute(
                """SELECT count(*), count(*) FILTER (WHERE clarification)
                   FROM messages WHERE conversation_id=%s AND kind='ask'""", (cid,)
            ).fetchone() == (7, 1)
    finally:
        stack.compose("up", "-d", "--wait", "api")


def test_review_resolution_through_n8n(stack):
    """The second delivery resolves just the uncertain viewing preference."""
    try:
        stack.compose("up", "-d", "--wait", "api", mode="hybrid")
        with httpx.Client(base_url=stack.api, timeout=30) as buyer:
            sim = start(buyer, "buyer")
            cid = sim.split("/")[-1]
            brief = ("Two bedrooms in Fifth Settlement. Price cap 10.5m, 1m upfront. "
                     "290k quarterly. Keys by end of 2029. Maybe a visit.")
            for text, expected in [(brief, "review"), ("عايز أعاين", "ready")]:
                payload = {"event_id": uuid4().hex, "text": text}
                assert buyer.post(sim + "/messages", json=payload).status_code == 202
                wait_for(lambda: stack.db.execute(
                    "SELECT status FROM conversations WHERE id=%s", (cid,)
                ).fetchone(), (expected,))
            assert stack.db.execute(
                """SELECT e.sequence, e.state, count(f.field) FROM events e
                   JOIN facts f USING (event_id) WHERE conversation_id=%s
                   GROUP BY e.sequence, e.state ORDER BY e.sequence""", (cid,)
            ).fetchall() == [(1, "done", 7), (2, "done", 1)]
    finally:
        stack.compose("up", "-d", "--wait", "api")
