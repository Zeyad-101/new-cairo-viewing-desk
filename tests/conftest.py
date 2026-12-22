import json
import os
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo


@pytest.fixture(scope="session")
def test_url():
    url = os.environ["TEST_DATABASE_URL"]
    schema = "desk_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as admin:
        if not admin.info.dbname.endswith("_test"):
            pytest.fail("TEST_DATABASE_URL must target a database ending in _test")
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            isolated = make_conninfo(url, options=f"-csearch_path={schema}")
            with psycopg.connect(isolated) as conn:
                for migration in sorted((Path(__file__).parents[1] / "db").glob("*.sql")):
                    conn.execute(migration.read_text(encoding="utf-8"))
            yield isolated
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


@pytest.fixture
def db(test_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", test_url)
    with psycopg.connect(test_url, autocommit=True) as conn:
        yield conn
        conn.execute("""TRUNCATE bookings, offer_slots, offers, audit,
                        facts, messages, events, conversations""")


@pytest.fixture
def ready(db, monkeypatch):
    from desk.store import Event, accept
    from desk.worker import drain

    monkeypatch.setenv("EXTRACT_MODE", "replay")
    path = Path(__file__).parents[1] / "data/replays.json"
    turns = json.loads(path.read_text(encoding="utf8"))[1]["turns"]

    def qualify(cid):
        for text in turns:
            accept(Event(event_id=uuid4().hex, conversation_id=cid, text=text))
        drain(2)
        status, revision = db.execute(
            "SELECT status, revision FROM conversations WHERE id=%s", (cid,)
        ).fetchone()
        assert status == "ready"
        return revision

    return qualify


@pytest.fixture
def slot_ids(db):
    return [row[0] for row in db.execute(
        "SELECT id FROM slots WHERE unit_id='A' ORDER BY starts_at"
    )]


@pytest.fixture
def client(db, monkeypatch):
    from desk.api import app

    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    with TestClient(app, headers={"X-Internal-Token": "test-token"}) as http:
        yield http


@pytest.fixture
def event():
    return {
        "event_id": "e1",
        "conversation_id": "c1",
        "text": "بدور على شقة غرفتين في التجمع، آخري ١٠ مليون ومعايا مليون مقدم. الاستلام قبل ٢٠٢٩. ينفع أعاين السبت؟",
    }
