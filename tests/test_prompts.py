"""Clarifications carry only the missing detail and preserve its evidence trail."""

import pytest

from desk.queries import detail
from desk.store import Event, accept, emit_once


def issue(field, choices=()):
    from desk.clarification import Issue

    return Issue(field=field, choices=choices, peers=[], fragment="untrusted words")


def enqueue(event_id, text, cid="a"):
    accept(Event(conversation_id=cid, event_id=event_id, text=text))


@pytest.mark.parametrize("field,choices,language,required", [
    ("bedrooms", (2, 3), "en", ("2", "3", "bedroom")),
    ("bedrooms", (3, 4), "ar", ("٣", "٤", "نوم")),
    ("price_max", (), "mixed", ("budget", "جنيه")),
    ("price_max", (9000000, 10000000), "en", ("total", "9,000,000", "10,000,000")),
    ("down_max", (900000, 1200000), "ar", ("مقدم", "٩٠٠٬٠٠٠", "١٬٢٠٠٬٠٠٠")),
    ("down_max", (), "ar", ("مقدم", "جنيه")),
    ("installment_max", (280000,), "en", ("280,000", "monthly", "quarterly")),
    ("cadence", ("monthly",), "ar", ("كل شهر", "جنيه")),
    ("cadence", ("quarterly",), "mixed", ("quarterly", "جنيه")),
    ("wants_visit", (), "en", ("yes", "no", "viewing")),
    ("amount_role", (1500000,), "en", ("1,500,000", "total", "down", "installment")),
    ("amount_role", (900000,), "ar", ("٩٠٠", "مقدم", "قسط", "إجمالي")),
])
def test_prompt_asks_about_just_the_unresolved_detail(field, choices, language, required):
    from desk.prompts import question

    body = question(issue(field, choices), language)
    assert all(word in body.lower() for word in required)
    assert "untrusted" not in body


@pytest.mark.parametrize("field,choices,stored", [
    ("amount_role", (950000,), None),
    ("cadence", ("monthly",), "installment_max"),
    ("installment_max", (220000,), "installment_max"),
    ("bedrooms", (2, 3), "bedrooms"),
])
def test_issue_delivery_is_deduplicated_and_does_not_assume_a_role(db, field, choices, stored):
    from desk.prompts import ask_issue

    enqueue("e1", "unresolved detail")
    pending = issue(field, choices)
    assert ask_issue(db, "a", "e1", pending, "en")
    assert not ask_issue(db, "a", "e1", pending, "en")
    assert db.execute("SELECT dedupe_key, kind, question_field, clarification FROM messages").fetchall() == [
        ("clarify/e1", "ask", stored, True)
    ]
    enqueue("e2", "still uncertain")
    assert not ask_issue(db, "a", "e2", pending, "en")


def test_question_must_belong_to_the_current_active_event(db):
    from desk.prompts import ask_issue

    pending = issue("down_max")
    enqueue("old", "15% down")
    enqueue("other", "hello", cid="b")
    assert not ask_issue(db, "b", "old", pending, "en")
    enqueue("new", "20% down")
    assert not ask_issue(db, "a", "old", pending, "en")
    assert emit_once(db, "a", "ask/new", "ask", "Already asked")
    assert not ask_issue(db, "a", "new", pending, "en")
    enqueue("last", "Please stop contacting me")
    assert not ask_issue(db, "a", "last", pending, "en")
    assert db.execute("SELECT count(*) FROM messages").fetchone() == (1,)


def test_consultant_sees_the_question_that_explains_a_short_reply(db):
    from desk.prompts import ask_issue

    enqueue("first", "2 or 3 bedrooms")
    assert ask_issue(db, "a", "first", issue("bedrooms", (2, 3)), "en")
    enqueue("reply", "3")
    db.execute("UPDATE events SET state='done', extractor_mode='hybrid'")
    db.execute("INSERT INTO facts VALUES ('reply', 'bedrooms', '3', '3', 2)")
    record = detail("a")
    prompt = next(row["body"] for row in record["transcript"] if row["kind"] == "ask")
    assert record["facts"]["bedrooms"]["question"] == prompt


def test_frequency_reply_keeps_the_installment_prompt_on_its_own_fact(db):
    from desk.prompts import ask_issue

    enqueue("first", "250k per installment")
    assert ask_issue(db, "a", "first", issue("installment_max", (250000,)), "en")
    enqueue("reply", "Quarterly. Two bedrooms.")
    db.execute("UPDATE events SET state='done', extractor_mode='hybrid'")
    db.execute("""INSERT INTO facts VALUES ('reply', 'cadence', '"quarterly"', 'Quarterly', 2),
                                           ('reply', 'bedrooms', '2', 'Two bedrooms', 2)""")
    facts = detail("a")["facts"]
    assert "250,000" in facts["cadence"]["question"]
    assert "question" not in facts["bedrooms"]
