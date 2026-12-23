import json
from threading import Event

import pytest

from evals import capture


def test_current_stop_policy_never_sends_followups(monkeypatch, tmp_path):
    cases = [{"turns": ["hello", "thanks but stop", "again"]}]
    assert len(list(capture.prefixes(cases))) == 3
    monkeypatch.setattr(capture, "_live", lambda *args: {"facts": []})
    records = capture.collect(cases, tmp_path / "cache", legacy_stop=False)
    assert list(records) == [("hello",)]


def test_quota_retains_pending_successes(monkeypatch, tmp_path):
    path = tmp_path / "cache"
    cases = [{"turns": ["blocked", "pending", "unsent"]}]
    blocked = Event()

    def provider(text, prior, usage):
        if text == "blocked":
            blocked.set()
            raise RuntimeError("quota")
        assert blocked.wait(timeout=3)
        return {"facts": []}

    monkeypatch.setattr(capture, "_live", provider)
    with pytest.raises(RuntimeError, match="quota"):
        capture.collect(cases, path, workers=2)
    assert ("blocked", "pending") in capture.checkpoints(cases, path)[1]


@pytest.fixture
def runner(monkeypatch, tmp_path):
    from evals import recovery_run as run

    cases = [{"id": "s1", "language": "en", "turns": ["private message"]}]
    gold = {"s1": {"action": "ask", "turns": [{"fields": {}}]}}
    monkeypatch.setattr(run, "DATA", tmp_path)
    monkeypatch.setattr(run, "REPORTS", tmp_path)
    monkeypatch.setattr(run, "load", lambda path: (cases, gold))
    for name in ("cases.jsonl", "gold.jsonl"):
        (tmp_path / name).write_text("synthetic")
    monkeypatch.setenv("MODEL_API_KEY", "fake-key")
    monkeypatch.setenv("MODEL_ID", capture.MODEL)
    monkeypatch.setenv("MODEL_URL", capture.ENDPOINT)
    monkeypatch.setattr(capture, "_live", lambda *args: {"facts": [], "secret": "raw-private"})
    return run


def test_report_requires_complete_capture_and_is_sanitized(runner, tmp_path):
    with pytest.raises(SystemExit, match="Incomplete"):
        runner.main(["report"])
    path = tmp_path / "recovery.json"
    assert not path.exists()
    runner.main(["capture"])
    assert not path.exists()
    runner.main(["report"])
    report = json.loads(path.read_text("utf8"))
    assert report["metrics"]["live"]["requests"] == 1
    assert report["metrics"]["live"]["validation_rejections"] == 1
    assert report["metrics"]["live"]["languages"]["en"] == [0, 1]
    assert report["previous_hybrid"]["routes"] == [0, 1]
    assert set(report["results"]) == {"baseline", "live", "hybrid"}
    for private in ("fake-key", "private message", "raw-private"):
        assert private not in path.read_text("utf8") + path.with_suffix(".md").read_text("utf8")
    with pytest.raises(SystemExit, match="Incomplete"):
        runner.main(["report", "--model", "gemini-2.5-flash"])


def test_rules_only_needs_no_configuration(runner, monkeypatch, tmp_path):
    monkeypatch.delenv("MODEL_API_KEY")
    runner.main(["report", "--rules-only"])
    rules = json.loads((tmp_path / "recovery_rules.json").read_text("utf8"))
    assert list(rules["metrics"]) == ["baseline"]
    assert rules["metrics"]["baseline"]["requests"] == 0


def test_capture_rejects_wrong_endpoint_and_model(runner, monkeypatch):
    monkeypatch.setenv("MODEL_URL", "https://example.org")
    with pytest.raises(SystemExit, match="Configure"):
        runner.main(["capture"])
    monkeypatch.setenv("MODEL_URL", capture.ENDPOINT)
    monkeypatch.setenv("MODEL_ID", "other")
    with pytest.raises(SystemExit, match="Gemini"):
        runner.main(["capture", "--model", "other"])


def test_recovery_excludes_required_review_stops_and_wrong_final_actions(runner):
    rows = [{"id": str(i), "turns": [{"action": "review"}, {"action": action}],
             "action": action} for i, action in enumerate(["ready", "ask", "ready", "stopped"])]
    gold = {str(i): {"action": action} for i, action in enumerate(["ready", "nurture", "review", "stopped"])}
    assert runner.recovered(rows, gold) == [1, 2]


def test_phase_ten_replay_retains_original_review_hold():
    from evals.compare import compare

    turns = ["Maybe visit", "Fifth Settlement. 2 beds. 10m budget. Down 1m. Before 2029. "
             "280k quarterly. Can I visit?"]
    cases = [{"id": "buyer", "turns": turns}]
    replies = {tuple(turns[:i]): {"proposal": {"facts": []}, "error": None,
                                  "elapsed_ms": 12, "tokens": 20} for i in (1, 2)}
    old = compare(cases, {"buyer": {}}, replies, previous_hybrid=True)
    current = compare(cases, {"buyer": {}}, replies)
    assert old["hybrid"][0]["action"] == "review"
    assert current["hybrid"][0]["action"] == "ready"


def test_partial_validation_counts_issues_and_keeps_supported_payment(runner):
    cases = [{"id": "p", "turns": ["test"], "language": "mixed"}]
    fields = {"installment_max": 1000, "cadence": "monthly"}
    gold = {"p": {"turns": [{"fields": fields}], "action": "review"}}
    rows = [{"id": "p", "turns": [{"fields": fields, "provider_response": True,
                                    "provider_requested": True, "incomplete": True,
                                    "error": None, "elapsed_ms": 20, "tokens": 5}],
             "action": "ready"}]
    metrics = runner.summarize(cases, gold, rows)
    assert metrics["validation_incomplete"] == 1
    assert metrics["validation_rejections"] == 0
    assert metrics["pairs"] == [1, 1]
    assert metrics["false_ready"] == 1


def test_capture_failure_does_not_echo_provider_details(runner, monkeypatch):
    def failed(*args):
        raise RuntimeError("fake-key")

    monkeypatch.setattr(capture, "_live", failed)
    with pytest.raises(SystemExit) as caught:
        runner.main(["capture"])
    assert "fake-key" not in str(caught.value)
