"""The semantic contract is opt-in and supplies evidence, never actions."""
import json
from pathlib import Path

import httpx
import pytest

from desk import extract
from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


def test_semantic_prompt_is_isolated(monkeypatch):
    monkeypatch.setenv("MODEL_URL", "http://localhost:9999/chat")
    monkeypatch.setenv("MODEL_ID", "mock")
    monkeypatch.setenv("MODEL_API_KEY", "dummy")
    requests = []

    def post(client, url, **kwargs):
        requests.append(kwargs["json"]["messages"])
        return httpx.Response(200, request=httpx.Request("POST", url), json={"choices": [
            {"finish_reason": "stop", "message": {"role": "assistant", "content": "{}"}}
        ]})

    monkeypatch.setattr(httpx.Client, "post", post)
    for flag in (True, False):
        extract._live("Now 9m", ["Earlier"], {}, semantic=flag)
    for messages, name in zip(requests, ("semantic", "qualify"), strict=True):
        assert messages[0]["content"] == Path(f"prompts/{name}.txt").read_text("utf8")
        assert json.loads(messages[1]["content"]) == {"history": ["Earlier"], "current": "Now 9m"}


def fact(field, value, quote, correction=False):
    return dict(field=field, value=value, quote=quote, explicit_correction=correction)


AREA = fact("district", "fifth_settlement", "Fifth Settlement")
PRICE = fact("price_max", 10000000, "Budget 10m")
LATER = "I will confirm my budget tomorrow"
START = f"Fifth Settlement. {LATER}."


def proposal(*facts, issues=(), links=()):
    return dict(facts=list(facts), issues=list(issues), resolutions=list(links))


def pending(field="price_max", quote=LATER):
    return dict(kind="deferred", field=field, quote=quote)


def link(field="price_max", quote=LATER):
    return dict(field=field, prior_quote=quote)


def play(monkeypatch, rows, *, worker=False):
    def provider(text, prior, usage, *, semantic=False):
        assert semantic and prior == [t for t, _ in rows[:len(prior)]]
        usage["provider_response"] = True
        return rows[len(prior)][1]

    monkeypatch.setattr(extract, "_live", provider)
    if worker:
        monkeypatch.setenv("HYBRID_POLICY", "semantic")
        monkeypatch.setenv("EXTRACT_MODE", "hybrid")
        result = []
        for i, (text, _) in enumerate(rows):
            accept(Event(event_id=str(i), conversation_id="semantic", text=text))
            result.append(drain(1)["review"])
        return result
    return predict([t for t, _ in rows], "hybrid", semantic=True)["turns"]


def dialogue(links):
    return [(START, proposal(AREA, issues=[pending()])), ("Budget 10m", proposal(PRICE, links=links))]


def test_linked_answer_clears_only_the_held_field(monkeypatch):
    first, final = play(monkeypatch, dialogue([link()]))
    assert first["action"] == "review" and final["action"] == "ask"
    assert final["fields"] == {"district": "fifth_settlement", "price_max": 10000000}


def test_worker_rechecks_the_model_link(db, monkeypatch):
    assert play(monkeypatch, dialogue([link()]), worker=True) == [1, 0]
    assert db.execute("SELECT event_id,evidence FROM facts ORDER BY event_id").fetchall() == [
        ("0", "Fifth Settlement"), ("1", "Budget 10m")]


@pytest.mark.parametrize("links", [
    [], [link("down_max")], [link(quote="my budget")], [link(quote="fake")], [link(), link()],
])
def test_unsubstantiated_link_cannot_release(monkeypatch, links):
    assert play(monkeypatch, dialogue(links))[-1]["action"] == "review"


@pytest.mark.parametrize("text", [
    START + " Only by the Nile.", START + " Must have a pool.", START + " 3 bedrooms.",
    START + " Budget 8m.", "Fifth Settlement if approved. " + LATER,
])
def test_unexplained_prior_terms_stay_held(monkeypatch, text):
    rows = dialogue([link()])
    rows[0] = (text, rows[0][1])
    assert play(monkeypatch, rows)[-1]["action"] == "review"


@pytest.mark.parametrize("kind", ["unsupported", "conditional", "conflict"])
def test_model_veto_cannot_be_released_by_restatement(monkeypatch, kind):
    rows = dialogue([link()])
    rows[0][1]["issues"][0]["kind"] = kind
    assert [r["action"] for r in play(monkeypatch, rows)] == ["review", "review"]


@pytest.mark.parametrize("bad", [
    proposal(AREA) | {"action": "ready"}, {"facts": [AREA], "unresolved": False},
    proposal(AREA, issues=[pending(quote="invented")]), proposal(AREA, AREA),
    proposal(AREA, links=[link()]), proposal(AREA, issues=[pending() | {"kind": "ignore"}]),
    proposal(AREA | {"explicit_correction": "false"}), proposal(AREA | {"quote": "other"}),
])
def test_invalid_model_envelope_fails_closed(monkeypatch, bad):
    result, = play(monkeypatch, [("Fifth Settlement", bad)])
    assert result["action"] == "review" and not result["grounded"]


def test_arabic_deferred_limit_and_new_information(monkeypatch):
    quote = "هأكد المقدم بكرة"
    rows = [(quote, proposal(issues=[pending("down_max", quote)])),
            ("1m upfront. Budget 10m", proposal(PRICE, fact("down_max", 1000000, "1m upfront"),
                                               links=[link("down_max", quote)]))]
    assert play(monkeypatch, rows)[-1]["action"] == "ask"


def test_verified_correction_replaces_prior_limit(monkeypatch):
    rows = [("Budget 10m", proposal(PRICE)), ("Correction, budget 9m",
            proposal(fact("price_max", 9000000, "budget 9m", True)))]
    last = play(monkeypatch, rows)[-1]
    assert last["action"] == "ask" and last["fields"]["price_max"] == 9000000


@pytest.mark.parametrize("extra", [
    " Must be pet friendly.", " Need 2 kitchens.", " Only in a gated community.",
    " لازم يكون فيه مخزن.", " I need a private entrance.", " Something else is essential.",
    " and a private entrance.", " لازم يكون فيه أمن.",
    " Must be pet friendly in Fifth Settlement.", " Need a private entrance in the building.",
])
def test_unmentioned_dealbreaker_prevents_ready(monkeypatch, extra):
    from desk.qualification import covered

    brief = ("Two bedrooms in Fifth Settlement. Price cap 10.5m, 1m upfront. "
             "290k quarterly. Keys by end of 2029. I want to visit.")
    output = proposal(*(f.model_dump() for f in covered(brief)))
    assert play(monkeypatch, [(brief, output)])[0]["action"] == "ready"
    assert play(monkeypatch, [(brief + extra, output)])[0]["action"] == "review"


@pytest.mark.parametrize("condition", ["must be pet friendly", "only in a gated community",
                                       "with a private entrance", "لازم يكون فيه مخزن",
                                       "facing east only", "near a metro station only",
                                       "قريب من المترو فقط", "strictly south facing"])
def test_condition_next_to_a_valid_anchor(monkeypatch, condition):
    row, = play(monkeypatch, [("Fifth Settlement " + condition, proposal(AREA))])
    assert row["action"] == "review"
