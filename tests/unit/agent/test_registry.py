import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from modules.agent import AgentError, AgentRegistry


SCHEMAS = {
    "input/v1": {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "required": ["topic"], "properties": {"topic": {"type": "string"}, "topic_id": {"type": "string", "format": "uuid"}}},
    "output/v1": {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "required": ["answer"], "properties": {"answer": {"type": "string"}, "record_id": {"type": "string", "format": "uuid"}}},
}


def register(registry: AgentRegistry, org_id: object, **extra: object):
    values: dict[str, object] = {"org_id": org_id, "key": "writer", "input_schema_ref": "input/v1", "output_schema_ref": "output/v1", "tool_allowlist": ["model.generate"], "permissions": ["content:write"], "cost_limit_cents": 100, "timeout_ms": 1000, "human_escalation_conditions": ["low_confidence"]}
    values.update(extra)
    return registry.register(**values)  # type: ignore[arg-type]


def test_registry_versions_are_immutable_and_tenant_scoped() -> None:
    registry = AgentRegistry(SCHEMAS)
    org_id = uuid4()
    first = register(registry, org_id)
    second = register(registry, org_id)
    assert (first.version, second.version) == (1, 2)
    assert registry.get(org_id=org_id, key="writer").version == 2
    with pytest.raises(AgentError) as error:
        registry.get(org_id=uuid4(), key="writer")
    assert error.value.code == "AGENT_NOT_FOUND"


def test_schema_and_safety_constraints_are_enforced() -> None:
    registry = AgentRegistry(SCHEMAS)
    org_id = uuid4()
    definition = register(registry, org_id)
    registry.validate_input(definition, {"topic": "ok"})
    registry.validate_output(definition, {"answer": "ok"})
    with pytest.raises(AgentError) as error:
        registry.validate_input(definition, {"topic": 3})
    assert error.value.code == "AGENT_INPUT_SCHEMA_INVALID"
    with pytest.raises(AgentError) as error:
        register(registry, org_id, cost_limit_cents=-1)
    assert error.value.code == "AGENT_DEFINITION_INVALID"


def test_schema_hashes_pin_detached_draft_2020_12_contracts() -> None:
    schemas = deepcopy(SCHEMAS)
    registry = AgentRegistry(schemas)
    definition = register(registry, uuid4())
    original_hash = definition.input_schema_hash
    schemas["input/v1"]["properties"]["topic"]["type"] = "integer"
    returned = registry.schemas
    returned["input/v1"]["properties"]["topic"]["type"] = "integer"
    value = {"topic": "still accepted"}
    validated = registry.validate_input(definition, value)
    assert validated == value
    validated["topic"] = "detached"
    assert value == {"topic": "still accepted"}
    assert definition.input_schema_hash == original_hash
    assert definition.as_contract()["input_schema_hash"] == original_hash
    with pytest.raises(AgentError) as error:
        registry.validate_input(replace(definition, input_schema_hash="0" * 64), {"topic": "x"})
    assert error.value.code == "AGENT_SCHEMA_PIN_MISMATCH"


def test_format_checker_and_offline_schema_refs_fail_closed() -> None:
    registry = AgentRegistry(SCHEMAS)
    definition = register(registry, uuid4())
    with pytest.raises(AgentError) as error:
        registry.validate_input(definition, {"topic": "x", "topic_id": "not-a-uuid"})
    assert error.value.code == "AGENT_INPUT_SCHEMA_INVALID"
    external = deepcopy(SCHEMAS["input/v1"])
    external["properties"]["topic"] = {"$ref": "https://schemas.example/topic.json"}
    with pytest.raises(AgentError) as error:
        AgentRegistry({"input/v1": external})
    assert error.value.code == "AGENT_SCHEMA_INVALID"

    unresolved = deepcopy(SCHEMAS["input/v1"])
    unresolved["properties"]["topic"] = {"$ref": "#/$defs/missing"}
    offline = AgentRegistry({"input/v1": unresolved, "output/v1": SCHEMAS["output/v1"]})
    definition = register(offline, uuid4())
    with pytest.raises(AgentError) as error:
        offline.validate_input(definition, {"topic": "sensitive value"})
    assert error.value.code == "AGENT_INPUT_SCHEMA_INVALID"
    assert "sensitive value" not in str(error.value)


def test_invalid_schema_is_rejected_at_registry_creation() -> None:
    invalid = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "not-a-json-type"}
    with pytest.raises(AgentError) as error:
        AgentRegistry({"input/v1": invalid})
    assert error.value.code == "AGENT_SCHEMA_INVALID"


def test_register_schema_is_idempotent_but_ref_content_is_immutable() -> None:
    registry = AgentRegistry()
    digest = registry.register_schema("input/v1", SCHEMAS["input/v1"])
    assert registry.register_schema("input/v1", SCHEMAS["input/v1"]) == digest
    changed = deepcopy(SCHEMAS["input/v1"])
    changed["properties"]["topic"]["type"] = "integer"
    with pytest.raises(AgentError) as error:
        registry.register_schema("input/v1", changed)
    assert error.value.code == "AGENT_SCHEMA_CONFLICT"


def test_agent_definition_contract_requires_lowercase_schema_hashes() -> None:
    schema = json.loads((Path(__file__).resolve().parents[3] / "packages/contracts/jsonschema/agent-definition-v2.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    definition = register(AgentRegistry(SCHEMAS), uuid4())
    contract = definition.as_contract()
    validator.validate(contract)
    contract["input_schema_hash"] = "A" * 64
    assert not validator.is_valid(contract)


def test_unknown_schema_and_non_incrementing_version_are_rejected() -> None:
    registry = AgentRegistry(SCHEMAS)
    org_id = uuid4()
    with pytest.raises(AgentError) as error:
        register(registry, org_id, input_schema_ref="missing")
    assert error.value.code == "AGENT_SCHEMA_NOT_FOUND"
    register(registry, org_id)
    with pytest.raises(AgentError) as error:
        register(registry, org_id, version=1)
    assert error.value.code == "AGENT_VERSION_CONFLICT"
