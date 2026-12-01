#!/usr/bin/env python3
"""Read-only HTTP smoke checks for a deployed Vanman instance.

This script performs GET requests only. It does not log in, submit forms,
change records, send messages, or initiate payments.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen


CHECKS = [
    ("/healthz", "health"),
    ("/readyz", "readiness"),
    ("/", "homepage"),
    ("/trust", "trust and transparency"),
    ("/privacy", "privacy notice"),
    ("/robots.txt", "robots.txt"),
    ("/sitemap.xml", "sitemap"),
    ("/static/style.css", "stylesheet asset"),
    ("/static/favicon.svg", "favicon asset"),
]
REQUIRED_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def check_url(base_url, path, timeout):
    url = urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
    request = Request(url, headers={"User-Agent": "Vanman-ReadOnly-Production-Smoke/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read(1_000_000)
            return response.status, response.headers, body, None
    except HTTPError as error:
        return error.code, error.headers, error.read(1_000_000), "HTTP error"
    except (URLError, TimeoutError, OSError) as error:
        return None, {}, b"", str(error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", help="Deployed base URL, e.g. https://example.onrender.com")
    parser.add_argument("--timeout", type=float, default=15.0)
    parser.add_argument("--allow-http", action="store_true", help="Allow HTTP for non-production staging only")
    args = parser.parse_args()

    parsed = urlsplit(args.base_url)
    if parsed.scheme not in ("https", "http") or not parsed.netloc or parsed.query or parsed.fragment:
        parser.error("Provide a valid base URL without query parameters or fragments.")
    if parsed.scheme != "https" and not args.allow_http:
        parser.error("Production smoke checks require HTTPS. Use --allow-http only for non-production staging.")

    failures = 0
    passed = 0
    for path, label in CHECKS:
        status, headers, body, error = check_url(args.base_url, path, args.timeout)
        if error or status != 200:
            print("FAIL  {} ({}){}".format(label, path, ": " + str(error or status)))
            failures += 1
            continue

        if path == "/":
            if b'href="/static/style.css"' not in body or b'href="/static/favicon.svg"' not in body:
                print("FAIL  homepage does not reference the expected stylesheet and favicon")
                failures += 1
                continue
        elif path == "/static/style.css":
            if not body.strip() or b":root" not in body or b"body" not in body or headers.get_content_type() != "text/css":
                print("FAIL  stylesheet is empty, invalid, or has the wrong content type")
                failures += 1
                continue
        elif path == "/static/favicon.svg":
            try:
                favicon_root = ET.fromstring(body)
            except ET.ParseError:
                favicon_root = None
            if favicon_root is None or favicon_root.tag.rsplit("}", 1)[-1] != "svg" or headers.get_content_type() != "image/svg+xml":
                print("FAIL  favicon is empty, invalid, or has the wrong content type")
                failures += 1
                continue
        elif path == "/healthz":
            try:
                payload = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                payload = {}
            if payload.get("status") != "ok":
                print("FAIL  health endpoint returned unexpected content")
                failures += 1
                continue
        elif path == "/readyz":
            try:
                payload = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                payload = {}
            if payload.get("status") != "ready" or payload.get("database") != "available":
                print("FAIL  readiness endpoint did not confirm database availability")
                failures += 1
                continue

        if path == "/":
            missing_headers = [
                header for header, expected in REQUIRED_HEADERS.items()
                if headers.get(header) != expected
            ]
            if missing_headers:
                for header in missing_headers:
                    print("FAIL  missing or incorrect security header: {}".format(header))
                failures += len(missing_headers)
                continue
            if parsed.scheme == "https" and not headers.get("Strict-Transport-Security"):
                print("WARN  HSTS header not observed on homepage response")

        print("PASS  {} ({})".format(label, path))
        passed += 1

    print("\n{} passed; {} failed.".format(passed, failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
