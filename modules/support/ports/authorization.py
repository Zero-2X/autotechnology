"""Fresh, short-lived evidence access for the final browser-send gate."""
from pathlib import Path
from typing import ContextManager, Protocol


class CurrentCoreReader(Protocol):
    def get_verified_snapshot(self, *, org_id: str, core_id: str) -> dict: ...


class EvidenceContextFactory(Protocol):
    def __call__(self, database: Path) -> ContextManager[CurrentCoreReader]: ...
