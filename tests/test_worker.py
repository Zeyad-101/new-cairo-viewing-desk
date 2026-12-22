import pytest
from psycopg.errors import CheckViolation

from desk import extract, worker
from desk.extract import ReviewRequired
from desk.fields import Fact
from desk.store import Event, accept


def enqueue(event_id, text, cid="c1"):
    accept(Event(event_id=event_id, conversation_id=cid, text=text))


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.delenv("EXTRACT_MODE", raising=False)
    monkeypatch.setattr(extract, "extract", lambda text, history, mode: [
        Fact(field="bedrooms", value=2, quote=text)
    ])
    return extract


@pytest.mark.parametrize("text,language,word", [
    ("2 bedrooms", "en", "district"),
    ("٢ غرف", "ar", "منطقة"),
    ("عايز 2 bedrooms", "mixed", "district"),
])
def test_question_metadata_and_deadline(db, provider, text, language, word):
    enqueue("e1", text)
    assert worker.drain(1) == {"processed": 1, "review": 0}
    assert worker.drain(1) == {"processed": 0, "review": 0}
    assert db.execute("""
        SELECT state, language, extractor_mode, claim_token, lease_until, failure_reason
        FROM events
    """).fetchone() == ("done", language, "replay", None, None, None)
    [(key, body, status, delay)] = db.execute("""
        SELECT dedupe_key, body, status, due_at - created_at
        FROM messages JOIN conversations ON id = conversation_id
    """).fetchall()
    assert (key, status, delay.total_seconds()) == ("ask/e1", "ask", 86400)
    assert word in body.lower()


def test_inflight_turn_blocks_only_its_conversation_and_skips_obsolete_ask(db, provider):
    enqueue("e1", "Fifth Settlement")

    def infer(text, history, mode):
        if text == "Fifth Settlement":
            assert not history
            assert db.execute("""
                SELECT state, lease_until BETWEEN now() + interval '55 seconds'
                    AND now() + interval '60 seconds' FROM events
            """).fetchone() == ("processing", True)
            enqueue("e2", "two bedrooms")
            enqueue("e3", "three bedrooms", "c2")
            assert worker.drain(2) == {"processed": 1, "review": 0}
            return [Fact(field="district", value="fifth_settlement", quote=text)]
        if text == "two bedrooms":
            assert history == [{"text": "Fifth Settlement"}]
            return [Fact(field="bedrooms", value=2, quote=text)]
        assert text == "three bedrooms" and history == []
        return [Fact(field="bedrooms", value=3, quote=text)]

    provider.extract = infer
    assert worker.drain(1)["processed"] == 1
    assert db.execute("SELECT due_at FROM conversations WHERE id = 'c1'").fetchone() == (None,)
    assert worker.drain(1)["processed"] == 1
    assert db.execute("SELECT dedupe_key FROM messages ORDER BY 1").fetchall() == [
        ("ask/e2",), ("ask/e3",)
    ]
    assert db.execute("""
        SELECT field, revision FROM facts JOIN events USING (event_id)
        WHERE conversation_id = 'c1' ORDER BY revision
    """).fetchall() == [
        ("district", 1), ("bedrooms", 2)
    ]


@pytest.mark.parametrize("change", ["expiry", "replacement", "stop"])
def test_stale_result_cannot_write(db, provider, change):
    enqueue("e1", "two bedrooms")
    original = provider.extract

    def infer(text, history, mode):
        if change == "stop":
            enqueue("e2", "stop")
        elif change == "replacement":
            db.execute("UPDATE events SET claim_token = gen_random_uuid()")
        else:
            db.execute("UPDATE events SET lease_until = now()")
        return [Fact(field="bedrooms", value=2, quote=text)]

    provider.extract = infer
    assert worker.drain(1) == {"processed": 0, "review": 0}
    assert not db.execute("SELECT * FROM facts").fetchall()
    assert not db.execute("SELECT * FROM messages").fetchall()
    expected = "stopped" if change == "stop" else "processing"
    assert db.execute("SELECT state FROM events WHERE event_id = 'e1'").fetchone() == (expected,)
    if change == "expiry":
        provider.extract = original
        assert worker.drain(1)["processed"] == 1


def test_provider_failure_routes_to_review_and_clears_previous_due_time(db, provider, monkeypatch):
    enqueue("e1", "two bedrooms")
    worker.drain(1)

    def timeout(text, history, mode):
        assert mode == "live"
        raise ReviewRequired("timeout")

    monkeypatch.setenv("EXTRACT_MODE", "live")
    provider.extract = timeout
    enqueue("e2", "I have a question")
    assert worker.drain(1) == {"processed": 1, "review": 1}
    assert db.execute("""
        SELECT status, due_at, state, extractor_mode, failure_reason
        FROM conversations JOIN events ON id = conversation_id WHERE event_id = 'e2'
    """).fetchone() == ("review", None, "review", "live", "timeout")
    assert db.execute("SELECT dedupe_key FROM messages").fetchall() == [("ask/e1",)]


def test_failed_delivery_rolls_back_completion_and_facts(db, provider):
    enqueue("e1", "two bedrooms")
    db.execute("ALTER TABLE messages ADD CONSTRAINT fail_write CHECK (false)")
    try:
        with pytest.raises(CheckViolation):
            worker.drain(1)
    finally:
        db.execute("ALTER TABLE messages DROP CONSTRAINT fail_write")
    assert db.execute("SELECT state FROM events").fetchone() == ("processing",)
    assert db.execute("SELECT status, due_at FROM conversations").fetchone() == ("pending", None)
    assert not db.execute("SELECT * FROM facts").fetchall()
