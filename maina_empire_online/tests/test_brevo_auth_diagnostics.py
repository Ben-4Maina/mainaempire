import io
import json
import urllib.error

from vanman_v2 import notifications


def test_brevo_check_uses_account_endpoint_and_api_key_header(monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", '"xkeysib-test-secret"')
    seen = {}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps({"email": "admin@example.com"}).encode()

    def fake_urlopen(req, timeout):
        seen["url"] = req.full_url
        seen["key"] = req.get_header("Api-key")
        seen["timeout"] = timeout
        return Response()

    monkeypatch.setattr(notifications.urllib.request, "urlopen", fake_urlopen)
    result = notifications.check_connection()

    assert result["ok"] is True
    assert "admin@example.com" in result["message"]
    assert seen["url"] == "https://api.brevo.com/v3/account"
    assert seen["key"] == "xkeysib-test-secret"
    assert seen["timeout"] == 12


def test_brevo_check_reports_safe_provider_401(monkeypatch):
    secret = "xkeysib-private-test"
    monkeypatch.setenv("BREVO_API_KEY", secret)

    def fake_urlopen(req, timeout):
        raise urllib.error.HTTPError(
            req.full_url, 401, "Unauthorized", {},
            io.BytesIO(json.dumps({
                "code": "unauthorized",
                "message": "Key not found " + secret,
            }).encode()),
        )

    monkeypatch.setattr(notifications.urllib.request, "urlopen", fake_urlopen)
    result = notifications.check_connection()

    assert result["ok"] is False
    assert "Brevo HTTP 401" in result["message"]
    assert "unauthorized" in result["message"]
    assert secret not in result["message"]


def test_brevo_check_handles_missing_key(monkeypatch):
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    result = notifications.check_connection()
    assert result == {"ok": False, "message": "BREVO_API_KEY is missing."}


def test_api_key_normalisation_only_trims_whitespace_and_matching_quotes():
    assert notifications._normalise_api_key('  "abc123"  ') == "abc123"
    assert notifications._normalise_api_key("  abc123  ") == "abc123"
    assert notifications._normalise_api_key("'abc123'") == "abc123"
