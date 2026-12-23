import pytest

from desk.extract import ReviewRequired, extract
from desk.fields import Fact, validate_facts
from desk.store import is_stop_request


def test_live_cannot_ignore_changed_installment(monkeypatch):
    proposal = {"facts": [{"field": "wants_visit", "value": True, "quote": "visit"}]}
    monkeypatch.setattr("desk.extract._live", lambda *_: proposal)
    with pytest.raises(ReviewRequired):
        extract("Actually 250k quarterly. Can I visit?", [{"text": "280k quarterly"}], "live")


@pytest.mark.parametrize("text", ["Never want to visit", "How long is a visit?"])
def test_mention_is_not_visit_consent(text):
    with pytest.raises(ValueError):
        validate_facts(text, [Fact(field="wants_visit", value=True, quote="visit")])


def test_cannot_omit_viewing_refusal():
    with pytest.raises(ValueError):
        validate_facts("Budget 11m. I do not want to view", [
            Fact(field="price_max", value=11_000_000, quote="11m")
        ], require_coverage=True)


def test_broad_quote_cannot_hide_conflicting_bedrooms():
    text = "2 bedrooms actually 3 bedrooms"
    with pytest.raises(ValueError):
        validate_facts(text, [Fact(field="bedrooms", value=2, quote=text)], require_coverage=True)


@pytest.mark.parametrize("text", [
    "I want you to stop contacting me", "Please stop sending me texts",
    "No more texts", "No thanks and stop messaging me",
])
def test_additional_opt_out_commands(text):
    assert is_stop_request(text)
