import pytest

from desk import store


@pytest.mark.parametrize("text", ["Please stop messaging", "Stop texting", "Please stop calling"])
def test_short_contact_commands(text):
    assert store.is_stop_request(text)


@pytest.mark.parametrize("text", [
    "مش عايز أي رسائل تاني", "مش عايزة اي رسايل", "لو سمحت مش عايزه أى رسائل تاني",
])
def test_any_messages_is_an_opt_out(text):
    assert store.is_stop_request(text)
    assert not store.is_stop_request(f"هو قال «{text}»")
    assert not store.is_stop_request(text, legacy=True)


def test_message_preference_is_not_a_blanket_stop():
    assert not store.is_stop_request("مش عايز أي رسائل صوتية، اكتب لي هنا")


def send(event_id, text, cid="c1"):
    return store.accept(store.Event(event_id=event_id, conversation_id=cid, text=text))


@pytest.mark.parametrize("text", [
    "STOP!", "Please stop contacting me.", "No thanks, unsubscribe me",
    "Don't message me again", "وقف الرسائل", "من فضلك أوقف الرّسائل!",
    "شكرا، متبعتليش تاني", "لا تتواصل معي", "مش عايز رسائل تاني",
    "Stop contacting me now", "Please stop texting me again", "Stop please",
    "Please stop contacting me about apartments",
    "Stop sending messages", "Please stop all messages",
    "I want to unsubscribe", "No thanks please stop contacting me",
    "لو سمحت وقف الرسايل", "من فضلك ما تبعتليش رسائل تاني", "مش عايز أي رسائل تاني",
])
def test_stop_is_immediate_and_sticky(db, text):
    receipt = send("s", text)
    stopped_at, status = db.execute("SELECT stopped_at, status FROM conversations").fetchone()
    assert stopped_at is not None and status == "stopped"
    assert send("s", text) == receipt
    assert send("later", "Can I visit?")["sequence"] == 2
    assert db.execute("SELECT stopped_at, status, revision FROM conversations").fetchone() == (
        stopped_at, "stopped", 2
    )
    assert db.execute("SELECT state FROM events").fetchall() == [("stopped",), ("stopped",)]


@pytest.mark.parametrize("text", [
    "Don't stop contacting me", "Please do not unsubscribe me",
    "I don't want to stop messages", "Is there a bus stop?",
    "مش عايز اوقف الرسائل", "لا توقف الرسائل", "ما توقفش الرسائل",
    "Stop by the gallery", "Please stop by on Saturday",
    "Don't stop sending messages", "Please don't stop all messages",
    "I don't want to unsubscribe", "No thanks please don't stop contacting me",
])
def test_negation_or_unrelated_stop_keeps_queue_active(db, text):
    send("e1", text)
    assert db.execute("SELECT stopped_at FROM conversations").fetchone() == (None,)
    assert db.execute("SELECT state FROM events").fetchone() == ("queued",)


def test_stop_cancels_pending_work_only_for_this_conversation(db):
    send("other", "hello", "c2")
    send("done", "hello")
    send("claimed", "ready")
    send("queued", "waiting")
    db.execute("UPDATE conversations SET due_at = now() WHERE id = 'c1'")
    db.execute("UPDATE events SET state = 'done' WHERE event_id = 'done'")
    db.execute("""UPDATE events SET state = 'processing', lease_until = now() + interval '1 minute',
                  claim_token = gen_random_uuid() WHERE event_id = 'claimed'""")
    send("stop", "stop contacting me")
    assert db.execute("SELECT due_at FROM conversations WHERE id = 'c1'").fetchone() == (None,)
    assert db.execute(
        "SELECT event_id, state, lease_until, claim_token FROM events ORDER BY event_id"
    ).fetchall() == [
        ("claimed", "stopped", None, None),
        ("done", "done", None, None),
        ("other", "queued", None, None),
        ("queued", "stopped", None, None),
        ("stop", "stopped", None, None),
    ]


def test_late_worker_cannot_emit_after_stop(db):
    send("first", "hello")
    with store.connect() as worker:
        assert worker.execute("SELECT stopped_at FROM conversations").fetchone() == (None,)
        send("second", "وقف الرسائل")
        assert not store.emit_once(worker, "c1", "ask/first", "ask", "How many rooms?")
    assert db.execute("SELECT body FROM messages").fetchall() == []


def test_emit_once_preserves_original_and_obeys_caller_rollback(db):
    send("first", "hello")
    with store.connect() as worker:
        assert store.emit_once(worker, "c1", "ask/first", "ask", "rollback")
        worker.rollback()
        assert store.emit_once(worker, "c1", "ask/first", "ask", "original")
        assert not store.emit_once(worker, "c1", "ask/first", "ask", "retry")
    assert db.execute("SELECT conversation_id, kind, body FROM messages").fetchall() == [
        ("c1", "ask", "original")
    ]
