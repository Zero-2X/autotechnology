"""Injected boundaries so the hotspot module never imports other modules.

The composition root (`apps/api/main.py`) supplies concrete implementations
built from `modules.content_studio` and `adapters.platform_browser`.  Keeping
them as Protocols here preserves the architecture guard's same-module rule.
"""

from __future__ import annotations

from typing import Any, Mapping, Protocol, Sequence


class FetchPort(Protocol):
    def __call__(self, url: str) -> Mapping[str, Any]: ...


class PanelModelPort(Protocol):
    def __call__(self, *, seat: Mapping[str, Any],
                 prompt_messages: Sequence[Mapping[str, str]],
                 response_schema: Mapping[str, Any]) -> Mapping[str, Any]: ...


class JudgeModelPort(Protocol):
    def __call__(self, *, judge: Mapping[str, Any],
                 prompt_messages: Sequence[Mapping[str, str]],
                 response_schema: Mapping[str, Any]) -> Mapping[str, Any]: ...


class DraftPort(Protocol):
    def __call__(self, *, hotspot: Mapping[str, Any], panel: Mapping[str, Any],
                 evidence: Sequence[Mapping[str, Any]],
                 platforms: Sequence[str]) -> Mapping[str, Any]: ...


__all__ = ["DraftPort", "FetchPort", "JudgeModelPort", "PanelModelPort"]
