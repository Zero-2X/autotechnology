"""AgentRunner that depends only on the ModelPort protocol."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import re
import time
from dataclasses import is_dataclass, replace
from typing import Any, Protocol
from uuid import UUID, uuid4

from modules.agent.registry import AgentDefinition, AgentError, AgentRegistry


class ModelPort(Protocol):
    def generate(self, request: Any) -> Any: ...


@dataclass(frozen=True)
class AgentAttempt:
    attempt_no: int
    budget_cents: int
    status: str
    cost_cents: int | None
    latency_ms: int | None
    charged_cents: int
    error_code: str | None = None

    def as_contract(self) -> dict[str, Any]:
        return {
            "attempt_no": self.attempt_no,
            "budget_cents": self.budget_cents,
            "status": self.status,
            "cost_cents": self.cost_cents,
            "latency_ms": self.latency_ms,
            "charged_cents": self.charged_cents,
            "error_code": self.error_code,
        }


@dataclass(frozen=True)
class AgentRun:
    id: UUID
    org_id: UUID
    agent_definition_id: UUID
    status: str
    input_hash: str
    output_hash: str | None
    created_at: str
    output: Any = None
    error_code: str | None = None
    attempts: tuple[AgentAttempt, ...] = ()
    budget_limit_cents: int = 0
    budget_charged_cents: int = 0
    reported_cost_cents: int = 0
    reported_latency_ms: int = 0

    def as_contract(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "org_id": str(self.org_id),
            "agent_definition_id": str(self.agent_definition_id),
            "status": self.status,
            "input_hash": self.input_hash,
            "output_hash": self.output_hash,
            "created_at": self.created_at,
            "attempt_count": len(self.attempts),
            "budget_limit_cents": self.budget_limit_cents,
            "budget_charged_cents": self.budget_charged_cents,
            "reported_cost_cents": self.reported_cost_cents,
            "reported_latency_ms": self.reported_latency_ms,
            "attempts": [item.as_contract() for item in self.attempts],
        }


class AgentRunner:
    MAX_ATTEMPTS = 3
    RETRYABLE_ERRORS = frozenset({"MODEL_TIMEOUT", "PROVIDER_UNAVAILABLE"})

    def __init__(self, registry: AgentRegistry, *, max_attempts: int = 1,
                 retry_backoff_ms: int = 100, sleeper: Any = time.sleep) -> None:
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= self.MAX_ATTEMPTS:
            raise AgentError("AGENT_RETRY_POLICY_INVALID", "max_attempts must be between 1 and 3")
        if isinstance(retry_backoff_ms, bool) or not isinstance(retry_backoff_ms, int) or not 0 <= retry_backoff_ms <= 1000:
            raise AgentError("AGENT_RETRY_POLICY_INVALID", "retry_backoff_ms must be between 0 and 1000")
        self.registry = registry
        self.max_attempts = max_attempts
        self.retry_backoff_ms = retry_backoff_ms
        self.sleeper = sleeper
        self.runs: dict[UUID, AgentRun] = {}
        self.events: list[dict[str, Any]] = []

    def run(self, *, org_id: UUID, definition: AgentDefinition, input: Any, model_port: ModelPort, model_request: Any) -> AgentRun:
        if definition.org_id != org_id:
            raise AgentError("TENANT_SCOPE_VIOLATION", "agent definition does not belong to organization")
        validated_input = self.registry.validate_input(definition, input)
        requested_tools = validated_input.get("tool_calls", []) if isinstance(validated_input, dict) else []
        denied = [tool for tool in requested_tools if tool not in definition.tool_allowlist]
        if denied:
            raise AgentError("AGENT_TOOL_NOT_ALLOWED", "tool is not in the agent allowlist")
        input_hash = sha256(json.dumps(validated_input, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        run_id = uuid4()
        request_budget, request_timeout = self._validate_request_limits(
            org_id=org_id, definition=definition, model_request=model_request,
        )
        if self.max_attempts > 1 and not is_dataclass(model_request):
            raise AgentError("AGENT_MODEL_REQUEST_INVALID", "retryable model requests must be dataclasses")
        attempts: list[AgentAttempt] = []
        remaining_budget = request_budget
        reported_cost = 0
        reported_latency = 0
        response: Any = None
        try:
            for attempt_no in range(1, self.max_attempts + 1):
                attempts_left = self.max_attempts - attempt_no + 1
                attempt_budget = math.ceil(remaining_budget / attempts_left) if attempts_left else 0
                attempt_request = replace(model_request, budget_cents=attempt_budget) if self.max_attempts > 1 else model_request
                self.events.append({
                    "type": "agent.model_attempt.started",
                    "run_id": str(run_id),
                    "org_id": str(org_id),
                    "agent_definition_id": str(definition.id),
                    "attempt_no": attempt_no,
                    "budget_cents": attempt_budget,
                    "trace_id": self._safe_trace_id(model_request),
                })
                try:
                    response = model_port.generate(attempt_request)
                except Exception as exc:
                    error_code = self._error_code(exc)
                    actual_cost = self._optional_nonnegative_int(getattr(exc, "cost_cents", None))
                    latency = self._optional_nonnegative_int(getattr(exc, "latency_ms", None))
                    charged = actual_cost if actual_cost is not None else attempt_budget
                    attempts.append(AgentAttempt(attempt_no, attempt_budget, "failed", actual_cost, latency, charged, error_code))
                    reported_cost += actual_cost or 0
                    reported_latency += latency or 0
                    remaining_budget = max(0, remaining_budget - charged)
                    self._attempt_event(run_id, org_id, definition, attempt_no, attempt_budget, "failed", actual_cost, latency, charged, error_code, model_request)
                    if error_code in self.RETRYABLE_ERRORS and attempt_no < self.max_attempts and charged <= attempt_budget and remaining_budget > 0:
                        delay_ms = min(self.retry_backoff_ms * (2 ** (attempt_no - 1)), 1000)
                        if delay_ms:
                            self.sleeper(delay_ms / 1000)
                        continue
                    raise AgentError(error_code, "model provider call failed") from exc

                try:
                    actual_cost, latency = self._validate_response_metrics(
                        response, budget_cents=attempt_budget, timeout_ms=request_timeout,
                    )
                except AgentError as exc:
                    reported_cost_value = self._optional_nonnegative_int(getattr(response, "cost_cents", None))
                    latency_value = self._optional_nonnegative_int(getattr(response, "latency_ms", None))
                    charged = reported_cost_value if reported_cost_value is not None else attempt_budget
                    attempts.append(AgentAttempt(attempt_no, attempt_budget, "failed", reported_cost_value, latency_value, charged, exc.code))
                    reported_cost += reported_cost_value or 0
                    reported_latency += latency_value or 0
                    self._attempt_event(run_id, org_id, definition, attempt_no, attempt_budget, "failed", reported_cost_value, latency_value, charged, exc.code, model_request)
                    raise
                attempts.append(AgentAttempt(attempt_no, attempt_budget, "succeeded", actual_cost, latency, actual_cost))
                reported_cost += actual_cost
                reported_latency += latency
                remaining_budget = max(0, remaining_budget - actual_cost)
                self._attempt_event(run_id, org_id, definition, attempt_no, attempt_budget, "succeeded", actual_cost, latency, actual_cost, None, model_request)
                break

            output = self.registry.validate_output(definition, response.output)
            output_hash = sha256(json.dumps(output, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            needs_review = isinstance(output, dict) and (output.get("needs_review") is True or output.get("confidence", 1) < 0.5)
            status = "needs_review" if needs_review else "succeeded"
            record = self._record_run(
                run_id, org_id, definition, status, input_hash, output_hash, output,
                attempts, request_budget, reported_cost, reported_latency,
            )
            self.runs[run_id] = record
            self.events.append({"type": "agent.run.completed", "run_id": str(run_id), "org_id": str(org_id), "status": status, "trace_id": self._safe_trace_id(model_request), "attempt_count": len(attempts), "budget_limit_cents": request_budget, "budget_charged_cents": record.budget_charged_cents, "reported_cost_cents": reported_cost, "reported_latency_ms": reported_latency})
            return record
        except AgentError as exc:
            record = self._record_run(
                run_id, org_id, definition, "failed", input_hash, None, None,
                attempts, request_budget, reported_cost, reported_latency, error_code=exc.code,
            )
            self.runs[run_id] = record
            self.events.append({"type": "agent.run.failed", "run_id": str(run_id), "org_id": str(org_id), "error_code": exc.code, "attempt_count": len(attempts), "budget_limit_cents": request_budget, "budget_charged_cents": record.budget_charged_cents, "reported_cost_cents": reported_cost, "reported_latency_ms": reported_latency})
            raise
        except ValueError as exc:
            error_code = self._error_code(exc)
            record = self._record_run(
                run_id, org_id, definition, "failed", input_hash, None, None,
                attempts, request_budget, reported_cost, reported_latency, error_code=error_code,
            )
            self.runs[run_id] = record
            self.events.append({"type": "agent.run.failed", "run_id": str(run_id), "org_id": str(org_id), "error_code": error_code, "attempt_count": len(attempts), "budget_limit_cents": request_budget, "budget_charged_cents": record.budget_charged_cents, "reported_cost_cents": reported_cost, "reported_latency_ms": reported_latency})
            raise

    def _validate_request_limits(self, *, org_id: UUID, definition: AgentDefinition, model_request: Any) -> tuple[int, int]:
        budget = getattr(model_request, "budget_cents", None)
        timeout = getattr(model_request, "timeout_ms", None)
        if isinstance(budget, bool) or not isinstance(budget, int) or budget < 0 or budget > definition.cost_limit_cents:
            raise AgentError("AGENT_COST_LIMIT_EXCEEDED", "model request budget exceeds the agent definition")
        if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0 or timeout > definition.timeout_ms:
            raise AgentError("AGENT_TIMEOUT_LIMIT_EXCEEDED", "model request timeout exceeds the agent definition")
        request_org = getattr(model_request, "org_id", None)
        if request_org is not None and str(request_org) != str(org_id):
            raise AgentError("TENANT_SCOPE_VIOLATION", "model request does not belong to organization")
        return budget, timeout

    @staticmethod
    def _optional_nonnegative_int(value: Any) -> int | None:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return None
        return value

    def _validate_response_metrics(self, response: Any, *, budget_cents: int, timeout_ms: int) -> tuple[int, int]:
        cost = getattr(response, "cost_cents", None)
        latency = getattr(response, "latency_ms", None)
        if isinstance(cost, bool) or not isinstance(cost, int) or cost < 0:
            raise AgentError("MODEL_COST_INVALID", "provider returned an invalid cost")
        if cost > budget_cents:
            raise AgentError("MODEL_COST_LIMIT_EXCEEDED", "provider cost exceeds the attempt budget")
        if isinstance(latency, bool) or not isinstance(latency, int) or latency < 0:
            raise AgentError("MODEL_LATENCY_INVALID", "provider returned an invalid latency")
        if latency > timeout_ms:
            raise AgentError("MODEL_TIMEOUT", "provider exceeded the requested timeout")
        return cost, latency

    @staticmethod
    def _safe_trace_id(model_request: Any) -> str | None:
        value = getattr(model_request, "trace_id", None)
        return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", value) else None

    @staticmethod
    def _error_code(exc: Exception) -> str:
        code = getattr(exc, "code", None)
        if isinstance(code, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", code):
            return code
        if isinstance(exc, TimeoutError):
            return "MODEL_TIMEOUT"
        if isinstance(exc, ConnectionError):
            return "PROVIDER_UNAVAILABLE"
        return "MODEL_PROVIDER_ERROR"

    def _attempt_event(self, run_id: UUID, org_id: UUID, definition: AgentDefinition,
                       attempt_no: int, budget_cents: int, status: str,
                       cost_cents: int | None, latency_ms: int | None,
                       charged_cents: int, error_code: str | None, model_request: Any) -> None:
        self.events.append({
            "type": "agent.model_attempt.completed",
            "run_id": str(run_id),
            "org_id": str(org_id),
            "agent_definition_id": str(definition.id),
            "attempt_no": attempt_no,
            "budget_cents": budget_cents,
            "status": status,
            "cost_cents": cost_cents,
            "latency_ms": latency_ms,
            "charged_cents": charged_cents,
            "error_code": error_code,
            "trace_id": self._safe_trace_id(model_request),
        })

    @staticmethod
    def _record_run(run_id: UUID, org_id: UUID, definition: AgentDefinition, status: str,
                    input_hash: str, output_hash: str | None, output: Any,
                    attempts: list[AgentAttempt], budget_limit: int,
                    reported_cost: int, reported_latency: int,
                    error_code: str | None = None) -> AgentRun:
        return AgentRun(
            run_id, org_id, definition.id, status, input_hash, output_hash,
            datetime.now(timezone.utc).isoformat(), output=output,
            error_code=error_code, attempts=tuple(attempts),
            budget_limit_cents=budget_limit,
            budget_charged_cents=sum(item.charged_cents for item in attempts),
            reported_cost_cents=reported_cost,
            reported_latency_ms=reported_latency,
        )
