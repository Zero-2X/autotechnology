"""Callable Ports for local persistence and process observations. Owner: team/foundation."""
from pathlib import Path
from typing import Callable, Protocol


class JsonRecordWriter(Protocol):
    def __call__(self, path: Path, change: Callable[[dict], dict]) -> dict: ...


class ProcessProbe(Protocol):
    def __call__(self, record: dict) -> str: ...


class ProcessIdentityReader(Protocol):
    def __call__(self, pid: int | None = None) -> dict: ...
