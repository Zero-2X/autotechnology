"""Application-supplied reply generation and untrusted-input Ports."""
from typing import Any, Mapping, Protocol, Sequence


class ReplyModel(Protocol):
    def __call__(self, *, messages: list[dict[str, str]], schema: dict, purpose: str) -> dict: ...


class PromptInputGateway(Protocol):
    def ingest(self, *, source_type: str, source_ref: str, content: str) -> Any: ...
    def prompt_data(self, *, evidence: Sequence[Any], request_data: Mapping[str, Any]) -> str: ...


class GatewayFactory(Protocol):
    def __call__(self, *, max_content_chars: int) -> PromptInputGateway: ...
