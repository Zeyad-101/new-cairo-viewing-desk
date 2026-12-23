from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


def test_local_budget_and_stop_no_network(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("Unexpected model call")

    monkeypatch.setattr("desk.extract._live", fail)
    result = predict(["budget 10m", "stop", "please change it"], "hybrid")
    assert result["action"] == "stopped"
    for t in result["turns"]:
        assert t["fields"] == {"price_max": 10_000_000}
        assert t["tokens"] == 0
        assert not t["provider_requested"]


def test_worker_matches_hybrid_and_remembers_mode(db, monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    turns = ["Fifth Settlement, 2 beds. Budget 10m. 1m down. Before 2029. Can I visit?",
             "280k quarterly"]
    for n, text in enumerate(turns):
        accept(Event(event_id=str(n), conversation_id="demo", text=text))
        assert drain(1)["review"] == 0
    assert db.execute("SELECT status FROM conversations").fetchone() == ("ready",)
    assert db.execute("SELECT DISTINCT extractor_mode FROM events").fetchall() == [("hybrid",)]
    assert db.execute("SELECT count(*) FROM messages WHERE kind='ask'").fetchone() == (1,)
    assert predict(turns, "hybrid")["action"] == "ready"


def test_worker_keeps_model_evidence_and_cancels_followup_on_opt_out(db, monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    sent = []

    def provider(text, prior, usage):
        sent.append((text, prior))
        return {"facts": [{"field": "price_max", "value": 8500000, "quote": "8.5m"}]}

    monkeypatch.setattr("desk.extract._live", provider)
    for i, text in enumerate(["2 beds", "My budget is 8.5m", "امسحوا رقمي", "hello"]):
        accept(Event(event_id=str(i), conversation_id="demo", text=text))
        drain(1)
    assert sent == [("My budget is 8.5m", ["2 beds"])]
    assert db.execute("SELECT value, evidence FROM facts WHERE field='price_max'").fetchone() == (
        8500000, "8.5m"
    )
    assert db.execute("SELECT status, due_at FROM conversations").fetchone() == ("stopped", None)
    assert db.execute("SELECT count(*) FROM events WHERE state = 'stopped'").fetchone() == (2,)
