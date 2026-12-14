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
    fetch_public_snapshot,
    readable_text as _shared_readable_text,
    validate_public_url,
)

_SOURCE_PREVIEW_USER_AGENT = "AIContentWorkflowSourcePreview/1.0"


class SourceImportError(ValueError):
    """Stable errors exposed by the explicit source snapshot endpoint."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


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

    try:
        snapshot = fetch_public_snapshot(
            url,
            transport=transport,
            timeout=timeout,
            user_agent=_SOURCE_PREVIEW_USER_AGENT,
        )
    except PublicFetchError as exc:
        raise SourceImportError(exc.code, str(exc)) from exc
    host = snapshot["host"]
    return {
        "kind": "operator_imported_source",
        "url": snapshot["url"],
        "host": host,
        "title": snapshot["title"] or host,
        "excerpt": snapshot["excerpt"],
        "content_hash": snapshot["content_hash"],
        "content_type": snapshot["content_type"],
        "rights_status": "review_required",
        "rights_basis": "待人工确认：自有、已授权、公共领域或合理引用范围",
        "retrieval": "operator_initiated_snapshot",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }


__all__ = ["MAX_EXCERPT_CHARS", "MAX_SOURCE_BYTES", "SourceImportError", "fetch_source_snapshot"]
