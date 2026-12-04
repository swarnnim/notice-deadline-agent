#!/usr/bin/env python3
"""Olostep fetch layer for the Notice-to-Deadline Agent.

Turns a notice URL into clean text the agent can triage:

1. ``OLOSTEP_FIXTURE`` set  -> replay a recorded Olostep /v1/scrapes
   response from disk (offline judging; no network, no key). The
   fixture is a response in the documented API schema, labelled as a
   fixture in its ``_fixture_note`` field.
2. ``OLOSTEP_API_KEY`` set  -> live Olostep scrape: POST
   https://api.olostep.com/v1/scrapes with ``formats: ["markdown"]``
   and the ``postlight`` transformer, so JavaScript-rendered notice
   pages (registrar portals, hackathon pages) come back as clean
   markdown. Free trial: 500 requests, no card (hackathon code
   HMNG5KL).
3. Neither set              -> plain stdlib fetch + HTML-to-text, so
   the --url mode still works for judges without a key on ordinary
   pages. JS-heavy pages are exactly what Olostep adds.

Stdlib only (urllib). The API key is read from the environment by the
caller and is never printed or logged. Only http/https URLs are
fetched. Network and HTTP failures raise FetchError with a readable
message; the agent turns them into checklist items instead of
crashing.

API reference (public docs): POST /v1/scrapes takes ``url_to_scrape``
and ``formats`` (html/markdown/text/json/...), returns
``result.markdown_content`` and ``result.page_metadata``.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

API_URL = "https://api.olostep.com/v1/scrapes"
_USER_AGENT = "Notice-to-Deadline-Agent/1.0 (Homingo Hack Days 2026)"


class FetchError(Exception):
    """A fetch failed in a way the user can act on (bad URL, HTTP
    error, empty page). Never carries the API key."""


def _check_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise FetchError(f"not a valid http(s) URL: {url!r}")


def _open(request: Request, opener, timeout: int = 120) -> bytes:
    try:
        with opener(request, timeout=timeout) as response:
            return response.read()
    except HTTPError as exc:
        raise FetchError(f"HTTP {exc.code} fetching {request.full_url}") from exc
    except URLError as exc:
        raise FetchError(f"network error fetching {request.full_url}: {exc.reason}") from exc
    except FetchError:
        raise
    except Exception as exc:  # timeouts, TLS, fake openers in tests...
        raise FetchError(f"fetch failed for {request.full_url}: {exc}") from exc


# --------------------------------------------------------------------------
# Olostep
# --------------------------------------------------------------------------

def build_scrape_request(url: str, api_key: str) -> Request:
    """Build the documented POST /v1/scrapes request (markdown out,
    postlight cleanup so nav/ads do not pollute deadline extraction)."""
    payload = json.dumps({
        "url_to_scrape": url,
        "formats": ["markdown"],
        "transformer": "postlight",
        "remove_images": True,
    }).encode("utf-8")
    return Request(
        API_URL,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": _USER_AGENT,
        },
    )


def parse_scrape_response(payload: dict) -> tuple[str, str]:
    """(markdown_text, page_title) from an Olostep scrape response."""
    result = payload.get("result") or {}
    text = (result.get("markdown_content") or result.get("text_content") or "").strip()
    if not text:
        raise FetchError("Olostep returned no page content for this URL")
    metadata = result.get("page_metadata") or {}
    title = (metadata.get("title") or "").strip()
    return text, title


def fetch_via_olostep(url: str, api_key: str, opener=urlopen) -> tuple[str, str]:
    _check_url(url)
    raw = _open(build_scrape_request(url, api_key), opener)
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise FetchError("Olostep returned a non-JSON response") from exc
    return parse_scrape_response(payload)


def fetch_via_fixture(fixture_path: str) -> tuple[str, str]:
    """Replay a recorded-shape Olostep response from disk (offline)."""
    try:
        with open(fixture_path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except OSError as exc:
        raise FetchError(f"cannot read Olostep fixture {fixture_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise FetchError(f"Olostep fixture {fixture_path} is not valid JSON") from exc
    return parse_scrape_response(payload)


# --------------------------------------------------------------------------
# Plain-fetch fallback (no key): stdlib GET + HTML-to-text
# --------------------------------------------------------------------------

class _TextExtractor(HTMLParser):
    _SKIP = {"script", "style", "noscript", "svg"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_title = False
        self.title_parts: list[str] = []
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1
        if tag == "title":
            self._in_title = True
        if tag in ("p", "div", "li", "br", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title_parts.append(data)
        elif not self._skip_depth:
            self.parts.append(data)


def html_to_text(html: str) -> tuple[str, str]:
    parser = _TextExtractor()
    parser.feed(html)
    title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip()
    text = re.sub(r"[ \t]+", " ", "".join(parser.parts))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text, title


def fetch_direct(url: str, opener=urlopen) -> tuple[str, str]:
    _check_url(url)
    request = Request(url, headers={"User-Agent": _USER_AGENT})
    raw = _open(request, opener)
    body = raw.decode("utf-8", errors="replace")
    if "<html" in body[:2000].lower() or "<!doctype" in body[:2000].lower():
        text, title = html_to_text(body)
    else:
        text, title = body.strip(), ""
    if not text:
        raise FetchError(f"no readable text found at {url}")
    return text, title


# --------------------------------------------------------------------------
# Entry point used by agent.py
# --------------------------------------------------------------------------

def fetch_notice(url: str, api_key: str | None = None,
                 fixture_path: str | None = None, opener=urlopen) -> dict:
    """Fetch one notice URL. Returns {text, title, via} where via is
    'olostep-fixture', 'olostep' or 'direct'."""
    if fixture_path:
        text, title = fetch_via_fixture(fixture_path)
        return {"text": text, "title": title, "via": "olostep-fixture"}
    if api_key:
        text, title = fetch_via_olostep(url, api_key, opener=opener)
        return {"text": text, "title": title, "via": "olostep"}
    text, title = fetch_direct(url, opener=opener)
    return {"text": text, "title": title, "via": "direct"}
