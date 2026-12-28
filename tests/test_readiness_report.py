"""Check that the fresh comparison cannot replace a historical benchmark."""

import json

import pytest

from evals import fieldwise_run as runner


def test_readiness_keeps_capture_and_report_separate(tmp_path, monkeypatch):
    cases = [{"id": "example", "language": "en", "turns": ["hello"]}]
    gold = {"example": {"action": "ask", "turns": [{"fields": {}}]}}
    datasets = []

    def load(data):
        datasets.append(data.name)
        return cases, gold

    monkeypatch.setattr(runner, "REPORTS", tmp_path)
    monkeypatch.setattr(runner, "load", load)
    monkeypatch.setattr(runner, "digest", lambda path: path.name)
    monkeypatch.setenv("MODEL_URL", runner.capture.ENDPOINT)
    monkeypatch.setenv("MODEL_ID", runner.MODEL)
    monkeypatch.setenv("MODEL_API_KEY", "dummy")
    monkeypatch.setattr(runner.extract, "_live", lambda *a: {"facts": [], "unresolved": True})
    runner.main(["capture", "--readiness"])
    runner.main(["report", "--readiness"])
    assert datasets == ["readiness", "readiness"]
    assert (tmp_path / ".captures/readiness").is_dir()
    report = (tmp_path / "readiness_replay.md").read_text("utf8")
    assert "Revised fieldwise hybrid" in report and "Phase 22 hybrid" not in report
    assert "readiness_replay.json" in report
    assert json.loads((tmp_path / "readiness_replay.json").read_text("utf8"))["dataset"] == "readiness"
    with pytest.raises(SystemExit, match="Incomplete capture"):
        runner.main(["report", "--holdout"])
    with pytest.raises(SystemExit) as error:
        runner.main(["report", "--holdout", "--readiness"])
    assert error.value.code == 2
