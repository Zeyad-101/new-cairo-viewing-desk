import httpx
import pytest

from evals import capture


def test_captures_prior_turns_once_and_skips_recognized_stop(monkeypatch, tmp_path):
    sent = []

    def provider(text, history, usage):
        sent.append((text, history))
        usage.update(total_tokens=100, provider_response=True)
        return {"facts": []}

    monkeypatch.setattr(capture, "_live", provider)
    cases = [{"turns": ["budget 5m", "Fifth Settlement", "stop", "new message"]}]
    path = tmp_path / "cache.jsonl"
    result = capture.collect(cases, path, workers=1)
    assert sent == [("budget 5m", []), ("Fifth Settlement", ["budget 5m"])]
    assert result[("budget 5m",)]["proposal"] == {"facts": []}
    assert capture.collect(cases, path) == result
    assert len(sent) == 2
    assert "budget" not in path.read_text()
    with pytest.raises(ValueError):
        capture.collect([{"turns": ["other"]}], path)


def test_quota_stops_instead_of_scoring(monkeypatch, tmp_path):
    def quota(*args):
        request = httpx.Request("POST", "https://example.invalid")
        r = httpx.Response(429, request=request, text="PerDay")
        r.raise_for_status()

    monkeypatch.setattr(capture, "_live", quota)
    with pytest.raises(RuntimeError, match="quota"):
        capture.collect([{"turns": ["test"]}], tmp_path / "data")


def test_temporary_errors_keep_original_message(monkeypatch):
    attempts = []

    def flaky(text, history, usage):
        attempts.append(text)
        if len(attempts) == 1:
            raise httpx.ReadTimeout("transient")
        return {"facts": []}

    monkeypatch.setattr(capture, "_live", flaky)
    monkeypatch.setattr(capture.time, "sleep", lambda _: None)
    result = capture.request(("first", "second"))
    assert attempts == ["second", "second"]
    assert result["error"] is None and result["attempts"] == 2
