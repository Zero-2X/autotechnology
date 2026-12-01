"""Public source validation contract. Owner: team/provenance/content-studio. No I/O."""

class SourceLibraryError(ValueError):
    def __init__(self,code,message):
        super().__init__(message);self.code=code
