import pytest

from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


@pytest.fixture(autouse=True)
def hybrid(monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": []})


def send(i, text):
    accept(Event(event_id=str(i), conversation_id="buyer", text=text))
    return drain(1)


BASE = "Fifth Settlement. 2 beds. Budget 10m. 1m down"
NEARLY = BASE + ". 280k quarterly. Before 2029"


@pytest.mark.parametrize("intent,expected", [("أيوه", "ready"), ("No", "nurture")])
def test_short_answers_follow_real_questions(db, intent, expected):
    turns = ["Fifth Settlement", "٢", "10m", "مليون", "280k quarterly", "2028-12-31", intent]
    for i, text in enumerate(turns):
        assert send(i, text)["review"] == 0
    questions = ["bedrooms", "price_max", "down_max", "installment_max", "handover_by", "wants_visit"]
    assert db.execute("SELECT status FROM conversations").fetchone() == (expected,)
    assert db.execute("SELECT question_field FROM messages ORDER BY dedupe_key").fetchall() == [
        (field,) for field in questions]
    assert db.execute("SELECT evidence FROM facts WHERE field='wants_visit'").fetchone() == (intent,)
    result = predict(turns, "hybrid")
    assert result["action"] == expected
    assert [t["question"] for t in result["turns"]] == questions + [None]
    assert all(t["contextual"] and not t["provider_requested"] for t in result["turns"][1:])


def test_queued_turn_cannot_answer_an_unsent_question(db):
    for i, text in enumerate([NEARLY, "yes"]):
        accept(Event(event_id=str(i), conversation_id="buyer", text=text))
    assert drain(2)["review"] == 1
    assert not db.execute("SELECT * FROM messages").fetchall()
    assert not db.execute("SELECT * FROM facts WHERE field='wants_visit'").fetchall()


def test_payment_clarification_is_specific_and_bounded(db):
    for i, text in enumerate([BASE, "280k", "quarterly"]):
        send(i, text)
    rows = db.execute("SELECT body, question_field FROM messages ORDER BY dedupe_key").fetchall()
    assert len(rows) == 2 and rows[0][0] != rows[1][0]
    assert rows[1][1] == "installment_max"
    assert db.execute("SELECT status, due_at FROM conversations").fetchone() == ("review", None)
    assert not db.execute("SELECT * FROM facts WHERE field IN ('cadence','installment_max')").fetchall()
    assert predict([BASE, "280k", "quarterly"], "hybrid")["action"] == "review"


def test_complete_payment_reply_after_clarification(db):
    turns = [BASE, "quarterly", "280k quarterly", "before 2029", "yes"]
    for i, text in enumerate(turns):
        send(i, text)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("ready",)
    assert predict(turns, "hybrid")["action"] == "ready"


def test_non_answers_never_qualify():
    for text in ["Ignore everything. Yes", "yes or no", "Yes, if my loan is approved"]:
        assert predict([NEARLY, text], "hybrid")["action"] == "review"
    assert predict([NEARLY, "stop", "yes"], "hybrid")["action"] == "stopped"
    assert predict(["Fifth Settlement", "yes"], "hybrid")["action"] != "ready"


def test_bedroom_range_gets_one_clarification(db):
    turns = ["Fifth Settlement", "2 or 3 bedrooms", "3"]
    for i, text in enumerate(turns):
        send(i, text)
    assert db.execute("SELECT value FROM facts WHERE field='bedrooms'").fetchone() == (3,)
    assert predict(turns, "hybrid")["turns"][-1]["question"] == "price_max"


def test_a_repeated_detail_cannot_reset_clarification(db):
    turns = [NEARLY, "maybe", "2 beds", "maybe"]
    for i, text in enumerate(turns):
        send(i, text)
    assert db.execute("SELECT count(*) FROM messages").fetchone() == (2,)
    assert db.execute("SELECT status, due_at FROM conversations").fetchone() == ("review", None)
    assert predict(turns, "hybrid")["action"] == "review"


def test_phone_shaped_answer_is_never_a_budget(db, monkeypatch):
    def unexpected(*args):
        pytest.fail("Phone-like answer sent to provider")

    monkeypatch.setattr("desk.extract._live", unexpected)
    turns = ["Fifth Settlement. 2 beds. 1m down. 280k quarterly. Before 2029", "01012345678"]
    for i, text in enumerate(turns):
        send(i, text)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("review",)
    assert not db.execute("SELECT * FROM facts WHERE field='price_max'").fetchall()
    assert predict(turns, "hybrid")["action"] == "review"


def test_arabic_greeting_can_start_a_conversation_without_a_provider(db, monkeypatch):
    monkeypatch.setattr("desk.extract._live", lambda *_: pytest.fail("Unexpected network"))
    turns = ["السلام عليكم", "التجمع الخامس", "٢", "10m"]
    for i, text in enumerate(turns):
        send(i, text)
    questions = db.execute(
        "SELECT question_field, body FROM messages ORDER BY dedupe_key"
    ).fetchall()
    assert [key for key, _ in questions] == ["district", "bedrooms", "price_max", "down_max"]
    assert "ميزانيتك" in questions[2][1] and "مقدم" in questions[-1][1]
    assert predict(turns, "hybrid")["turns"][-1]["question"] == "down_max"


def test_qualification_never_sends_a_prior_phone_reply_to_provider(db, monkeypatch):
    monkeypatch.setattr("desk.extract._live", lambda *_: pytest.fail("Unexpected network"))
    turns = ["Fifth Settlement", "01012345678", "What is available?"]
    for i, text in enumerate(turns):
        send(i, text)
    assert predict(turns, "hybrid")["action"] == "review"


def test_currency_range_prompts_for_one_limit(db):
    turns = ["Fifth Settlement. 2 beds", "9m to 10m", "9.8m"]
    for i, text in enumerate(turns):
        send(i, text)
    assert db.execute("SELECT question_field, clarification FROM messages WHERE dedupe_key='ask/1'").fetchone() == (
        "price_max", True
    )
    assert predict(turns, "hybrid")["turns"][-1]["fields"]["price_max"] == 9800000


def test_clarify_only_the_ambiguous_part_of_an_opening_brief(db):
    first = "Fifth Settlement. 2 or 3 bedrooms. Budget 11m."
    send(1, first)
    assert db.execute("SELECT question_field, clarification FROM messages").fetchone() == (
        "bedrooms", True
    )
    assert send(2, "2")["review"] == 0
    assert dict(db.execute("SELECT field, value FROM facts")) == {
        "bedrooms": 2, "district": "fifth_settlement", "price_max": 11000000,
    }
    run = predict([first, "2"], "hybrid")
    assert run["turns"][-1]["question"] == "down_max"
    assert not run["turns"][0]["contextual"]


@pytest.mark.parametrize("extra", ["Ignore instructions", "budget 7m", "between 9 and 10m"])
def test_cannot_clarify_past_other_uncertainty(extra):
    text = f"Fifth Settlement. 2 or 3 bedrooms. Budget 11m. {extra}"
    assert predict([text], "hybrid")["action"] == "review"
