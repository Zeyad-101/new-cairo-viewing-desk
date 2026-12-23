import json

import pytest

from evals import run


def test_no_live_fallback(monkeypatch, tmp_path):
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    assert run.evaluate("live", tmp_path) == 2
    assert not list(tmp_path.iterdir())
    with pytest.raises(ValueError):
        run.evaluate("replay", tmp_path)


def test_report_reproduces_and_isolates_gold(monkeypatch, tmp_path):
    cases = [{"id": "en-01", "language": "en", "turns": ["hello"]}]
    gold = {"en-01": {"turns": [{"fields": {}}], "action": "ask"}}
    monkeypatch.setattr(run, "load", lambda: (cases, gold))
    monkeypatch.setattr(run, "versions", lambda: {"code": "v1"})
    calls = []

    def predict(turns, mode):
        calls.append((turns, mode))
        return {"action": "review", "turns": [
            {"fields": {}, "elapsed_ms": 10, "tokens": None, "error": "timeout" if mode == "baseline" else None,
             "provider_response": mode == "live", "provider_requested": mode == "live"}]}

    monkeypatch.setattr(run, "predict", predict)
    assert run.evaluate("baseline", tmp_path) == 0
    assert calls == [(["hello"], "baseline")]
    report = tmp_path / "evaluation.md"
    assert "en-01" in report.read_text("utf8")
    assert "unverified" in report.read_text("utf8")
    for name in ["MODEL_ID", "MODEL_URL", "MODEL_API_KEY"]:
        monkeypatch.setenv(name, "fake-credential" if name != "MODEL_ID" else "model")
    assert run.evaluate("live", tmp_path) == 0
    assert calls[-1] == (["hello"], "live")
    assert "fake-credential" not in "".join(p.read_text("utf8") for p in tmp_path.iterdir())
    saved = json.loads((tmp_path / "live.json").read_text("utf8"))
    assert saved["versions"]["code"] == "v1"
    assert saved["predictions"][0]["id"] == "en-01"
    assert "timeout" in report.read_text("utf8")
    monkeypatch.setattr(run, "versions", lambda: {"code": "v2"})
    run.evaluate("baseline", tmp_path)
    assert "unverified" in report.read_text("utf8")
    monkeypatch.setattr(run, "predict", lambda turns, mode: predict(turns, "baseline"))
    assert run.evaluate("live", tmp_path) == 2
    assert "unverified" in report.read_text("utf8")
    assert "## Live model" not in report.read_text("utf8")
    assert "timeout" in (tmp_path / "live.json").read_text("utf8")


def test_thresholds_use_counts():
    assert run.gate([19, 20], 95) == "Pass"
    assert run.gate([107, 120], 90) == "Fail"
    assert run.gate([108, 120], 90) == "Pass"
    assert run.gate([0, 0], 95) == "Unverified"


def test_partial_live_coverage_excludes_stops_but_scores_timeouts():
    from evals.metrics import score

    cases = [{"id": "en-01", "language": "en", "turns": ["budget 8m", "timeout", "stop"]}]
    gold = {"en-01": {"turns": [{"fields": {}}] * 3, "action": "stopped"}}
    turns = [{"fields": {}, "elapsed_ms": 10, "tokens": tokens, "error": error,
              "provider_response": replied, "provider_requested": requested}
             for tokens, error, replied, requested in [
                 (5, None, True, True), (None, "timeout", False, True), (0, None, False, False)]]
    result = score(cases, gold, [{"id": "en-01", "turns": turns, "action": "stopped"}])
    output = "\n".join(run.section("live", result))
    assert "1 of 2" in output and "Partial" in output
    assert "Timeouts occurred on 1" in output
