"""Thin graph nodes that call injected application ports only."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import inspect
import json
from typing import Any, Mapping, Protocol

from .errors import GraphError
from .human import HumanTaskService


class UseCasePort(Protocol):
    def __call__(self, **kwargs: Any) -> Mapping[str, Any]: ...


def _refs(value: Mapping[str, Any]) -> dict[str, str]:
    result = value.get("refs", value.get("result_refs", {}))
    if not isinstance(result, Mapping) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in result.items()):
        raise GraphError("NODE_OUTPUT_INVALID", "application port must return string references")
    return dict(result)


def _call_port_result(port: UseCasePort, *, state: Mapping[str, Any], operation: str,
                      context: Mapping[str, Any]) -> Mapping[str, Any]:
    state_copy, context_copy = deepcopy(dict(state)), deepcopy(dict(context))
    kwargs = {"state": state_copy, "operation": operation, "context": context_copy}
    try:
        signature = inspect.signature(port)
    except (TypeError, ValueError):
        result = port(**kwargs)
    else:
        try:
            signature.bind(**kwargs)
        except TypeError:
            result = port(state_copy)
        else:
            result = port(**kwargs)
    if not isinstance(result, Mapping):
        raise GraphError("NODE_OUTPUT_INVALID", f"{operation} port returned a non-object")
    return result


def _call_port(port: UseCasePort, *, state: Mapping[str, Any], operation: str, context: Mapping[str, Any]) -> dict[str, Any]:
    refs = _refs(_call_port_result(port, state=state, operation=operation, context=context))
    return {"artifact_refs": {**dict(state.get("artifact_refs", {})), **refs},
            "result_refs": {**dict(state.get("result_refs", {})), **refs}}


def topic_signal_to_brief(*, port: UseCasePort, state: Mapping[str, Any], context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return _call_port(port, state=state, operation="topic_signal_to_brief", context=context or {})


def source_rights_knowledge_canonical(*, port: UseCasePort, state: Mapping[str, Any], context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return _call_port(port, state=state, operation="source_rights_knowledge_canonical", context=context or {})


def variant_qa_geo(*, port: UseCasePort, state: Mapping[str, Any], context: Mapping[str, Any] | None = None,
                   human_tasks: HumanTaskService | None = None) -> dict[str, Any]:
    call_context = context or {}
    result = _call_port_result(port, state=state, operation="variant_qa_geo", context=call_context)
    refs = _refs(result)
    if human_tasks is not None and "qa_passed" not in result:
        raise GraphError("QUALITY_RESULT_MISSING", "quality port must return qa_passed when human handoff is enabled")
    if "qa_passed" in result:
        qa_passed = result["qa_passed"]
        if qa_passed is not True:
            if human_tasks is None:
                raise GraphError("HUMAN_HANDOFF_UNAVAILABLE", "quality gate requires an evidence or review task")
            if not refs:
                raise GraphError("QUALITY_CONTEXT_MISSING", "quality handoff requires a report or artifact reference")
            run_id, org_id = state.get("run_id"), state.get("org_id")
            if not run_id or not org_id:
                raise GraphError("TENANT_CONTEXT_INVALID", "quality handoff requires graph run and organization IDs")
            ref_hash = sha256(json.dumps(refs, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]
            task_refs = human_tasks.quality_handoff(
                org_id=str(org_id), run_id=str(run_id), qa_passed=qa_passed,
                input_refs=refs,
                idempotency_key=f"quality:{run_id}:{state.get('workflow_version', 1)}:{ref_hash}",
            )
            reviewed_state = dict(state)
            reviewed_state["result_refs"] = {**dict(state.get("result_refs", {})), **task_refs}
            reviewed_result = _call_port_result(port, state=reviewed_state,
                                                operation="variant_qa_geo", context=call_context)
            if reviewed_result.get("qa_passed") is not True:
                raise GraphError("QUALITY_REVIEW_STILL_BLOCKED", "new evidence or review result did not pass QA")
            refs = {**refs, **task_refs, **_refs(reviewed_result)}
    return {"artifact_refs": {**dict(state.get("artifact_refs", {})), **refs},
            "result_refs": {**dict(state.get("result_refs", {})), **refs}}


def approval_interrupt(*, port: UseCasePort, state: Mapping[str, Any], context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return _call_port(port, state=state, operation="approval", context=context or {})


def manual_export(*, port: UseCasePort, state: Mapping[str, Any], context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return _call_port(port, state=state, operation="manual_export", context=context or {})


def fake_official_adapter(*, port: UseCasePort, state: Mapping[str, Any], context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return _call_port(port, state=state, operation="fake_official_adapter", context=context or {})


__all__ = [
    "UseCasePort", "approval_interrupt", "fake_official_adapter", "manual_export",
    "source_rights_knowledge_canonical", "topic_signal_to_brief", "variant_qa_geo",
]
