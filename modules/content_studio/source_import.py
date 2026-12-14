"""Operator-initiated, rights-aware source snapshotting.

The content studio does not crawl pages in the background.  An operator can
explicitly request a small public HTML/text snapshot, which is stripped to
readable text and returned as material for a separately reviewed rewrite.  URL
validation rejects localhost and private-network targets to keep this helper
from becoming an SSRF proxy.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx

from packages.source_fetch.public_fetch import (
    MAX_EXCERPT_CHARS,
    MAX_SOURCE_BYTES,
    PublicFetchError,
    readable_text as _shared_readable_text,
    validate_public_url,
)


class SourceImportError(ValueError):
    """Stable errors exposed by the explicit source snapshot endpoint."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


_ALLOWED_CONTENT_TYPES = {"text/html", "application/xhtml+xml", "text/plain", "application/json"}


def _public_host(url: str) -> str:
    try:
        return validate_public_url(url)
    except PublicFetchError as exc:
        raise SourceImportError(exc.code, str(exc)) from exc


def _readable_text(content: bytes, content_type: str) -> tuple[str, str, str]:
    try:
        return _shared_readable_text(content, content_type)
    except PublicFetchError as exc:
        raise SourceImportError(exc.code, str(exc)) from exc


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
