"""Canonical finite source JSON. Owner: team/provenance."""
import json
from typing import Any
from .source_errors import SourceError

def canonical_source_json(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise SourceError("INVALID_SOURCE_CONTENT", "content must be finite JSON or bytes") from exc
