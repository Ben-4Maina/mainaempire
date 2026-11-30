import json
import urllib.error
from types import SimpleNamespace

import pytest

from app import app
import sales_suite


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self, limit):
        return json.dumps(self.payload).encode("utf-8")


def _ok(content):
    return FakeResponse({
        "choices": [{"message": {"content": content}}]
    })


def _http_error(url, status):
    return urllib.error.HTTPError(url, status, "provider error", {}, None)


def _request(url):
    from urllib.request import Request
    return Request(url, data=b"{}", headers={"Authorization": "Bearer test-only"})


def test_openrouter_is_used_after_gemini_and_gemini_model_fallback_fail(monkeypatch):
    primary = _request("https://gemini.example/v1/chat/completions")
    gemini_fallback = _request("https://gemini.example/v1/chat/completions")
    openrouter = _request("https://openrouter.example/api/v1/chat/completions")
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request.full_url, timeout))
        if len(calls) <= 3:
            raise _http_error(request.full_url, 503)
        return _ok("OpenRouter test analysis")

    monkeypatch.setattr(sales_suite.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(sales_suite.time, "sleep", lambda _seconds: None)

    with app.app_context():
        result = sales_suite._ai_chat_completion(
            primary, 18, fallback_req=gemini_fallback, openrouter_req=openrouter
        )

    assert result == "OpenRouter test analysis"
    assert [call[0] for call in calls] == [
        primary.full_url,
        primary.full_url,
        gemini_fallback.full_url,
        openrouter.full_url,
    ]
    assert all(timeout == 5 for _url, timeout in calls)


def test_openrouter_is_used_after_repeated_gemini_socket_failures(monkeypatch):
    primary = _request("https://gemini.example/v1/chat/completions")
    openrouter = _request("https://openrouter.example/api/v1/chat/completions")
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        if len(calls) <= 2:
            raise TimeoutError("simulated timeout")
        return _ok("Recovered through OpenRouter")

    monkeypatch.setattr(sales_suite.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(sales_suite.time, "sleep", lambda _seconds: None)

    with app.app_context():
        result = sales_suite._ai_chat_completion(
            primary, 18, openrouter_req=openrouter
        )

    assert result == "Recovered through OpenRouter"
    assert calls == [primary.full_url, primary.full_url, openrouter.full_url]


def test_plain_text_and_text_block_content_are_supported(monkeypatch):
    primary = _request("https://gemini.example/v1/chat/completions")
    responses = iter([
        _ok("  plain response  "),
        _ok([{"type": "text", "text": "block response"}]),
    ])
    monkeypatch.setattr(
        sales_suite.urllib.request,
        "urlopen",
        lambda request, timeout: next(responses),
    )

    with app.app_context():
        assert sales_suite._ai_chat_completion(primary, 5) == "plain response"
        assert sales_suite._ai_chat_completion(primary, 5) == "block response"


def test_provider_http_failure_is_returned_when_no_fallback_is_configured(monkeypatch):
    primary = _request("https://gemini.example/v1/chat/completions")
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        raise _http_error(request.full_url, 503)

    monkeypatch.setattr(sales_suite.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(sales_suite.time, "sleep", lambda _seconds: None)

    with app.app_context():
        with pytest.raises(urllib.error.HTTPError) as error:
            sales_suite._ai_chat_completion(primary, 5)

    assert error.value.code == 503
    assert calls == [primary.full_url, primary.full_url]


def test_openrouter_request_is_not_attempted_when_gemini_succeeds(monkeypatch):
    primary = _request("https://gemini.example/v1/chat/completions")
    openrouter = _request("https://openrouter.example/api/v1/chat/completions")
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        return _ok("Gemini response")

    monkeypatch.setattr(sales_suite.urllib.request, "urlopen", fake_urlopen)

    with app.app_context():
        result = sales_suite._ai_chat_completion(
            primary, 5, openrouter_req=openrouter
        )

    assert result == "Gemini response"
    assert calls == [primary.full_url]
