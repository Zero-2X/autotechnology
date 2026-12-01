"""Public source validation contract. Owner: team/provenance/content-studio. No I/O."""

class SourceError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
