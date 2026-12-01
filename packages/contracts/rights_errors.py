"""Public error contract. Owner: team/provenance. No service implementation."""

class RightsGuardError(ValueError):
    """Stable error code for authorization, reminder, and lineage operations."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
