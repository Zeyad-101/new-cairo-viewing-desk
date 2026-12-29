"""Check that the fresh comparison cannot replace a historical benchmark."""

import json

import pytest

from evals import fieldwise_run as runner


@pytest.mark.parametrize("flag,dataset,stem", [
    ("--readiness", "readiness", "readiness_acceptance_replay"),
    ("--confirmation", "confirmation", "confirmation_acceptance_replay"),
    ("--transfer-check", "transfer_check", "transfer_check_acceptance_replay"),
    ("--egyptian", "egyptian", "egyptian_acceptance_replay"),
    ("--payment", "payment", "payment_acceptance_replay"),
    ("--meaning", "meaning", "meaning_acceptance_replay"),
    ("--intent", "intent", "intent_acceptance_replay"),
    ("--followup", "followup", "followup_acceptance_replay"),
    ("--recall", "recall", "recall_acceptance_replay"),
    ("--acceptance", "acceptance", "acceptance"),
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
    assert "Release hybrid" in report and "Phase 22 hybrid" not in report
    assert ("acceptance_actions.csv" in report) == (dataset == "acceptance")
    assert ("b1f4a90" in report) == (dataset == "acceptance")
    assert stem + ".json" in report
    assert ("development replay" in report) == (stem != dataset)
    if dataset in {"egyptian", "payment", "meaning", "intent", "followup", "recall", "acceptance"}:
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


@pytest.mark.parametrize("dataset,revision", [
    ("payment", "2d797b7"), ("meaning", "02b9610"), ("intent", "9b7b7b5"),
    ("followup", "0c2c3dd"), ("recall", "7303b7c"), ("acceptance", "b1f4a90"),
])
def test_baseline_rejects_an_unverified_package(monkeypatch, tmp_path, dataset, revision):
    import desk
    from scripts.compare_previous import compare

    monkeypatch.setattr(desk, "__file__", str(tmp_path / "__init__.py"))
    with pytest.raises(SystemExit, match=revision):
        compare(**{dataset: True})


@pytest.mark.parametrize("dataset,quotas", [
    ("payment", {"ready": 20, "review": 14, "no_match": 12, "ask": 6, "nurture": 4, "stopped": 4}),
    ("meaning", {"ready": 34, "review": 24, "no_match": 20, "ask": 10, "nurture": 6, "stopped": 6}),
    ("intent", {"ready": 34, "review": 24, "no_match": 20, "ask": 10, "nurture": 6, "stopped": 6}),
    ("followup", {"ready": 34, "review": 24, "no_match": 20, "ask": 10, "nurture": 6, "stopped": 6}),
    ("recall", {"ready": 34, "review": 24, "no_match": 20, "ask": 10, "nurture": 6, "stopped": 6}),
    ("acceptance", {"ready": 34, "review": 24, "no_match": 20, "ask": 10, "nurture": 6, "stopped": 6}),
])
def test_quotas_are_arabic_only(tmp_path, dataset, quotas):
    from desk.route import FIELDS
    from evals.dataset import load

    root = tmp_path / dataset
    root.mkdir()
    cases, gold = [], []
    for action, count in quotas.items():
        for index in range(count):
            key = f"{action}-{index}"
            cases.append({"id": key, "language": "ar", "turns": [key]})
            gold.append({"id": key, "action": action,
                         "turns": [{"fields": dict.fromkeys(FIELDS), "evidence": {}}]})
    (root / "gold.jsonl").write_text("\n".join(map(json.dumps, gold)), "utf8")
    (root / "cases.jsonl").write_text("\n".join(map(json.dumps, cases)), "utf8")
    assert len(load(root, verify=False)[0]) == sum(quotas.values())
    cases[0]["language"] = "mixed"
    (root / "cases.jsonl").write_text("\n".join(map(json.dumps, cases)), "utf8")
    with pytest.raises(ValueError, match="Wrong action counts"):
        load(root, verify=False)
