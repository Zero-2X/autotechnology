"""Small, optional model bridge used by the local web console.

The bridge reads configuration only from the server process environment. It
never returns or logs the API key. Callers decide whether an unconfigured
workspace may use a clearly marked local template; a configured provider
failure is surfaced so a weak draft cannot be mistaken for model output.
"""
from __future__ import annotations

import os
from typing import Any, Mapping
from uuid import uuid4

from integrations.langchain.model import ModelError
from integrations.langchain.responses import ResponsesProvider


def model_config() -> dict[str, Any]:
    raw_provider = os.getenv("MODEL_PROVIDER", "").strip()
    key_present = bool(os.getenv("OPENAI_API_KEY", "").strip())
    provider = raw_provider
    base_url = os.getenv("MODEL_BASE_URL", "").strip() or {
        "openai": "https://api.openai.com/v1",
        "zpproxy": "https://webaiproxy.top/v1",
    }.get(provider, "")
    model = (os.getenv("MODEL_ID") or os.getenv("OPENAI_MODEL") or
             os.getenv("MODEL_CONTENT_ID") or "gpt-5.6-sol").strip()
    enabled = provider in {"zpproxy", "openai"} and key_present and bool(model)
    return {
        "provider": provider or "未配置",
        "base_url": base_url,
        "model": model,
        "configured": enabled,
        "key_present": key_present,
    }


def generate_structured(*, messages: list[Mapping[str, str]], schema: dict[str, Any],
                        purpose: str, tools: list[dict[str, Any]] | None = None,
                        timeout: float | None = None) -> dict[str, Any]:
    """Call the configured Responses endpoint and return the parsed object."""
    config = model_config()
    if not config["configured"]:
        raise ModelError("MODEL_NOT_CONFIGURED", "model provider is not configured")
    provider = ResponsesProvider(
        base_url=config["base_url"],
        api_key=os.environ["OPENAI_API_KEY"],
        # Real generation requests through the configured proxy can take close
        # to a minute even when the short connectivity probe is fast.  Web
        # search calls can take several minutes on a slow provider.
        timeout=float(timeout) if timeout is not None else float(os.getenv("MODEL_TIMEOUT_SECONDS", "60")),
    )
    if tools:
        result = provider(messages=messages, model=config["model"], response_schema=schema, tools=tools)
    else:
        result = provider(messages=messages, model=config["model"], response_schema=schema)
    output = result.get("output")
    if not isinstance(output, dict):
        raise ModelError("MODEL_RESPONSE_INVALID", "model output must be an object")
    return {
        **output,
        "source": "model",
        "model_used": True,
        "provider": config["provider"],
        "model": config["model"],
        "purpose": purpose,
        "request_id": str(uuid4()),
        "input_tokens": result.get("input_tokens", 0),
        "output_tokens": result.get("output_tokens", 0),
        "reported_usage": result.get("reported_usage", {}),
    }


__all__ = ["generate_structured", "model_config"]
