"""Versioned, tenant-scoped AgentDefinition registry."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Mapping
from uuid import UUID, uuid4

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from referencing import Registry
from referencing.exceptions import Unresolvable


_DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"


def _canonical_schema(schema: Mapping[str, Any]) -> tuple[dict[str, Any], str]:
    try:
        encoded = json.dumps(schema, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        snapshot = json.loads(encoded)
    except (TypeError, ValueError) as exc:
        raise AgentError("AGENT_SCHEMA_INVALID", "schema must be finite JSON") from exc
    if not isinstance(snapshot, dict) or snapshot.get("$schema") != _DRAFT_2020_12:
        raise AgentError("AGENT_SCHEMA_INVALID", "schema must declare Draft 2020-12")
    try:
        Draft202012Validator.check_schema(snapshot)
    except Exception as exc:
        raise AgentError("AGENT_SCHEMA_INVALID", "schema is invalid") from exc

    def check_local_refs(value: Any) -> None:
        if isinstance(value, dict):
            for key in ("$ref", "$dynamicRef", "$recursiveRef"):
                ref = value.get(key)
                if ref is not None and (not isinstance(ref, str) or not ref.startswith("#")):
                    raise AgentError("AGENT_SCHEMA_INVALID", "schema references must resolve within the local document")
            for item in value.values():
                check_local_refs(item)
        elif isinstance(value, list):
            for item in value:
                check_local_refs(item)

    check_local_refs(snapshot)
    digest = sha256(encoded.encode("utf-8")).hexdigest()
    return snapshot, digest


class AgentError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class AgentDefinition:
    id: UUID
    org_id: UUID
    key: str
    version: int
    input_schema_ref: str
    input_schema_hash: str
    output_schema_ref: str
    output_schema_hash: str
    tool_allowlist: tuple[str, ...]
    permissions: tuple[str, ...]
    cost_limit_cents: int
    timeout_ms: int
    human_escalation_conditions: tuple[str, ...]
    status: str

    def as_contract(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "org_id": str(self.org_id),
            "key": self.key,
            "version": self.version,
            "input_schema_ref": self.input_schema_ref,
            "input_schema_hash": self.input_schema_hash,
            "output_schema_ref": self.output_schema_ref,
            "output_schema_hash": self.output_schema_hash,
            "tool_allowlist": list(self.tool_allowlist),
            "permissions": list(self.permissions),
            "cost_limit_cents": self.cost_limit_cents,
            "timeout_ms": self.timeout_ms,
            "human_escalation_conditions": list(self.human_escalation_conditions),
            "status": self.status,
        }


class AgentRegistry:
    def __init__(self, schemas: Mapping[str, dict[str, Any]] | None = None) -> None:
        self._schemas: dict[str, dict[str, Any]] = {}
        self._schema_hashes: dict[str, str] = {}
        self._validators: dict[str, Draft202012Validator] = {}
        self.definitions: dict[tuple[UUID, str, int], AgentDefinition] = {}
        for ref, schema in (schemas or {}).items():
            self.register_schema(ref, schema)

    @property
    def schemas(self) -> dict[str, dict[str, Any]]:
        """Return a detached view for model request construction."""
        return deepcopy(self._schemas)

    def register_schema(self, ref: str, schema: Mapping[str, Any]) -> str:
        if not isinstance(ref, str) or not ref.strip() or not isinstance(schema, Mapping):
            raise AgentError("AGENT_SCHEMA_INVALID", "schema reference and object are required")
        snapshot, digest = _canonical_schema(schema)
        prior = self._schema_hashes.get(ref)
        if prior is not None:
            if prior != digest:
                raise AgentError("AGENT_SCHEMA_CONFLICT", "schema reference is immutable")
            return prior
        self._schemas[ref] = snapshot
        self._schema_hashes[ref] = digest
        self._validators[ref] = Draft202012Validator(
            snapshot, format_checker=FormatChecker(), registry=Registry()
        )
        return digest

    def register(
        self,
        *,
        org_id: UUID,
        key: str,
        input_schema_ref: str,
        output_schema_ref: str,
        tool_allowlist: list[str],
        permissions: list[str],
        cost_limit_cents: int,
        timeout_ms: int,
        human_escalation_conditions: list[str],
        version: int | None = None,
        status: str = "active",
    ) -> AgentDefinition:
        if not key.strip() or cost_limit_cents < 0 or timeout_ms <= 0:
            raise AgentError("AGENT_DEFINITION_INVALID", "key, cost and timeout are required")
        if input_schema_ref not in self._validators or output_schema_ref not in self._validators:
            raise AgentError("AGENT_SCHEMA_NOT_FOUND", "input/output schema reference is unknown")
        next_version = max((item.version for item in self.definitions.values() if item.org_id == org_id and item.key == key), default=0) + 1
        actual_version = version or next_version
        if actual_version != next_version:
            raise AgentError("AGENT_VERSION_CONFLICT", "version must increment from the current definition")
        definition = AgentDefinition(
            id=uuid4(), org_id=org_id, key=key, version=actual_version,
            input_schema_ref=input_schema_ref, input_schema_hash=self._schema_hashes[input_schema_ref],
            output_schema_ref=output_schema_ref, output_schema_hash=self._schema_hashes[output_schema_ref],
            tool_allowlist=tuple(sorted(set(tool_allowlist))), permissions=tuple(sorted(set(permissions))),
            cost_limit_cents=cost_limit_cents, timeout_ms=timeout_ms,
            human_escalation_conditions=tuple(sorted(set(human_escalation_conditions))), status=status,
        )
        self.definitions[(org_id, key, actual_version)] = definition
        return definition

    def get(self, *, org_id: UUID, key: str, version: int | None = None) -> AgentDefinition:
        candidates = [item for item in self.definitions.values() if item.org_id == org_id and item.key == key]
        if not candidates:
            raise AgentError("AGENT_NOT_FOUND", "agent definition not found")
        if version is None:
            return max(candidates, key=lambda item: item.version)
        definition = self.definitions.get((org_id, key, version))
        if definition is None:
            raise AgentError("AGENT_NOT_FOUND", "agent definition not found")
        return definition

    def validate_input(self, definition: AgentDefinition, payload: Any) -> Any:
        validator = self._pinned_validator(definition, "input")
        try:
            snapshot = deepcopy(payload)
            validator.validate(snapshot)
            return snapshot
        except (ValidationError, Unresolvable, TypeError, ValueError) as exc:
            raise AgentError("AGENT_INPUT_SCHEMA_INVALID", "input failed agent schema") from exc

    def validate_output(self, definition: AgentDefinition, payload: Any) -> Any:
        validator = self._pinned_validator(definition, "output")
        try:
            snapshot = deepcopy(payload)
            validator.validate(snapshot)
            return snapshot
        except (ValidationError, Unresolvable, TypeError, ValueError) as exc:
            raise AgentError("AGENT_OUTPUT_SCHEMA_INVALID", "output failed agent schema") from exc

    def _pinned_validator(self, definition: AgentDefinition, direction: str) -> Draft202012Validator:
        ref = getattr(definition, f"{direction}_schema_ref")
        digest = getattr(definition, f"{direction}_schema_hash")
        validator = self._validators.get(ref)
        if validator is None or self._schema_hashes.get(ref) != digest:
            raise AgentError("AGENT_SCHEMA_PIN_MISMATCH", "agent schema pin does not match the registered contract")
        return validator
