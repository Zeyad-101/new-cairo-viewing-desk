"""Selective clarification must preserve every independent buyer requirement."""
import pytest

from desk.fields import Fact
from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "selective")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})


def run(*texts):
    return predict(list(texts), "hybrid", selective=True)["turns"]


def send(number, text):
    accept(Event(event_id=str(number), conversation_id="one", text=text))


@pytest.mark.parametrize("first,target,reply,expected", [
    ("Fifth Settlement. I will confirm my budget tomorrow.", "price_max", "10m", 10000000),
    ("التجمع، مش متأكد من المقدم", "down_max", "١.٢ مليون", 1200000),
    ("Not sure about my deposit", "down_max", "1.2m. Budget 10m", 1200000),
    ("Can I pay in installments?", "installment_max", "295k quarterly", 295000),
    ("Fifth Settlement. I'm not sure if I can visit", "wants_visit", "no", False),
    ("هأكد المقدم بكرة", "down_max", "١ مليون", 1000000),
])
def test_only_one_uncertainty_asks_then_resumes(first, target, reply, expected):
    ask, result = run(first, reply)
    assert ask["action"] == "ask" and ask["question"] == target and ask["clarification"]
    assert result["contextual"] and result["action"] == "ask"
    assert result["fields"][target] == expected
    assert not ask["provider_requested"] and not result["provider_requested"]


@pytest.mark.parametrize("suffix", [
    " Must be wheelchair accessible.", " It has to be soundproof.", " Only in a gated community.",
    " Not sure about my deposit.", " 10m if approved.", " Budget 12m.", " لازم يكون فيه مخزن.",
])
def test_partial_coverage_does_not_prompt(suffix):
    row, = run("Fifth Settlement. Not sure about my budget." + suffix)
    assert row["action"] == "review" and not row["clarification"]


@pytest.mark.parametrize("answer", ["Monthly", "300k", "300k per payment", "I don't know"])
def test_full_schedule_prompt_requires_both_halves(answer):
    ask, held = run("Can I pay in installments?", answer)
    assert ask["clarification"] and held["action"] == "review"
    assert not held["clarification"]


def test_compound_reply_preserves_the_other_facts(db):
    send(1, "Fifth Settlement. Not sure about my budget.")
    assert drain(1)["review"] == 0
    assert db.execute("SELECT question_field, clarification FROM messages").fetchall() == [
        ("price_max", True)]
    assert db.execute("SELECT due_at FROM conversations").fetchone() == (None,)
    send(2, "10m. 1m upfront. Two bedrooms")
    assert drain(1)["review"] == 0
    assert db.execute("SELECT event_id, field FROM facts ORDER BY field").fetchall() == [
        ("2", "bedrooms"), ("1", "district"), ("2", "down_max"), ("2", "price_max")]


def test_unsent_clarification_never_licenses_bare_reply(db):
    send(1, "Fifth Settlement. Not sure about my budget.")
    send(2, "10m")
    drain(2)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("review",)
    assert db.execute("SELECT count(*) FROM facts WHERE field='price_max'").fetchone() == (0,)


def test_complete_local_brief_needs_no_provider():
    row, = run("Two bedrooms in Fifth Settlement. Price cap 10.5m, 1m upfront. "
               "290k quarterly. Keys by end of 2029. I want to visit.")
    assert row["action"] == "ready" and not row["provider_requested"]


@pytest.mark.parametrize("aside,review", [
    ("I'm relocating", False), ("Buying for myself", False),
    ("Could you email a brochure?", False), ("شفت إعلانكم", False),
    ("I'm relocating if approved", True), ("Buying for myself with a pool", True),
])
def test_independent_context(monkeypatch, aside, review):
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [Fact(field="district", value="fifth_settlement",
                       quote="Fifth Settlement").model_dump()], "unresolved": False})
    row, = run(f"{aside}. Fifth Settlement")
    assert row["action"] == ("review" if review else "ask")


@pytest.mark.parametrize("choice", ["Let's stick to two bedrooms", "We decided on two bedrooms",
                                    "خلينا في غرفتين"])
def test_explicit_choice_with_new_request(choice):
    ask, row = run("I need either two or three bedrooms.", choice + ". I want to visit.")
    assert ask["clarification"] and row["contextual"]
    assert row["fields"]["bedrooms"] == 2 and row["fields"]["wants_visit"]


@pytest.mark.parametrize("request_text", [
    "I'd love to visit.", "Can we have a look at the flat?", "احجزولي معاينة",
])
def test_decision_followed_by_viewing(request_text):
    _, row = run("Either two or three bedrooms", "Let's go with two bedrooms. " + request_text)
    assert row["contextual"] and row["fields"]["wants_visit"] is True
    _, held = run("Either two or three bedrooms",
                  "Let's go with two bedrooms. " + request_text + " Only if parking is included.")
    assert held["action"] == "review"


def test_verify_one_model_call_without_semantic_fallback(monkeypatch):
    calls = []

    def provider(text, prior, usage):
        calls.append(text)
        usage.update(provider_response=True, total_tokens=70)
        return {"facts": [Fact(field="district", value="fifth_settlement",
                               quote="Fifth Settlement").model_dump()], "unresolved": False}

    monkeypatch.setattr("desk.extract._live", provider)
    text = "My family is looking in Fifth Settlement"
    row, = run(text)
    assert calls == [text] and row["action"] == "ask" and row["tokens"] == 70
    assert run(text + ". I need two kitchens.")[0]["action"] == "review"
