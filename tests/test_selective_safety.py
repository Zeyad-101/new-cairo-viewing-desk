"""An exact quote can still describe a rejected or hypothetical requirement."""

import pytest

from desk.qualification import covered
from desk.selective_safety import unsafe
from evals.inference import predict


BRIEF = ("Two bedrooms in Fifth Settlement. Price cap 10.5m, 1m upfront. "
         "290k quarterly. Keys by end of 2029. I want to visit.")


@pytest.fixture
def overconfident(monkeypatch):
    # These quotes still occur verbatim in each altered message.
    proposal = [f.model_dump() for f in covered(BRIEF)]
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": proposal, "unresolved": False})


@pytest.mark.parametrize("original,changed", [
    ("290k quarterly.", "I refuse to pay 290k quarterly."),
    ("290k quarterly.", "I doubt I can pay 290k quarterly."),
    ("290k quarterly.", "Suppose I can pay 290k quarterly."),
    ("290k quarterly.", "Imagine I can pay 290k quarterly."),
    ("I want to visit.", "I doubt I want to visit."),
    ("I want to visit.", "Who said I want to visit?"),
    ("I want to visit.", "Do you think I want to visit?"),
    ("I want to visit.", "I want to visit somewhere soundproof."),
    ("I want to visit.", "I want to visit?"),
])
def test_ambiguous_quote_cannot_qualify_buyer(overconfident, original, changed):
    text = BRIEF.replace(original, changed)
    assert predict([text], "hybrid", selective=True)["action"] == "review"


@pytest.mark.parametrize("opening,reply", [
    ("I want to visit?", "10.5m"),
    ("", "10.5m. I want to visit?"),
])
def test_clarifying_price_cannot_confirm_questionable_visit(monkeypatch, opening, reply):
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})
    text = BRIEF.replace("Price cap 10.5m", "Not sure about my budget").replace("I want to visit.", opening)
    result = predict([text.strip(), reply], "hybrid", selective=True)
    assert result["action"] == "review"
    assert result["turns"][0]["clarification"] == (not opening)


@pytest.mark.parametrize("text", [
    "Can I visit?", "Could we book a viewing?", "I want to visit. Can I pay in installments?",
    "I'm not sure if I can visit", "I will confirm my budget tomorrow.",
    "Either two or three bedrooms", "ممكن أعاين؟", "لسه مش متأكد من المقدم", "غرفتين أو تلاتة",
])
def test_real_requests_and_open_choices_remain_eligible(text):
    assert not unsafe(text)


@pytest.mark.parametrize("text", [
    "افترض إني أقدر أدفع ٣٠٠ ألف", "أنا رافض أدفع المقدم", "مين قال إني عايز أعاين؟",
    "عايز شقة عازلة للصوت", "I DOUBT   I can afford it.", "Do I want to visit?",
])
def test_unsupported_or_disputed_requirements_need_review(text):
    assert unsafe(text)
