"""Review recovery should work identically in replay and across worker drains."""
import pytest

from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "stateful")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})


def run(*texts):
    return predict(list(texts), "hybrid", stateful=True)["turns"]


def send(*texts):
    for i, text in enumerate(texts):
        accept(Event(event_id=str(i), conversation_id="one", text=text))
        drain(1)


INTERRUPTED = ("Not sure about my budget", "Two bedrooms", "Budget 10m")
MULTIPLE = ("Not sure about my budget. Not sure about my deposit.", "Budget 10m", "1m upfront")


@pytest.mark.parametrize("turns,actions", [
    (INTERRUPTED, ["ask", "review", "ask"]),
    (MULTIPLE, ["review", "review", "ask"]),
    (INTERRUPTED[:2] + ("10m",), ["ask", "review", "review"]),
    (INTERRUPTED[:2] + ("1m upfront",), ["ask", "review", "review"]),
    (INTERRUPTED[:2] + ("stop", "Budget 10m"), ["ask", "review", "stopped", "stopped"]),
    (("Not sure about my budget", "Must have a pool", "Budget 10m"), ["ask", "review", "review"]),
    (("I doubt I can pay 290k quarterly", "290k quarterly"), ["review", "review"]),
])
def test_replay_review_boundary(turns, actions):
    rows = run(*turns)
    assert [t["action"] for t in rows] == actions
    if turns == INTERRUPTED:
        assert rows[-1]["fields"] == {"bedrooms": 2, "price_max": 10000000}
        assert not any(t["provider_requested"] for t in rows)


@pytest.mark.parametrize("turns", [INTERRUPTED, MULTIPLE])
def test_postgres_reconstructs_open_evidence(db, turns):
    send(*turns)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("ask",)
    assert db.execute("SELECT state FROM events ORDER BY sequence").fetchall() == [("done",)] * 3
    facts = db.execute("SELECT event_id, field, evidence FROM facts ORDER BY event_id").fetchall()
    assert [f[0] for f in facts] == ["1", "2"]
    assert all(quote in turns[int(event)] for event, _, quote in facts)
    assert db.execute("SELECT failure_reason FROM events WHERE sequence=2").fetchone()[0]


def test_manual_hold_survives_restatement(db):
    send("I doubt I can pay 290k quarterly", "290k quarterly")
    assert db.execute("SELECT status FROM conversations").fetchone() == ("review",)
    assert db.execute("SELECT count(*) FROM facts").fetchone() == (0,)


@pytest.mark.parametrize("subject", [
    "for two apartments", "for a different apartment", "for an office", "for another buyer",
    "for my friend's flat", "is a mistake", "is an example", "excluding interest",
])
def test_budget_on_another_inquiry_does_not_recover(monkeypatch, subject):
    from desk.qualification import covered

    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [f.model_dump() for f in covered("Budget 10m")], "unresolved": False})
    first = ("Fifth Settlement. Not sure about my budget. 1m upfront. "
             "290k quarterly. Keys by end of 2029. I want to visit.")
    row = run(first, "Two bedrooms", "Budget 10m " + subject)[-1]
    assert row["action"] == "review" and "price_max" not in row["fields"]
