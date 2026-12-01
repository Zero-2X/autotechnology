"""Public error contract. Owner: team/knowledge. No service implementation."""

class KnowledgeError(ValueError):
    """Stable, serializable error code for knowledge commands."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
