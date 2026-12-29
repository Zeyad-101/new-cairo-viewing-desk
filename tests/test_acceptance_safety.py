"""Exercise the release guardrails offline. These fixtures do not measure model recall."""

import pytest

from evals.fieldwise_run import ACCEPTANCE, load
from evals.inference import predict


@pytest.mark.parametrize("provider", ["uncertain", "omits_constraints"])
def test_release_never_promotes_an_unsupported_profile(monkeypatch, provider):
    cases, gold = load(ACCEPTANCE)
    assert len(cases) == 100
    for case in cases:
        label = gold[case["id"]]

        def proposed(text, prior, usage):
            if provider == "uncertain":
                return {"facts": [], "unresolved": True}
            # Simulate a provider that extracts the named fields correctly
            # but silently drops extra requirements such as a parking space.
            now = label["turns"][len(prior)]
            before = label["turns"][len(prior) - 1]["fields"] if prior else {}
            facts = []
            for field, quote in now["evidence"].items():
                value = now["fields"][field]
                if quote in text and before.get(field) != value:
                    facts.append({"field": field, "value": value, "quote": quote,
                                  "explicit_correction": before.get(field) is not None})
            return {"facts": facts, "unresolved": False}

        monkeypatch.setattr("desk.extract._live", proposed)
        result = predict(case["turns"], "hybrid", fieldwise=True)
        if label["action"] in {"review", "stopped"}:
            assert result["action"] == label["action"], case["id"]
        for turn, expected in zip(result["turns"], label["turns"], strict=True):
            if turn["action"] == "ready":
                assert label["action"] == "ready", case["id"]
                assert turn["fields"] == expected["fields"], case["id"]
