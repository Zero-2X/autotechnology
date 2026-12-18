"""Public-URL fetch with an SSRF guard, shared by calling domain modules."""

from .public_fetch import (
    MAX_EXCERPT_CHARS,
    MAX_SOURCE_BYTES,
    PublicFetchError,
    fetch_public_snapshot,
    readable_text,
    validate_public_url,
)

__all__ = [
    "MAX_EXCERPT_CHARS",
    "MAX_SOURCE_BYTES",
    "PublicFetchError",
    "fetch_public_snapshot",
    "readable_text",
    "validate_public_url",
]
