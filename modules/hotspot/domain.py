"""Closed value sets and small helpers shared by the hotspot services."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Any
from uuid import UUID

from .errors import HotspotError


CATEGORIES = frozenset({"new_model", "agent_capability", "landing", "other"})
CANDIDATE_STATUSES = frozenset({
    "detected", "verified", "unverified_source", "rejected", "promoted",
})
EVIDENCE_SOURCE_TYPES = frozenset({
    "official_blog", "paper", "interview", "social", "talk", "other",
})
HOTSPOT_DIMENSIONS = ("novelty", "impact", "verifiability", "timing_window")
OUTPUT_DIMENSIONS = ("accuracy", "depth", "readability", "expert_citation_density", "hook_strength")
SCORING_VERSIONS = {"hotspot": "hotspot-score-v1", "output": "output-score-v1"}
PANEL_DISCLOSURE = "ai_panel_not_human_experts"
PANEL_GATE_STATUSES = frozenset({"verified", "promoted"})


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def hash_json(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode("utf-8")).hexdigest()


def text(value: object, name: str, limit: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise HotspotError(
            "INVALID_HOTSPOT_COMMAND",
            f"{name} must be nonempty and at most {limit} characters",
        )
    return value.strip()


def optional_text(value: object, name: str, limit: int = 512) -> str | None:
    if value is None or value == "":
        return None
    return text(value, name, limit)


def uuid_text(value: object, name: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise HotspotError("INVALID_HOTSPOT_COMMAND", f"{name} must be a UUID") from exc


def category(value: object) -> str:
    if not isinstance(value, str) or value not in CATEGORIES:
        raise HotspotError("INVALID_CATEGORY", f"category must be one of {sorted(CATEGORIES)}")
    return value


def timestamp(value: object, name: str, *, optional: bool = False) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if optional:
            return None
        raise HotspotError("INVALID_TIMESTAMP", f"{name} must be a UTC timestamp")
    if not isinstance(value, str):
        raise HotspotError("INVALID_TIMESTAMP", f"{name} must be a UTC timestamp")
    raw = value.strip()
    # Calendar dates (``2026-12-14``) are accepted as UTC midnight: models
    # routinely return a date for an event_date/published_at field, and a bare
    # date has no timezone ambiguity.
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        try:
            date_only = datetime.strptime(raw, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            date_only = None
        if date_only is not None:
            return date_only.isoformat(timespec="microseconds").replace("+00:00", "Z")
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HotspotError("INVALID_TIMESTAMP", f"{name} must be a UTC timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise HotspotError("INVALID_TIMESTAMP", f"{name} must use UTC")
    return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
