"""Check that the fresh comparison cannot replace a historical benchmark."""

import json

import pytest

from evals import fieldwise_run as runner


@pytest.mark.parametrize("flag,dataset,stem", [
    ("--readiness", "readiness", "readiness_arabic_replay"),
    ("--confirmation", "confirmation", "confirmation_arabic_replay"),
    ("--transfer-check", "transfer_check", "transfer_check_arabic_replay"),
    ("--egyptian", "egyptian", "egyptian"),
])
def test_readiness_keeps_capture_and_report_separate(tmp_path, monkeypatch, flag, dataset, stem):
    cases = [{"id": "example", "language": "ar", "turns": ["أهلا"]}]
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
    runner.main(["capture", flag])
    runner.main(["report", flag])
    assert datasets == [dataset, dataset]
    assert (tmp_path / ".captures" / dataset).is_dir()
    assert {p.name for p in tmp_path.glob("*.*") if p.is_file()} == {stem + ".json", stem + ".md"}
    report = (tmp_path / (stem + ".md")).read_text("utf8")
    assert "Revised fieldwise hybrid" in report and "Phase 22 hybrid" not in report
    assert stem + ".json" in report
    assert ("development replay" in report) == (stem != dataset)
    if dataset == "egyptian":
        assert "Egyptian Arabic" in report.splitlines()[0]
        assert "Correct action in Egyptian Arabic" in report
        assert "Correct action in English" not in report
        assert "Correct action in Mixed" not in report
    assert json.loads((tmp_path / (stem + ".json")).read_text("utf8"))["dataset"] == dataset
    with pytest.raises(SystemExit, match="Incomplete capture"):
        runner.main(["report", "--holdout"])
    with pytest.raises(SystemExit) as error:
        runner.main(["report", "--holdout", flag])
    assert error.value.code == 2
