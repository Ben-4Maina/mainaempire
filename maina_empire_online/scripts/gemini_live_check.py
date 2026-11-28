"""Secret-safe live smoke test for Maina Empire's Gemini-compatible endpoint.

Run from maina_empire_online:
    AI_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai \
    AI_API_KEY=... AI_MODEL=gemini-2.5-flash python scripts/gemini_live_check.py

Never pass secrets as command-line arguments or commit them to source control.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


def main():
    endpoint = os.environ.get("AI_API_BASE_URL", "").strip().rstrip("/")
    key = os.environ.get("AI_API_KEY", "").strip()
    model = os.environ.get("AI_MODEL", "").strip()
    if not endpoint or not key or not model:
        print("FAIL: set AI_API_BASE_URL, AI_API_KEY and AI_MODEL in the environment.")
        return 2
    parsed = urllib.parse.urlsplit(endpoint)
    if parsed.scheme != "https" or not parsed.netloc:
        print("FAIL: AI_API_BASE_URL must be a valid HTTPS URL.")
        return 2

    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": "You are a connectivity test. Reply briefly."},
            {"role": "user", "content": "Reply with exactly: MAIN A EMPIRE GEMINI CONNECTION OK"},
        ],
    }
    request = urllib.request.Request(
        endpoint + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
            result = json.loads(response.read(250_000).decode("utf-8"))
        content = result["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            print("FAIL: provider responded but returned no message content.")
            return 1
        print("PASS: Gemini endpoint responded successfully (HTTP %s)." % status)
        print("Model response: " + content.strip()[:500])
        return 0
    except urllib.error.HTTPError as exc:
        print("FAIL: Gemini returned HTTP %s. Check key, model, access and quota." % exc.code)
        return 1
    except (urllib.error.URLError, TimeoutError):
        print("FAIL: could not reach Gemini. Check network access and endpoint.")
        return 1
    except (ValueError, KeyError, TypeError):
        print("FAIL: provider response was not valid chat-completions JSON.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
