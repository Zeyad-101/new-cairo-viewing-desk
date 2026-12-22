from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from psycopg.errors import CheckViolation

from desk.actions import Action, assign
from desk.jobs import remind
from desk.sessions import Session
from desk.store import Event, accept
from desk.worker import drain


def assign_agent():
    assign("c1", Action(revision=1, reason="Follow up"),
           Session(role="consultant", subject="Dina", csrf="test"))


@pytest.fixture
def question(db, event, monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "replay")

    def ask(assigned=False):
        accept(Event(**(event | {"event_id": "a/b_%"})))
        if assigned:
            assign_agent()
        assert drain(1) == {"processed": 1, "review": 0}
        return db.execute("""
            SELECT due_at, body FROM conversations JOIN messages ON id = conversation_id
            WHERE kind = 'ask'
        """).fetchone()

    return ask


@pytest.mark.parametrize("delay", [0, 1])
def test_one_local_reminder_at_or_after_deadline(db, question, delay):
    due, body = question(assigned=True)
    assert remind(due - timedelta(microseconds=1)) == {"emitted": 0}
    assert remind(due + timedelta(hours=delay)) == {"emitted": 1}
    assert db.execute("SELECT due_at FROM conversations").fetchone() == (None,)
    # A replay of the deadline must not duplicate an already delivered reminder.
    db.execute("UPDATE conversations SET due_at = %s, due_revision = revision", (due,))
    assert remind(due + timedelta(days=1)) == {"emitted": 0}
    assert db.execute("SELECT due_at FROM conversations").fetchone() == (None,)
    [(key, text)] = db.execute(
        "SELECT dedupe_key, body FROM messages WHERE kind = 'reminder'"
    ).fetchall()
    assert key == "reminder/a/b_%"
    assert body in text


@pytest.mark.parametrize("change", ["queued", "answered", "stop", "assign", "revision", "review"])
def test_stale_reminder_stays_silent(db, question, change):
    due, _ = question()
    if change == "assign":
        assign_agent()
    elif change == "revision":
        db.execute("UPDATE conversations SET revision = revision + 1")
    elif change == "review":
        db.execute("UPDATE conversations SET status = 'review'")
    else:
        text = "stop" if change == "stop" else "٢٨٠ ألف كل ٣ شهور بالكتير."
        accept(Event(event_id="b_%", conversation_id="c1", text=text))
        if change == "answered":
            assert drain(1) == {"processed": 1, "review": 0}
        # Even a restored stale deadline cannot override a newer event or a stop.
        db.execute("UPDATE conversations SET due_at = %s", (due,))
    assert remind(due) == {"emitted": 0}
    assert db.execute("SELECT kind FROM messages").fetchall() == [("ask",)]


def test_health_requires_reminder_migration(db):
    from desk.store import ready

    db.execute("ALTER TABLE conversations RENAME COLUMN due_revision TO missing_revision")
    try:
        assert not ready()
    finally:
        db.execute("ALTER TABLE conversations RENAME COLUMN missing_revision TO due_revision")


def test_assignment_transaction_started_before_question(db, question):
    due, _ = question()
    assign_agent()
    db.execute("UPDATE audit SET created_at = now() - interval '1 minute'")
    assert remind(due) == {"emitted": 0}


def test_question_key_uses_literal_event_id(db, question):
    due, _ = question()
    db.execute("UPDATE messages SET dedupe_key = 'ask/a/bXYZ'")
    assert remind(due) == {"emitted": 0}
    assert db.execute("SELECT kind FROM messages").fetchall() == [("ask",)]


def test_failed_delivery_preserves_deadline_for_retry(db, question):
    due, _ = question()
    db.execute("ALTER TABLE messages ADD CONSTRAINT fail_reminder CHECK (kind != 'reminder')")
    try:
        with pytest.raises(CheckViolation):
            remind(due)
    finally:
        db.execute("ALTER TABLE messages DROP CONSTRAINT fail_reminder")
    assert db.execute("SELECT due_at FROM conversations").fetchone() == (due,)
    assert remind(due) == {"emitted": 1}


def test_concurrent_ticks_emit_once(db, question):
    due, _ = question()
    barrier = Barrier(2)

    def tick():
        barrier.wait(timeout=5)
        return remind(due)["emitted"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        ticks = [pool.submit(tick) for _ in range(2)]
        assert sorted(t.result() for t in ticks) == [0, 1]
    assert db.execute("SELECT count(*) FROM messages WHERE kind='reminder'").fetchone() == (1,)
