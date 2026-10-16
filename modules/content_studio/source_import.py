"""Operator-initiated, rights-aware source snapshotting.

The content studio does not crawl pages in the background.  An operator can
explicitly request a small public HTML/text snapshot, which is stripped to
readable text and returned as material for a separately reviewed rewrite.  URL
validation rejects localhost and private-network targets to keep this helper
from becoming an SSRF proxy.
"""
from __future__ import annotations

from hashlib import sha256
from html.parser import HTMLParser
import ipaddress
import socket
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx


class SourceImportError(ValueError):
    """Stable errors exposed by the explicit source snapshot endpoint."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


MAX_SOURCE_BYTES = 1_500_000
MAX_EXCERPT_CHARS = 16_000
_ALLOWED_CONTENT_TYPES = {"text/html", "application/xhtml+xml", "text/plain", "application/json"}


class _ReadableTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.content_parts: list[str] = []
        self.title_parts: list[str] = []
        self._skip_depth = 0
        self._content_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg", "canvas", "template", "nav", "header", "footer", "aside", "form"}:
            self._skip_depth += 1
        if tag in {"article", "main"}:
            self._content_depth += 1
        if tag == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg", "canvas", "template", "nav", "header", "footer", "aside", "form"} and self._skip_depth:
            self._skip_depth -= 1
        if tag in {"article", "main"} and self._content_depth:
            self._content_depth -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        normalized = " ".join(data.split())
        if not normalized:
            return
        self.parts.append(normalized)
        if self._content_depth:
            self.content_parts.append(normalized)
        if self._in_title:
            self.title_parts.append(normalized)


def _public_host(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise SourceImportError("INVALID_SOURCE_URL", "source_url must be an http(s) URL")
    if parsed.username or parsed.password:
        raise SourceImportError("INVALID_SOURCE_URL", "source_url cannot contain credentials")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise SourceImportError("INVALID_SOURCE_URL", "source_url contains an invalid port") from exc
    host = parsed.hostname.rstrip(".")
    candidates: set[str] = set()
    try:
        candidates.add(str(ipaddress.ip_address(host)))
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except (OSError, socket.gaierror) as exc:
            raise SourceImportError("SOURCE_HOST_UNRESOLVED", "source host could not be resolved") from exc
        candidates.update(str(item[4][0]) for item in infos if item and item[4])
    for value in candidates:
        address = ipaddress.ip_address(value)
        if address.is_private or address.is_loopback or address.is_link_local or address.is_multicast or address.is_reserved or address.is_unspecified:
            raise SourceImportError("SOURCE_PRIVATE_NETWORK_BLOCKED", "source host resolves to a private or local network")
    return host


def _readable_text(content: bytes, content_type: str) -> tuple[str, str, str]:
    if len(content) > MAX_SOURCE_BYTES:
        raise SourceImportError("SOURCE_TOO_LARGE", "source response exceeds the 1.5 MB snapshot limit")
    try:
        text = content.decode("utf-8", errors="replace")
    except Exception as exc:  # pragma: no cover - bytes.decode is defensive here
        raise SourceImportError("SOURCE_DECODE_FAILED", "source response could not be decoded") from exc
    parser = _ReadableTextParser()
    if content_type in {"text/html", "application/xhtml+xml"}:
        try:
            parser.feed(text)
            parser.close()
        except Exception as exc:
            raise SourceImportError("SOURCE_PARSE_FAILED", "source HTML could not be parsed") from exc
        title = " ".join(parser.title_parts).strip()
        focused = " ".join(parser.content_parts).strip()
        # Prefer the semantic article/main region when a page exposes one.
        # Keep the document title as a useful cue for the editor while
        # dropping navigation, footer and account chrome that otherwise
        # pollutes the model prompt.
        readable = " ".join(part for part in (title, focused or " ".join(parser.parts)) if part).strip()
    else:
        title = ""
        readable = " ".join(text.split())
    if not readable:
        raise SourceImportError("SOURCE_EMPTY", "source page did not contain readable text")
    return title[:300], readable[:MAX_EXCERPT_CHARS], sha256(content).hexdigest()


def fetch_source_snapshot(url: str, *, transport: httpx.BaseTransport | None = None, timeout: float = 8.0) -> dict[str, Any]:
    """Fetch one explicitly requested public source and return a reviewable snapshot."""

    host = _public_host(url.strip())
    try:
        with httpx.Client(
            follow_redirects=False,
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": "AIContentWorkflowSourcePreview/1.0"},
        ) as client:
            with client.stream("GET", url) as response:
                if 300 <= response.status_code < 400:
                    raise SourceImportError("SOURCE_REDIRECT_REQUIRES_REVIEW", "source redirects require an explicit operator review")
                if response.status_code >= 400:
                    raise SourceImportError("SOURCE_FETCH_FAILED", f"source page returned HTTP {response.status_code}")
                content_length = response.headers.get("content-length")
                try:
                    content_length_value = int(content_length) if content_length is not None else None
                except ValueError as exc:
                    raise SourceImportError("SOURCE_FETCH_FAILED", "source response has an invalid content length") from exc
                if content_length_value is not None and content_length_value > MAX_SOURCE_BYTES:
                    raise SourceImportError("SOURCE_TOO_LARGE", "source response exceeds the 1.5 MB snapshot limit")
                chunks: list[bytes] = []
                total = 0
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > MAX_SOURCE_BYTES:
                        raise SourceImportError("SOURCE_TOO_LARGE", "source response exceeds the 1.5 MB snapshot limit")
                    chunks.append(chunk)
                content = b"".join(chunks)
    except httpx.HTTPError as exc:
        raise SourceImportError("SOURCE_FETCH_FAILED", "source page could not be fetched") from exc
    content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type not in _ALLOWED_CONTENT_TYPES:
        raise SourceImportError("SOURCE_CONTENT_TYPE_UNSUPPORTED", "source must be HTML, plain text, or JSON")
    title, excerpt, content_hash = _readable_text(content, content_type)
    return {
        "kind": "operator_imported_source",
        "url": url,
        "host": host,
        "title": title or host,
        "excerpt": excerpt,
        "content_hash": content_hash,
        "content_type": content_type,
        "rights_status": "review_required",
        "rights_basis": "待人工确认：自有、已授权、公共领域或合理引用范围",
        "retrieval": "operator_initiated_snapshot",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }


__all__ = ["MAX_EXCERPT_CHARS", "MAX_SOURCE_BYTES", "SourceImportError", "fetch_source_snapshot"]
