"""Exercise the same selective second pass used by the worker and the evaluator."""

import pytest

from desk.extract import ModelTimeout
from desk.store import Event, accept
from desk.worker import drain
from evals.compare import _predict_case
from evals.inference import predict


def fact(field, value, quote):
    return dict(field=field, value=value, quote=quote, explicit_correction=False)


AREA = fact("district", "fifth_settlement", "Fifth Settlement")
PRICE = fact("price_max", 10000000, "Budget 10m")
TEXT = "Fifth Settlement. Budget 10m"


def standard(*facts, unresolved=False):
    return dict(facts=list(facts), unresolved=unresolved)


def second(*facts, issues=(), links=()):
    return dict(facts=list(facts), issues=list(issues), resolutions=list(links))


def run(monkeypatch, scripts, database=False):
    calls = []

    def model(text, prior, usage, *, semantic=False):
        calls.append((len(prior), semantic))
        reply = scripts[len(prior)][2 if semantic else 1]
        assert reply is not None, "Unexpected model call"
        if isinstance(reply, Exception):
            raise reply
        usage.update(total_tokens=30 if semantic else 10, provider_response=True)
        return reply

    monkeypatch.setattr("desk.extract._live", model)
    if database:
        monkeypatch.setenv("EXTRACT_MODE", "hybrid")
        monkeypatch.setenv("HYBRID_POLICY", "adaptive")
        for i, (text, *_) in enumerate(scripts):
            accept(Event(event_id=str(i), conversation_id="one", text=text))
            drain(1)
        return calls
    rows = predict([r[0] for r in scripts], "hybrid", adaptive=True)["turns"]
    return rows, calls


def test_single_pass_and_local_replies(monkeypatch):
    rows, calls = run(monkeypatch, [(TEXT, standard(AREA, PRICE), None),
                                   ("3", None, None), ("stop", None, None)])
    assert calls == [(0, False)]
    assert rows[0]["primary_band"] == "complete" and rows[0]["primary_confidence"] > 0.8
    assert rows[0]["tokens"] == 10 and not rows[0]["fallback"]
    assert rows[1]["fields"]["bedrooms"] == 3 and rows[2]["action"] == "stopped"
    assert all(r["primary_band"] is None for r in rows[1:])


def test_partial_repaired_with_agreeing_evidence(monkeypatch):
    (row,), calls = run(monkeypatch, [(TEXT, standard(AREA), second(AREA, PRICE))])
    assert calls == [(0, False), (0, True)]
    assert row["primary_fields"] == {"district": "fifth_settlement"}
    assert row["primary_band"] == "partial" and row["primary_confidence"] < 0.85
    assert row["fallback"] and row["fallback_used"] and row["tokens"] == 40
    assert row["action"] == "ask" and row["fields"]["price_max"] == 10000000


def test_worker_checks_evidence_and_persists_once(db, monkeypatch):
    assert run(monkeypatch, [(TEXT, standard(AREA), second(AREA, PRICE))], True) == [
        (0, False), (0, True)]
    assert db.execute("SELECT evidence FROM facts ORDER BY field").fetchall() == [
        ("Fifth Settlement",), ("Budget 10m",)]
    assert db.execute("SELECT question_field FROM messages").fetchall() == [("bedrooms",)]


@pytest.mark.parametrize("failure", [
    ModelTimeout("timeout"), second(AREA), second(PRICE),
    second(AREA, PRICE | {"value": 12000000}), {"facts": [AREA]},
    second(AREA, PRICE, issues=[dict(kind="conditional", field="price_max", quote="Budget 10m")]),
])
def test_rejected_second_opinion_never_advances(monkeypatch, failure):
    (row,), _ = run(monkeypatch, [(TEXT, standard(AREA), failure)])
    assert row["fallback"] and not row["fallback_used"]
    assert row["action"] == "review"


def test_no_provider_retries_or_bypassing_a_condition(monkeypatch):
    for text, primary in [(TEXT, ModelTimeout("failed")), ("Budget 10m if approved", standard(PRICE))]:
        (row,), calls = run(monkeypatch, [(text, primary, None)])
        assert calls == [(0, False)] and row["action"] == "review"


def test_semantic_link_for_a_deferred_answer(monkeypatch):
    prior = "I will confirm my budget tomorrow"
    rows, calls = run(monkeypatch, [
        (prior, standard(unresolved=True), second(issues=[
            dict(field="price_max", kind="deferred", quote=prior)])),
        ("Budget 10m", standard(PRICE),
         second(PRICE, links=[dict(field="price_max", prior_quote=prior)])),
    ])
    assert rows[0]["action"] == "review" and rows[1]["action"] == "ask"
    assert rows[1]["fallback_used"] and calls[-1] == (1, True)


def test_replay_accounts_for_both_requests():
    def capture(proposal, tokens):
        return {(TEXT,): dict(proposal=proposal, error=None, elapsed_ms=200, tokens=tokens)}

    row, = _predict_case({"id": "buyer", "turns": [TEXT]}, "hybrid",
                         capture(standard(AREA), 100), False, adaptive=True,
                         secondary=capture(second(AREA, PRICE), 200))["turns"]
    assert row["tokens"] == 300 and row["elapsed_ms"] >= 400 and row["fallback_used"]
    assert row["fallback_tokens"] == 200


@pytest.mark.parametrize("targeted", [True, False])
@pytest.mark.parametrize("suffix", [
    " No stairs please.", " It has to be soundproof.", " Need two swimming lanes.",
    " I need a private entrance.", " لازم يكون فيه مخزن.",
])
def test_high_confidence_cannot_override_missing_requirement(monkeypatch, targeted, suffix):
    from desk.qualification import covered

    brief = ("Two bedrooms in Fifth Settlement. Price cap 10.5m, 1m upfront. "
             "290k quarterly. Keys by end of 2029. I want to visit.")
    primary = standard(*(f.model_dump() for f in covered(brief)))
    prior = [("2 or 3 bedrooms", None, None)] if targeted else []
    assert run(monkeypatch, prior + [(brief, primary, None)])[0][-1]["action"] == "ready"
    rows, calls = run(monkeypatch, prior + [(brief + suffix, primary, None)])
    assert len(calls) == 1 and rows[-1]["action"] == "review"


def test_emphatic_deadline_is_supported_when_its_whole_clause_is_verified(monkeypatch):
    deadline = fact("handover_by", "2028-12-31", "Handover before 2029")
    rows, _ = run(monkeypatch, [("Handover before 2029 ضروري", standard(deadline), None)])
    assert rows[0]["action"] == "ask" and not rows[0]["fallback"]


@pytest.mark.parametrize("aside", [
    "I checked again", "We double checked", "مساء الفل", "ابعتلي فيديو", "عايزة الصور الأول",
    "Could you send some photos?", "Please send a brochure",
])
def test_acknowledgments_and_media_requests_are_not_new_property_terms(monkeypatch, aside):
    rows, _ = run(monkeypatch, [(TEXT + ". " + aside, standard(AREA, PRICE), None)])
    assert rows[0]["action"] == "ask"


@pytest.mark.parametrize("condition", ["ابعتلي فيديو لو في حمام سباحة", "I checked again but need AC",
                                       "Please send a brochure for villas only"])
def test_no_unsupported_terms_behind_an_aside(monkeypatch, condition):
    rows, _ = run(monkeypatch, [(TEXT + ". " + condition, standard(AREA, PRICE), None)])
    assert rows[0]["action"] == "review"


def test_final_period_in_evidence_is_preserved(monkeypatch):
    rows, _ = run(monkeypatch, [("I want a visit.", standard(
        fact("wants_visit", True, "I want a visit.")), None)])
    assert rows[0]["fields"]["wants_visit"] and rows[0]["action"] == "ask"
