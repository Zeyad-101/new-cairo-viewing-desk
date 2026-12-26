import json

import httpx
import pytest

from evals import capture
from evals.capture import request


def test_reasoning_capture_uses_qualification(runner, monkeypatch):
    monkeypatch.setattr(runner, "REASONING", runner.DATA)

    def collect(cases, path, workers, *, legacy_stop, provider):
        assert workers == 3 and not legacy_stop and provider is runner.extract._live
        assert path.parent.name == "reasoning"

    monkeypatch.setattr(capture, "collect", collect)
    runner.main(["capture", "--reasoning", "--workers", "3"])


def test_reasoning_uses_previous_clarification_control(runner, monkeypatch):
    from evals import compare

    monkeypatch.setattr(runner, "REASONING", runner.DATA)
    observed = []
    predict = compare.predict

    def trace(turns, mode, **options):
        if mode == "hybrid" and options["ai_first"]:
            observed.append((options["clarify"], options["reasoning"]))
        return predict(turns, mode, **options)

    monkeypatch.setattr(compare, "predict", trace)
    cases, gold = runner.load(None)
    replies = {("private buyer",): {"proposal": {"facts": [], "unresolved": True},
                                    "tokens": 51, "attempts": 1, "error": None, "elapsed_ms": 1}}
    runner.write_report(cases, gold, replies, runner.MODEL, reasoning=True)
    assert observed == [(True, False), (True, True)]
    record = json.loads((runner.REPORTS / "reasoning.json").read_text())
    assert set(record["results"]) == {"phase16", "live", "baseline", "hybrid"}
    assert record["metrics"]["phase16"]["requests"] == 1
    assert record["metrics"]["hybrid"]["opt_out_recall"] == [1, 1]
    assert "private buyer" not in json.dumps(record)
    assert "Phase 16 hybrid | Phase 17 hybrid" in (runner.REPORTS / "reasoning.md").read_text()


def test_clarification_compares_immediate_predecessor(runner, monkeypatch):
    cases, gold = runner.load(runner.DATA)
    monkeypatch.setattr(runner, "CLARIFICATION", runner.DATA)
    path = runner.cache_path(runner.MODEL, clarification=True)
    assert path.parent.name == "clarification"
    replies = {("private buyer",): {"proposal": {"facts": [], "unresolved": True},
                                    "tokens": 51, "attempts": 1, "error": None, "elapsed_ms": 1}}
    runner.write_report(cases, gold, replies, runner.MODEL, clarification=True)
    record = json.loads((runner.REPORTS / "clarification.json").read_text())
    assert set(record["results"]) == {"phase15", "live", "baseline", "hybrid"}
    assert record["metrics"]["phase15"]["requests"] == 1
    assert record["metrics"]["hybrid"]["opt_out_recall"] == [1, 1]
    assert "private buyer" not in json.dumps(record)


def test_risk_comparison_has_independent_capture_and_previous_control(runner, monkeypatch):
    cases, gold = runner.load(runner.DATA)
    monkeypatch.setattr(runner, "RISK", runner.DATA)
    path = runner.cache_path(runner.MODEL, risk=True)
    assert path.parent.name == "risk"
    replies = {("private buyer",): {"proposal": {"facts": [], "unresolved": True},
                                    "tokens": 51, "attempts": 1, "error": None, "elapsed_ms": 1}}
    runner.write_report(cases, gold, replies, runner.MODEL, risk=True)
    record = json.loads((runner.REPORTS / "risk.json").read_text())
    assert set(record["results"]) == {"phase14", "live", "baseline", "hybrid"}
    assert record["metrics"]["hybrid"]["requests"] == 1
    assert record["metrics"]["hybrid"]["opt_out_recall"] == [1, 1]
    assert "private buyer" not in json.dumps(record)


@pytest.fixture
def runner(tmp_path, monkeypatch):
    from evals import generalization_run as run

    cases = [{"id": "a", "language": "en", "turns": ["private buyer", "delete my number"]}]
    gold = {"a": {"action": "stopped", "turns": [{"fields": {}}, {"fields": {}}]}}
    for name, rows in (("cases", cases), ("gold", gold)):
        (tmp_path / f"{name}.jsonl").write_text(json.dumps(rows), "utf8")
    monkeypatch.setattr(run, "DATA", tmp_path)
    monkeypatch.setattr(run, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(run, "load", lambda path: (cases, gold))
    monkeypatch.setenv("MODEL_URL", capture.ENDPOINT)
    monkeypatch.setenv("MODEL_ID", "gemini-3.5-flash-lite")
    monkeypatch.setenv("MODEL_API_KEY", "private-key")
    monkeypatch.setattr(capture, "request", lambda turns: {
        "proposal": {"facts": [], "invalid": "private proposal"},
        "error": None, "elapsed_ms": 7, "attempts": 2, "tokens": 84,
    })
    return run


def test_capture_resumes_individual_histories_and_isolates_models_and_inputs(runner, monkeypatch):
    runner.main(["capture", "--workers", "1"])
    runner.main(["capture"])
    path = runner.cache_path(runner.MODEL)
    assert path.parent == runner.REPORTS / ".captures/generalization"
    assert len(path.read_text("utf8").splitlines()) == 1
    assert not runner.cache_path("gemini-2.5-flash-lite").exists()
    prompt = runner.DATA / "extract.txt"
    prompt.write_text("new prompt", "utf8")
    monkeypatch.setattr(runner, "PROMPT", prompt)
    with pytest.raises(SystemExit, match="Incomplete"):
        runner.main(["report"])


def test_wrong_model_prevents_capture(runner, monkeypatch):
    monkeypatch.setenv("MODEL_ID", "gemini-2.5-flash-lite")
    with pytest.raises(SystemExit):
        runner.main(["capture"])
    assert not runner.REPORTS.exists()


def test_transfer_uses_qualification_provider_and_separate_cache_and_reports(runner, monkeypatch):
    prompts = runner.DATA / "prompts"
    prompts.mkdir()
    prompt = prompts / "qualify.txt"
    prompt.write_text("qualification", "utf8")
    historical = prompts / "extract.txt"
    historical.write_text("original", "utf8")
    monkeypatch.setattr("desk.extract._ROOT", runner.DATA)
    monkeypatch.setattr(runner, "TRANSFER_PROMPT", prompt)
    monkeypatch.setattr(runner, "PROMPT", historical)
    monkeypatch.setattr(capture, "request", request)
    sent = []

    def respond(client, url, *, headers, json):
        sent.append(json["messages"][0]["content"])
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "usage": {"total_tokens": 53},
            "choices": [{"finish_reason": "stop", "message": {
                "role": "assistant", "content": '{"facts": []}',
            }}],
        })

    monkeypatch.setattr(httpx.Client, "post", respond)
    runner.main(["capture"])
    original = runner.cache_path(runner.MODEL)
    transfer = runner.DATA / "transfer"
    transfer.mkdir()
    cases, gold = runner.load(None)
    cases = [dict(cases[0], id="transfer-buyer")]
    gold = {"transfer-buyer": gold["a"]}
    for name, rows in (("cases", cases), ("gold", gold)):
        (transfer / f"{name}.jsonl").write_text(json.dumps(rows), "utf8")
    monkeypatch.setattr(runner, "TRANSFER", transfer)
    monkeypatch.setattr(runner, "load", {transfer: (cases, gold)}.__getitem__)
    with pytest.raises(SystemExit, match="Incomplete"):
        runner.main(["report", "--transfer"])
    runner.main(["capture", "--transfer"])
    assert sent == ["original", "qualification"]
    path = runner.cache_path(runner.MODEL, transfer=True)
    assert path.is_file() and path.parent == runner.REPORTS / ".captures/transfer"
    runner.main(["report", "--transfer"])
    record = json.loads((runner.REPORTS / "transfer.json").read_text("utf8"))
    assert record["results"]["live"][0]["id"] == "transfer-buyer"
    assert record["versions"]["cases.jsonl"] == runner.digest(transfer / "cases.jsonl")
    assert record["metrics"]["live"]["tokens"] == 53
    assert record["versions"]["prompts/qualify.txt"] == runner.digest(prompt)
    markdown = (runner.REPORTS / "transfer.md").read_text("utf8")
    assert markdown.startswith("# Transfer") and "(transfer.json)" in markdown
    assert not (runner.REPORTS / "generalization.json").exists()
    prompt.write_text("changed", "utf8")
    assert runner.cache_path(runner.MODEL, transfer=True) != path
    assert runner.cache_path(runner.MODEL) == original


def test_grouped_response_cannot_be_published_as_individual(runner, monkeypatch):
    monkeypatch.setattr(capture, "request", lambda turns: {
        "group": 1, "proposal": {"facts": []}, "error": None, "attempts": 1,
        "elapsed_ms": 7, "tokens": None,
    })
    runner.main(["capture"])
    with pytest.raises(SystemExit, match="Incomplete"):
        runner.main(["report"])
    assert not (runner.REPORTS / "generalization.json").exists()


def test_model_led_turn_scored_apart_from_phase13(runner, monkeypatch):
    cases, _ = runner.load(None)
    cases[0]["turns"][0] = (
        "Hi there! We're looking for a place in Fifth Settlement for our family. "
        "Ideally we'd like three bedrooms. As for the budget, my limit is 9.3m."
    )
    facts = [
        {"field": "district", "value": "fifth_settlement", "quote": "Fifth Settlement"},
        {"field": "bedrooms", "value": 3, "quote": "three bedrooms"},
        {"field": "price_max", "value": 9300000, "quote": "9.3m"},
    ]
    monkeypatch.setattr(capture, "request", lambda turns: {
        "proposal": {"facts": facts}, "error": None, "attempts": 1,
        "elapsed_ms": 7, "tokens": 81,
    })
    runner.main(["capture"])
    runner.main(["report"])
    record = json.loads((runner.REPORTS / "generalization.json").read_text("utf8"))
    assert record["metrics"]["hybrid"]["grounded"] == 1
    assert record["metrics"]["phase13"]["grounded"] == 0
    assert record["results"]["phase13"][0]["turns"][0]["action"] == "review"
    assert record["results"]["hybrid"][0]["turns"][0]["fields"]["price_max"] == 9300000


def test_offline_report_pairs_predictions_and_strips_untrusted_text(runner, monkeypatch):
    runner.main(["capture"])
    monkeypatch.delenv("MODEL_API_KEY")
    runner.main(["report"])
    report = (runner.REPORTS / "generalization.json").read_text("utf8")
    markdown = (runner.REPORTS / "generalization.md").read_text("utf8")
    assert "private" not in report + markdown
    record = json.loads(report)
    assert record["prefixes"] == record["retries"] == 1
    assert record["attempts"] == 2
    assert record["metrics"]["live"]["requests"] == 1
    assert record["metrics"]["live"]["validation_rejections"] == 1
    assert record["metrics"]["baseline"]["requests"] == 0
    assert record["metrics"]["hybrid"]["grounded"] == 0
    assert set(record["results"]) == {"baseline", "live", "phase13", "hybrid"}
    for mode, rows in record["results"].items():
        assert rows[0]["id"] == "a" and rows[0]["action"] == "stopped"
        assert len(rows[0]["turns"]) == 2
        assert record["common_review"][mode] == [0, 0]
        assert record["metrics"][mode]["opt_out_recall"] == [1, 1]


def test_common_review_uses_prior_holds_even_when_current_avoids_them(runner):
    held = {"id": "a", "turns": [{"action": "review"}, {"action": "review"}], "action": "review"}
    released = {"id": "a", "turns": [{"action": "ask"}, {"action": "ask"}], "action": "ask"}
    rows = {"phase13": [held], "hybrid": [released]}
    assert runner.common_review(rows, {"a": {"action": "ask"}}) == {
        "phase13": [0, 1], "hybrid": [1, 1],
    }


def test_clarification_score_requires_immediate_verified_resolution(runner):
    gold = {"buyer": {"turns": [
        {"fields": {"bedrooms": None}}, {"fields": {"bedrooms": 3, "down_max": None}},
        {"fields": {"bedrooms": 3, "down_max": 1000000}}
    ]}}
    turns = [
        {"action": "ask", "clarification": True, "question": "bedrooms", "fields": {}},
        {"action": "ask", "clarification": True, "question": "down_max", "fields": {"bedrooms": 3}},
        {"action": "review", "clarification": False, "question": None, "fields": {"down_max": 1000000}},
    ]
    rows = [{"id": "buyer", "turns": turns}]
    assert runner.clarified(rows, gold) == [1, 2]
    turns[1]["fields"]["bedrooms"] = 2
    assert runner.clarified(rows, gold) == [0, 2]
