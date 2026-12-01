"""Model-call failure contract. Owner: team/model-gateway. No provider implementation."""

class ModelError(RuntimeError):
    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message); self.code = code; self.retryable = retryable
