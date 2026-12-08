import io
import json
import urllib.error

from vanman_v2 import worker


def test_generate_uses_fallback_model_after_primary_503(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")
    monkeypatch.delenv("GEMINI_FALLBACK_MODEL", raising=False)
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        if "gemini-3.8-flash:generateContent" in request.full_url:
            raise urllib.error.HTTPError(
                request.full_url, 503, "temporarily unavailable",
                {"Retry-After": "0"}, None,
            )
        payload = {
            "candidates": [{
                "content": {"parts": [{"text": "Fallback generated successfully"}]}
            }]
        }
        return io.BytesIO(json.dumps(payload).encode("utf-8"))

    monkeypatch.setattr(worker.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(worker.time, "sleep", lambda _delay: None)

    result = worker.generate("Maina-AI Business Profile", "Test business", max_attempts=1)

    assert result["text"] == "Fallback generated successfully"
    assert result["model"] == "gemini-3.5-flash-lite"
    assert len(calls) == 2
    assert "gemini-3.8-flash:generateContent" in calls[0]
    assert "gemini-3.5-flash-lite:generateContent" in calls[1]


def test_generate_does_not_fallback_for_non_503_retryable_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        raise urllib.error.HTTPError(
            request.full_url, 429, "rate limited",
            {"Retry-After": "0"}, None,
        )

    monkeypatch.setattr(worker.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(worker.time, "sleep", lambda _delay: None)

    import pytest
    with pytest.raises(RuntimeError, match="HTTP 429"):
        worker.generate("Maina-AI Business Profile", "Test business", max_attempts=1)

    assert len(calls) == 1


def test_generate_uses_fallback_model_after_primary_connection_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.delenv("GEMINI_FALLBACK_MODEL", raising=False)
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        if "gemini-2.5-flash:generateContent" in request.full_url:
            raise urllib.error.URLError("temporary connection failure")
        payload = {
            "candidates": [{
                "content": {"parts": [{"text": "Fallback generated successfully"}]}
            }]
        }
        return io.BytesIO(json.dumps(payload).encode("utf-8"))

    monkeypatch.setattr(worker.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(worker.time, "sleep", lambda _delay: None)

    result = worker.generate("Maina-AI Business Profile", "Test business", max_attempts=1)

    assert result["text"] == "Fallback generated successfully"
    assert result["model"] == "gemini-3.5-flash-lite"
    assert len(calls) == 2
    assert "gemini-2.5-flash:generateContent" in calls[0]
    assert "gemini-3.5-flash-lite:generateContent" in calls[1]
