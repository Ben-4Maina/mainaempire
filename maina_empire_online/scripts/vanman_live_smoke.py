"""Non-destructive smoke test for a deployed Vanman instance.

Run from the maina_empire_online directory:
    python scripts/vanman_live_smoke.py https://your-deployed-host.example

The script performs GET requests only. It does not log in, submit forms, send
email, create records, or initiate payments. It never accepts credentials.
"""
import json
import sys
import urllib.error
import urllib.parse
import urllib.request


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(opener, base_url, path):
    url = base_url + path
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Vanman-Production-Smoke-Test/1.0"},
        method="GET",
    )
    try:
        response = opener.open(request, timeout=15)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read(65536)
    return response.status, response.headers, response.read(65536)


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) != 1:
        print("Usage: python scripts/vanman_live_smoke.py https://your-host")
        return 2

    parsed = urllib.parse.urlsplit(argv[0].strip().rstrip("/"))
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        print("FAIL: provide a valid HTTPS base URL without embedded credentials.")
        return 2
    base_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", "")).rstrip("/")
    opener = urllib.request.build_opener(NoRedirectHandler())
    failures = []

    checks = (
        ("/healthz", 200),
        ("/readyz", 200),
        ("/", 302),
        ("/divisions", 200),
        ("/app", 302),
        ("/static/guides/index.html", 200),
        ("/static/favicon.svg", 200),
        ("/favicon.ico", 302),
    )
    responses = {}
    for path, expected in checks:
        try:
            status, headers, body = fetch(opener, base_url, path)
            responses[path] = (status, headers, body)
            if status != expected:
                failures.append("%s returned HTTP %s (expected %s)" % (path, status, expected))
            else:
                print("PASS: %s returned HTTP %s" % (path, status))
        except (urllib.error.URLError, TimeoutError, OSError):
            failures.append("%s could not be reached" % path)
            print("FAIL: %s could not be reached" % path)

    if "/healthz" in responses and responses["/healthz"][0] == 200:
        try:
            if json.loads(responses["/healthz"][2].decode("utf-8")).get("status") != "ok":
                failures.append("/healthz did not report status=ok")
        except (ValueError, UnicodeDecodeError):
            failures.append("/healthz did not return valid JSON")

    if "/readyz" in responses and responses["/readyz"][0] == 200:
        try:
            payload = json.loads(responses["/readyz"][2].decode("utf-8"))
            if payload.get("status") != "ready" or payload.get("database") != "available":
                failures.append("/readyz did not confirm database readiness")
        except (ValueError, UnicodeDecodeError):
            failures.append("/readyz did not return valid JSON")

    if "/" in responses and responses["/"][0] == 302:
        headers = responses["/"][1]
        for name, expected in (
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
            ("Referrer-Policy", "strict-origin-when-cross-origin"),
        ):
            if headers.get(name) != expected:
                failures.append("Homepage missing expected %s header" % name)
        if "max-age=31536000" not in headers.get("Strict-Transport-Security", ""):
            failures.append("Homepage missing expected production HSTS header")
        location = headers.get("Location", "")
        if not location.endswith("/divisions"):
            failures.append("Homepage did not redirect to the public divisions directory")

    if "/divisions" in responses and responses["/divisions"][0] == 200:
        if b"VANMAN" not in responses["/divisions"][2].upper():
            failures.append("Public divisions page did not contain the Vanman brand")

    if "/app" in responses and responses["/app"][0] == 302:
        location = responses["/app"][1].get("Location", "")
        if "/login" not in location:
            failures.append("Anonymous workspace redirect did not lead to sign-in")

    if "/favicon.ico" in responses and responses["/favicon.ico"][0] == 302:
        if not responses["/favicon.ico"][1].get("Location", "").endswith("/static/favicon.svg"):
            failures.append("Legacy favicon route did not redirect to the SVG asset")

    if failures:
        print("\\nSmoke test result: FAIL")
        for failure in failures:
            print("- " + failure)
        return 1
    print("\\nSmoke test result: PASS. Public routes, database readiness, access gate and security headers responded as expected.")
    print("This does not verify authenticated customer/admin workflows or external provider transactions.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
