"""GET-only production smoke test for the five-product Vanman V2 public site."""
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

PRODUCTS = (
    ("vanman-crm", "Vanman CRM"),
    ("workflowgenius", "WorkflowGenius"),
    ("commercepilot", "CommercePilot"),
    ("supportbot", "SupportBot"),
    ("profitpilot", "ProfitPilot"),
)

class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def fetch(opener, base_url, path):
    request = urllib.request.Request(base_url + path, headers={"User-Agent": "Vanman-Five-Product-Smoke-Test/1.0"}, method="GET")
    try:
        response = opener.open(request, timeout=15)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read(65536)
    return response.status, response.headers, response.read(65536)

def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) != 1:
        print("Usage: python scripts/vanman_live_smoke.py https://vanman-v2.onrender.com")
        return 2
    parsed = urllib.parse.urlsplit(argv[0].strip().rstrip("/"))
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        print("FAIL: provide a valid HTTPS base URL without embedded credentials.")
        return 2
    base_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", "")).rstrip("/")
    opener = urllib.request.build_opener(NoRedirectHandler())
    failures, responses = [], {}
    checks = [
        ("/healthz", 200), ("/readyz", 200), ("/", 200), ("/products", 200),
        ("/robots.txt", 200), ("/sitemap.xml", 200), ("/divisions", 302),
        ("/app", 302), ("/products/deliveryflow", 404),
        ("/static/favicon.svg", 200), ("/favicon.ico", 302),
    ] + [("/products/" + slug, 200) for slug, _ in PRODUCTS]
    for path, expected in checks:
        try:
            status, headers, body = fetch(opener, base_url, path)
            responses[path] = (status, headers, body)
            if status != expected:
                failures.append("%s returned HTTP %s (expected %s)" % (path, status, expected))
            else:
                print("PASS: %s returned HTTP %s" % (path, status))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            failures.append("%s could not be reached (%s)" % (path, type(exc).__name__))
    for path in ("/healthz", "/readyz"):
        if path in responses and responses[path][0] == 200:
            try:
                payload = json.loads(responses[path][2].decode("utf-8"))
                if path == "/healthz" and payload.get("status") != "ok":
                    failures.append("/healthz did not report status=ok")
                if path == "/readyz" and (payload.get("status") != "ready" or payload.get("database") != "available"):
                    failures.append("/readyz did not confirm database readiness")
            except (ValueError, UnicodeDecodeError):
                failures.append(path + " did not return valid JSON")
    for path in ("/", "/products"):
        if path in responses and responses[path][0] == 200:
            body = responses[path][2]
            for _slug, name in PRODUCTS:
                if name.encode() not in body:
                    failures.append(path + " missing " + name)
            if body.count(b'class="product-card"') != 5:
                failures.append(path + " did not render exactly five product cards")
    for slug, name in PRODUCTS:
        path = "/products/" + slug
        if path in responses and responses[path][0] == 200 and name.encode() not in responses[path][2]:
            failures.append(path + " did not contain the expected product name")
    if "/robots.txt" in responses and responses["/robots.txt"][0] == 200 and b"Disallow: /app" not in responses["/robots.txt"][2]:
        failures.append("robots.txt does not disallow private workspace routes")
    if "/sitemap.xml" in responses and responses["/sitemap.xml"][0] == 200:
        body = responses["/sitemap.xml"][2]
        for slug, _name in PRODUCTS:
            if ("/products/" + slug).encode() not in body:
                failures.append("sitemap missing " + slug)
        if b"/app" in body:
            failures.append("sitemap exposes a private workspace route")
    if "/divisions" in responses and responses["/divisions"][0] == 302:
        if not responses["/divisions"][1].get("Location", "").endswith("/products"):
            failures.append("public divisions did not redirect to the five-product catalogue")
    if "/" in responses and responses["/"][0] == 200:
        headers = responses["/"][1]
        for name, expected in (("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "strict-origin-when-cross-origin")):
            if headers.get(name) != expected:
                failures.append("Homepage missing expected " + name + " header")
    if failures:
        print("\nSmoke test result: FAIL")
        for failure in failures:
            print("- " + failure)
        return 1
    print("\nSmoke test result: PASS. Five product pages, catalogue, readiness, access gates and discovery metadata passed.")
    print("This GET-only smoke test does not certify authenticated workflows or external provider transactions.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
