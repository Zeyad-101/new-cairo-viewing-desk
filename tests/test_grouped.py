import json

import httpx
import pytest

from evals import capture, dataset

MODEL = "gemini-3.6-flash"


@pytest.fixture
def bench(tmp_path, monkeypatch):
    from evals import grouped

    monkeypatch.setattr(capture, "CACHE", tmp_path)
    monkeypatch.setenv("MODEL_ID", MODEL)
    monkeypatch.setenv("MODEL_URL", capture.ENDPOINT)
    monkeypatch.setenv("MODEL_API_KEY", "dummy")
    monkeypatch.setattr(grouped.time, "sleep", lambda _: None)
    return grouped


def reply(content):
    message = {"role": "assistant", "content": content}
    return httpx.Response(200, json={"choices": [{"message": message, "finish_reason": "stop"}],
                                     "usage": {"total_tokens": 120}})


def test_grouped_resume_and_replay(bench, monkeypatch):
    cases, _ = dataset.load(bench.DATA)
    groups = []
    statuses = iter([429, 200, 403])

    def post(url, *, headers, json, timeout):
        assert url == capture.ENDPOINT and timeout == 180
        assert json["model"] == MODEL and json["response_format"] == {"type": "json_object"}
        system, user = json["messages"]
        assert bench.PROMPT.read_text("utf8") in system["content"]
        status = next(statuses, 200)
        if status != 200:
            return httpx.Response(status, text="private body")
        items = decoder(user["content"])
        assert set(items) == {str(i) for i in range(len(items))}
        assert all(set(item) == {"history", "current"} for item in items.values())
        groups.append({tuple(item["history"] + [item["current"]]) for item in items.values()})
        return reply(encoder({k: {"facts": [v["current"]]} for k, v in reversed(items.items())}))

    decoder, encoder = json.loads, json.dumps
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(capture.CapturePaused, match="403") as error:
        bench.main()
    assert "private body" not in str(error.value)
    with pytest.raises(ValueError):
        bench.load_groups(MODEL)
    bench.main()
    responses, meta = bench.load_groups(MODEL)
    assert len(groups) == 8 and sum(map(len, groups)) == 142
    for case in cases:
        prefixes = set(capture.prefixes([case], legacy_stop=False))
        assert all(len(group & prefixes) <= 1 for group in groups)
    assert set(responses) == set(capture.prefixes(cases, legacy_stop=False))
    for turns, row in responses.items():
        assert row["proposal"] == {"facts": [turns[-1]]}
        assert row["tokens"] is row["elapsed_ms"] is row["error"] is None
    assert meta["total_tokens"] == 960 and meta["groups"] == 8 and meta["histories"] == 142
    assert meta["attempts"] == 9
    with pytest.raises(ValueError):
        bench.load_groups("gemini-3.7-flash")
    monkeypatch.setattr(bench, "WRAPPER", "different instructions")
    with pytest.raises(ValueError):
        bench.load_groups(MODEL)


@pytest.mark.parametrize("content", ['{}', '{"0":{},"0":{}}', '{"0":{},"1":{}}', '[]'])
def test_reject_misaligned_response(bench, content):
    with pytest.raises(capture.CapturePaused):
        bench.decode(reply(content), {"0"})


@pytest.mark.parametrize("field,value", [("MODEL_ID", "gemini-3.5-flash"),
                                        ("MODEL_URL", "https://other.invalid"),
                                        ("MODEL_API_KEY", " ")])
def test_reject_configuration(bench, field, value, monkeypatch):
    monkeypatch.setenv(field, value)
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("unexpected request"))
    with pytest.raises(capture.CapturePaused):
        bench.main()


def test_transient_failures_bounded(bench, monkeypatch):
    calls = []

    def post(*args, **kwargs):
        calls.append(1)
        return httpx.Response(503, text="private")

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(capture.CapturePaused) as error:
        bench.main()
    assert 1 < len(calls) <= 4
    assert "private" not in str(error.value)


def test_last_group_substitution_is_explicit_and_auditable(bench, monkeypatch):
    def post(*args, **kwargs):
        inputs = json.loads(kwargs["json"]["messages"][1]["content"])
        return reply(json.dumps({k: {"facts": []} for k in inputs}))

    monkeypatch.setattr(httpx, "post", post)
    bench.main(only=range(1, 8))
    monkeypatch.setenv("MODEL_ID", "gemini-3-flash-preview")
    bench.main(only=[8])
    with pytest.raises(ValueError):
        bench.load_groups(MODEL)
    rows, meta = bench.load_groups(MODEL, last_model="gemini-3-flash-preview")
    assert len(rows) == 142
    assert meta["models"] == [MODEL] * 7 + ["gemini-3-flash-preview"]
    assert sum(r["group"] == 8 for r in rows.values()) == 17
