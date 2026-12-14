"""Stable, machine-readable hotspot errors."""

from __future__ import annotations


class HotspotError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
