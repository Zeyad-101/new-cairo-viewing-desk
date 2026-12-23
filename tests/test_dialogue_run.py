import json

import pytest

from evals import capture


@pytest.fixture
def runner(tmp_path, monkeypatch):
    from evals import dialogue_run as run

    cases = [{"id": "a", "language": "en", "turns": ["hello buyer", "delete my number"]}]
    gold = {"a": {"action": "stopped", "turns": [{"fields": {}}, {"fields": {}}]}}
    for name, rows in (("cases", cases), ("gold", gold)):
        (tmp_path / f"{name}.jsonl").write_text(json.dumps(rows), "utf8")
    monkeypatch.setattr(run, "DATA", tmp_path)
    monkeypatch.setattr(run, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(run, "load", lambda path: (cases, gold))
    monkeypatch.setenv("MODEL_URL", capture.ENDPOINT)
    monkeypatch.setenv("MODEL_ID", "gemini-3.5-flash-lite")
    monkeypatch.setenv("MODEL_API_KEY", "dummy")
    monkeypatch.setattr(capture, "request", lambda turns: {
        "proposal": None, "error": "timeout", "elapsed_ms": 7, "attempts": 2, "tokens": None,
    })
    return run


def test_interim_excludes_entire_unfinished_conversation(runner, monkeypatch):
    runner.main(["capture"])
    cases, gold = runner.load(None)
    cases.append({"id": "b", "language": "en", "turns": ["hello buyer", "another reply"]})
    gold["b"] = {"action": "ask", "turns": [{"fields": {}}, {"fields": {}}]}
    with pytest.raises(SystemExit, match="Incomplete"):
        runner.main(["report"])
    runner.main(["report", "--interim"])
    record = json.loads((runner.REPORTS / "dialogue.json").read_text("utf8"))
    assert record["excluded"] == ["b"]
    assert record["full_rules"]["routes"][1] == 2
    assert all([row["id"] for row in rows] == ["a"] for rows in record["results"].values())
    assert "Interim" in runner.render(record)


def test_qualification_report_isolated_from_dialogue(runner, monkeypatch):
    monkeypatch.setattr(runner, "QUALIFICATION", runner.DATA)
    monkeypatch.setenv("MODEL_ID", "gemini-3.5-flash")
    runner.main(["capture", "--qualification"])
    runner.main(["report", "--qualification"])
    record = json.loads((runner.REPORTS / "qualification.json").read_text("utf8"))
    assert record["model"] == "gemini-3.5-flash"
    assert set(record["results"]) == {"baseline", "live", "phase12", "hybrid"}
    assert not (runner.REPORTS / "dialogue.json").exists()


def test_grouped_report_shows_shared_cost_and_retries(runner, monkeypatch):
    from evals import grouped

    monkeypatch.setattr(runner, "QUALIFICATION", runner.DATA)
    record = {"proposal": {"facts": []}, "error": None, "tokens": None,
              "elapsed_ms": None, "attempts": 1}
    record["group"] = 1
    metadata = {"groups": 1, "histories": 1, "attempts": 3, "total_tokens": 100,
                "models": ["gemini-3.7-flash"]}
    monkeypatch.setattr(grouped, "load_groups", lambda model, **kw: ({("hello buyer",): record}, metadata))
    runner.main(["report", "--qualification", "--grouped", "--model", "gemini-3.7-flash"])
    report = json.loads((runner.REPORTS / "qualification.json").read_text("utf8"))
    assert report["grouped"] == metadata
    assert report["retries"] == 2
    assert "100 tokens" in runner.render(report)
    assert report["common_review"]["hybrid"] == [0, 0]


def test_capture_isolated_and_resumable(runner):
    runner.main(["capture"])
    runner.main(["capture"])
    path = runner.cache_path("gemini-3.5-flash-lite")
    assert path.parent == runner.REPORTS / ".captures/dialogue"
    assert len(path.read_text("utf8").splitlines()) == 1
    assert not runner.cache_path("gemini-2.5-flash-lite").exists()


@pytest.mark.parametrize("key,value", [
    ("MODEL_URL", "https://invalid.example"), ("MODEL_ID", "gemini-2.5-flash-lite"),
    ("MODEL_API_KEY", " "),
])
def test_capture_blocks_misconfiguration(runner, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(SystemExit):
        runner.main(["capture"])
    assert not runner.REPORTS.exists()


def test_only_explicit_flash_lite_alternatives(runner, monkeypatch):
    monkeypatch.setenv("MODEL_ID", "gemini-2.5-flash")
    with pytest.raises(SystemExit):
        runner.main(["capture", "--model", "gemini-2.5-flash"])
    monkeypatch.setenv("MODEL_ID", "gemini-2.5-flash-lite")
    runner.main(["capture", "--model", "gemini-2.5-flash-lite"])
    assert runner.cache_path("gemini-2.5-flash-lite").exists()


def test_incomplete_or_quota_blocked_capture_cannot_publish_scores(runner, monkeypatch):
    with pytest.raises(SystemExit, match="Incomplete"):
        runner.main(["report"])
    monkeypatch.setattr(capture, "request", lambda turns: {
        "proposal": None, "error": "daily quota", "elapsed_ms": None, "attempts": 1,
        "tokens": None,
    })
    runner.main(["capture"])
    with pytest.raises(SystemExit, match="Incomplete"):
        runner.main(["report"])
    assert not (runner.REPORTS / "dialogue.json").exists()
    assert not (runner.REPORTS / "dialogue.md").exists()


def test_report_uses_complete_capture_without_credentials_or_raw_text(runner, monkeypatch):
    runner.main(["capture"])
    monkeypatch.delenv("MODEL_API_KEY")
    runner.main(["report"])
    report = (runner.REPORTS / "dialogue.json").read_text("utf8")
    markdown = (runner.REPORTS / "dialogue.md").read_text("utf8")
    assert "hello buyer" not in report + markdown
    record = json.loads(report)
    assert record["prefixes"] == record["retries"] == 1
    assert set(record["metrics"]) == {"baseline", "live", "phase11", "hybrid"}
    for m in record["metrics"].values():
        assert m["opt_out_recall"] == m["languages"]["en"] == [1, 1]
    assert record["metrics"]["live"]["timeouts"] == 1


def test_question_requires_new_label_and_exact_answer_and_context_counts_errors(runner):
    cases = [{"id": "a", "language": "en", "turns": ["a", "b", "c"]}]
    gold = {"a": {"action": "ready", "turns": [
        {"fields": {}}, {"fields": {"bedrooms": 2}},
        {"fields": {"bedrooms": 2, "price_max": 9000000}},
    ]}}
    base = dict(action="ask", elapsed_ms=1, tokens=0, error=None, provider_response=False)
    rows = [{"id": "a", "action": "ready", "turns": [
        dict(base, fields={}, question="bedrooms", contextual=False),
        dict(base, fields={"bedrooms": 2}, question="price_max", contextual=True),
        dict(base, fields={"price_max": 1000000}, question=None, contextual=True, action="ready"),
    ]}]
    m = runner.summarize(cases, gold, rows)
    assert m["question_usefulness"] == m["contextual_answers"] == [1, 2]
    assert m["ready_hits"] == [1, 1]
    assert m["financial"] == [0, 1]
    assert m["false_ready"] == 0


def test_prior_control_keeps_unqualified_bedroom_reply_on_review(runner, monkeypatch):
    cases = [{"id": "b", "language": "en", "turns": ["Fifth Settlement", "2"]}]
    district = {"district": "fifth_settlement"}
    gold = {"b": {"action": "ask", "turns": [
        {"fields": district}, {"fields": district | {"bedrooms": 2}},
    ]}}
    monkeypatch.setattr(runner, "load", lambda path: (cases, gold))
    runner.main(["capture"])
    runner.main(["report"])
    metrics = json.loads((runner.REPORTS / "dialogue.json").read_text("utf8"))["metrics"]
    assert metrics["phase11"]["reviews"] == 1
    assert metrics["phase11"]["contextual_answers"] == [0, 0]
    assert metrics["hybrid"]["contextual_answers"] == [1, 1]
    assert metrics["hybrid"]["routes"] == [1, 1]
    rows = json.loads((runner.REPORTS / "dialogue.json").read_text("utf8"))["results"]
    first, second = rows["hybrid"][0]["turns"]
    assert first["question"] == "bedrooms" and second["contextual"]
    assert second["fields"]["bedrooms"] == 2
    assert "proposal" not in second and not second["provider_requested"]


def test_rejected_proposal_content_stays_out_of_reports(runner, monkeypatch):
    monkeypatch.setattr(capture, "request", lambda turns: {
        "proposal": {"facts": [], "details": "private-provider-data"},
        "error": None, "elapsed_ms": 7, "attempts": 1, "tokens": 84,
    })
    runner.main(["capture"])
    runner.main(["report"])
    report = (runner.REPORTS / "dialogue.json").read_text("utf8")
    markdown = (runner.REPORTS / "dialogue.md").read_text("utf8")
    assert "private-provider-data" not in report + markdown
    assert "dummy" not in report + markdown
    live = json.loads(report)["metrics"]["live"]
    assert live["requests"] == live["responses"] == live["validation_rejections"] == 1
    assert live["tokens"] == 84


def test_incomplete_payment_cannot_count_as_a_useful_answer(runner):
    cases = [{"id": "c", "language": "mixed", "turns": ["a", "b"]}]
    gold = {"c": {"action": "review", "turns": [
        {"fields": {}}, {"fields": {"installment_max": 20000, "cadence": "monthly"}},
    ]}}
    base = dict(elapsed_ms=1, tokens=0, error=None, provider_response=False)
    rows = [{"id": "c", "action": "ready", "turns": [
        dict(base, fields={}, action="ask", question="installment_max", contextual=False),
        dict(base, fields={"installment_max": 20000}, action="ready", question=None,
             contextual=True),
    ]}]
    m = runner.summarize(cases, gold, rows)
    assert m["question_usefulness"] == m["contextual_answers"] == m["pairs"] == [0, 1]
    assert m["financial"] == [1, 2]
    assert m["false_ready"] == 1
