"""Public source validation contract. Owner: team/provenance/content-studio. No I/O."""

class RightsError(ValueError):
    """Stable error code for rights commands and projections."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
