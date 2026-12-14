"""Fail-closed fetch of an operator- or model-named public page.

This module is deliberately dependency-light: it is imported by more than one
domain module, so it must not depend on FastAPI, ORM models, or any provider
SDK.  It never follows redirects, never accepts credentials in the URL, and
refuses any host that resolves to a private, loopback, link-local, reserved,
multicast, or unspecified address.
"""

from __future__ import annotations

import ipaddress
import socket
from hashlib import sha256
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse

import httpx


class PublicFetchError(ValueError):
    """Stable error returned to the caller as a machine-readable code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


MAX_SOURCE_BYTES = 1_500_000
MAX_EXCERPT_CHARS = 16_000
_ALLOWED_CONTENT_TYPES = {"text/html", "application/xhtml+xml", "text/plain", "application/json"}
_SKIPPED_TAGS = {
    "nav", "header", "footer", "aside", "form", "svg",
    "canvas", "template", "script", "style", "noscript",
}


class _ReadableTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.content_parts: list[str] = []
        self.title_parts: list[str] = []
        self._in_title = False
        self._in_content = 0
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIPPED_TAGS:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in {"article", "main"}:
            self._in_content += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIPPED_TAGS and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in {"article", "main"} and self._in_content:
            self._in_content -= 1

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        text = " ".join(data.split())
        if not text:
            return
        self.parts.append(text)
        if self._in_content:
            self.content_parts.append(text)
        if self._in_title:
            self.title_parts.append(text)


def validate_public_url(url: str) -> str:
    try:
        parsed = urlparse(url)
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        hostname = parsed.hostname
    except ValueError as exc:
        raise PublicFetchError("INVALID_SOURCE_URL", "source_url is malformed") from exc
    if parsed.scheme not in {"http", "https"} or not hostname:
        raise PublicFetchError("INVALID_SOURCE_URL", "source_url must be an http(s) URL")
    if parsed.username or parsed.password:
        raise PublicFetchError("INVALID_SOURCE_URL", "source_url cannot contain credentials")
    host = hostname.rstrip(".")
    candidates: set[str] = set()
    try:
        candidates.add(str(ipaddress.ip_address(host)))
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except (OSError, socket.gaierror) as exc:
            raise PublicFetchError("SOURCE_HOST_UNRESOLVED", "source host could not be resolved") from exc
        candidates.update(str(item[4][0]) for item in infos if item and item[4])
    for value in candidates:
        address = ipaddress.ip_address(value)
        if (address.is_private or address.is_loopback or address.is_link_local
                or address.is_multicast or address.is_reserved or address.is_unspecified
                or not address.is_global):
            raise PublicFetchError(
                "SOURCE_PRIVATE_NETWORK_BLOCKED",
                "source host resolves to a private or local network",
            )
    return host


def readable_text(content: bytes, content_type: str) -> tuple[str, str, str]:
    if len(content) > MAX_SOURCE_BYTES:
        raise PublicFetchError("SOURCE_TOO_LARGE", "source response exceeds the 1.5 MB limit")
    text = content.decode("utf-8", errors="replace")
    if content_type in {"text/html", "application/xhtml+xml"}:
        parser = _ReadableTextParser()
        parser.feed(text)
        parser.close()
        title = " ".join(parser.title_parts).strip()
        focused = " ".join(parser.content_parts).strip()
        body = " ".join(part for part in (title, focused or " ".join(parser.parts)) if part).strip()
    else:
        title = ""
        body = " ".join(text.split())
    if not body:
        raise PublicFetchError("SOURCE_EMPTY", "source page did not contain readable text")
    return title[:300], body[:MAX_EXCERPT_CHARS], sha256(content).hexdigest()


def _stream_public_body(
    url: str,
    *,
    transport: httpx.BaseTransport | None,
    timeout: float,
    user_agent: str,
) -> tuple[int, str, bytes, str]:
    """Stream one public response through the shared guard.

    Returns ``(http_status, content_type, body, host)``.  The URL is validated
    before the connection opens, so no request is made for blocked targets.
    """
    host = validate_public_url(url)
    try:
        with httpx.Client(
            follow_redirects=False,
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": user_agent},
        ) as client:
            with client.stream("GET", url) as response:
                if 300 <= response.status_code < 400:
                    raise PublicFetchError(
                        "SOURCE_REDIRECT_REQUIRES_REVIEW",
                        "source redirects require an explicit operator review",
                    )
                if response.status_code >= 400:
                    raise PublicFetchError(
                        "SOURCE_FETCH_FAILED",
                        f"source page returned HTTP {response.status_code}",
                    )
                content_length = response.headers.get("content-length")
                try:
                    declared = int(content_length) if content_length else None
                except ValueError as exc:
                    raise PublicFetchError(
                        "SOURCE_FETCH_FAILED",
                        "source response has an invalid content length",
                    ) from exc
                if declared is not None and declared > MAX_SOURCE_BYTES:
                    raise PublicFetchError("SOURCE_TOO_LARGE", "source response exceeds the 1.5 MB limit")
                chunks: list[bytes] = []
                total = 0
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > MAX_SOURCE_BYTES:
                        raise PublicFetchError("SOURCE_TOO_LARGE", "source response exceeds the 1.5 MB limit")
                    chunks.append(chunk)
                status = response.status_code
                content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    except PublicFetchError:
        raise
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
        raise PublicFetchError("SOURCE_FETCH_FAILED", "source page could not be fetched") from exc
    if content_type not in _ALLOWED_CONTENT_TYPES:
        raise PublicFetchError(
            "SOURCE_CONTENT_TYPE_UNSUPPORTED",
            "source must be HTML, plain text, or JSON",
        )
    return status, content_type, b"".join(chunks), host


def fetch_public_snapshot(
    url: str,
    *,
    transport: httpx.BaseTransport | None = None,
    timeout: float = 8.0,
    user_agent: str = "AIContentWorkflowPublicFetch/1.0",
) -> dict[str, Any]:
    """Fetch one public page and return a reviewable, hashed snapshot."""
    url = url.strip()
    if any(character.isspace() or ord(character) < 32 or ord(character) == 127 for character in url):
        raise PublicFetchError("INVALID_SOURCE_URL", "source_url contains whitespace or control characters")
    status, content_type, content, host = _stream_public_body(
        url, transport=transport, timeout=timeout, user_agent=user_agent
    )
    title, excerpt, digest = readable_text(content, content_type)
    return {
        "url": url,
        "host": host,
        "title": title or host,
        "excerpt": excerpt,
        "content_hash": digest,
        "content_type": content_type,
        "http_status": status,
    }
