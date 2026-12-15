"""Hotspot model schemas must satisfy the provider's strict JSON Schema rules.

The Responses endpoint is called with ``strict: true``.  OpenAI rejects a strict
schema whose object lists a property in ``properties`` but omits its key from
``required``; the proxy surfaces that as HTTP 400 and the pipeline cannot pass
its first stage.  These tests walk every schema the hotspot module sends to a
model and assert that rule recursively.
"""

from modules.hotspot.panel import _PANEL_SCHEMA
from modules.hotspot.pipeline import _QUOTE_SCHEMA, _SEARCH_SCHEMA
from modules.hotspot.scoring import _judge_schema


def _assert_strict(node, path="root"):
    if not isinstance(node, dict):
        return
    if node.get("type") == "object":
        properties = node.get("properties") or {}
        required = node.get("required") or []
        missing = sorted(set(properties) - set(required))
        assert not missing, f"{path}: properties missing from required: {missing}"
        assert node.get("additionalProperties") is False, (
            f"{path}: strict object must set additionalProperties: false"
        )
        for key, child in properties.items():
            _assert_strict(child, f"{path}.{key}")
    if node.get("type") == "array" and "items" in node:
        _assert_strict(node["items"], f"{path}[]")


def test_search_schema_is_strict_compliant():
    _assert_strict(_SEARCH_SCHEMA, "search")


def test_quote_schema_is_strict_compliant():
    _assert_strict(_QUOTE_SCHEMA, "quotes")


def test_panel_schema_is_strict_compliant():
    _assert_strict(_PANEL_SCHEMA, "panel")


def test_judge_schemas_are_strict_compliant():
    from modules.hotspot.domain import HOTSPOT_DIMENSIONS, OUTPUT_DIMENSIONS

    _assert_strict(_judge_schema(HOTSPOT_DIMENSIONS), "hotspot_judge")
    _assert_strict(_judge_schema(OUTPUT_DIMENSIONS), "output_judge")


def test_draft_schema_is_strict_compliant():
    from apps.api.hotspot_draft import _DRAFT_SCHEMA

    _assert_strict(_DRAFT_SCHEMA, "draft")
