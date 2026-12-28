"""Check that the fresh comparison cannot replace a historical benchmark."""

import json

import pytest

from evals import fieldwise_run as runner


@pytest.mark.parametrize("flag,dataset,stem", [
    ("--readiness", "readiness", "readiness_payment_replay"),
    ("--confirmation", "confirmation", "confirmation_payment_replay"),
    ("--transfer-check", "transfer_check", "transfer_check_payment_replay"),
    ("--egyptian", "egyptian", "egyptian_payment_replay"),
    ("--payment", "payment", "payment"),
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
    if dataset in {"egyptian", "payment"}:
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


def test_payment_baseline_rejects_an_unverified_package(monkeypatch, tmp_path):
    import desk
    from scripts.compare_previous import compare

    monkeypatch.setattr(desk, "__file__", str(tmp_path / "__init__.py"))
    with pytest.raises(SystemExit, match="2d797b7"):
        compare(payment=True)


def test_payment_quotas_are_arabic_only(tmp_path):
    from desk.route import FIELDS
    from evals.dataset import load

    root = tmp_path / "payment"
    root.mkdir()
    quotas = {"ready": 20, "review": 14, "no_match": 12, "ask": 6, "nurture": 4, "stopped": 4}
    cases, gold = [], []
    for action, count in quotas.items():
        for index in range(count):
            key = f"{action}-{index}"
            cases.append({"id": key, "language": "ar", "turns": [key]})
            gold.append({"id": key, "action": action,
                         "turns": [{"fields": dict.fromkeys(FIELDS), "evidence": {}}]})
    (root / "gold.jsonl").write_text("\n".join(map(json.dumps, gold)), "utf8")
    (root / "cases.jsonl").write_text("\n".join(map(json.dumps, cases)), "utf8")
    assert len(load(root, verify=False)[0]) == 60
    cases[0]["language"] = "mixed"
    (root / "cases.jsonl").write_text("\n".join(map(json.dumps, cases)), "utf8")
    with pytest.raises(ValueError, match="Wrong action counts"):
        load(root, verify=False)
