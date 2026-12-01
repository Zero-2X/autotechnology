from uuid import uuid4
from dataclasses import replace
import json

import pytest

from modules.agent import AgentError, AgentRegistry, AgentRunner
from modules.model_gateway import FakeModelProvider, ModelError, ModelRequest, ModelResponse


SCHEMAS = {
    "input/v1": {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "required": ["topic"], "properties": {"topic": {"type": "string"}, "topic_id": {"type": "string", "format": "uuid"}, "tool_calls": {"type": "array", "items": {"type": "string"}}}},
    "output/v1": {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "required": ["answer"], "properties": {"answer": {"type": "string"}, "record_id": {"type": "string", "format": "uuid"}, "confidence": {"type": "number"}}},
}


def setup():
    registry = AgentRegistry(SCHEMAS)
    org_id = uuid4()
    definition = registry.register(org_id=org_id, key="writer", input_schema_ref="input/v1", output_schema_ref="output/v1", tool_allowlist=["model.generate"], permissions=[], cost_limit_cents=10, timeout_ms=100, human_escalation_conditions=["low_confidence"])
    return registry, org_id, definition


def request() -> ModelRequest:
    return ModelRequest("fake", "prompt/v1", {"topic": "x"}, "output/v1", 100, 10, "trace")


def test_runner_validates_output_and_emits_completion() -> None:
    registry, org_id, definition = setup()
    provider = FakeModelProvider(fixtures={request().request_hash: {"answer": "ok", "confidence": 0.9}}, schema_registry={"output/v1": SCHEMAS["output/v1"]})
    run = AgentRunner(registry).run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider, model_request=request())
    assert run.status == "succeeded"


def test_runner_rejects_unauthorized_tool_and_bad_output() -> None:
    registry, org_id, definition = setup()
    runner = AgentRunner(registry)
    with pytest.raises(AgentError) as error:
        runner.run(org_id=org_id, definition=definition, input={"topic": "x", "tool_calls": ["filesystem.write"]}, model_port=FakeModelProvider(), model_request=request())
    assert error.value.code == "AGENT_TOOL_NOT_ALLOWED"
    bad_request = ModelRequest("fake", "prompt/v1", {"topic": "x"}, None, 100, 10, "trace")
    provider = FakeModelProvider(fixtures={bad_request.request_hash: {"wrong": True}})
    with pytest.raises(AgentError) as error:
        runner.run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider, model_request=bad_request)
    assert error.value.code == "AGENT_OUTPUT_SCHEMA_INVALID"


def test_runner_uses_format_checked_output_copy() -> None:
    registry, org_id, definition = setup()
    invalid_output = {"answer": "bad", "record_id": "not-a-uuid"}
    provider = FakeModelProvider(
        fixtures={request().request_hash: invalid_output}, schema_registry={"output/v1": SCHEMAS["output/v1"]}
    )
    with pytest.raises(AgentError) as error:
        AgentRunner(registry).run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider, model_request=request())
    assert error.value.code == "AGENT_OUTPUT_SCHEMA_INVALID"

    output = {"answer": "stable"}
    provider = FakeModelProvider(
        fixtures={request().request_hash: output}, schema_registry={"output/v1": SCHEMAS["output/v1"]}
    )
    run = AgentRunner(registry).run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider, model_request=request())
    output["answer"] = "changed after validation"
    assert run.output == {"answer": "stable"}


def test_runner_rejects_request_budget_timeout_and_tenant_before_provider() -> None:
    registry, org_id, definition = setup()
    provider = FakeModelProvider()
    runner = AgentRunner(registry)

    with pytest.raises(AgentError) as error:
        runner.run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider,
                   model_request=replace(request(), budget_cents=11))
    assert error.value.code == "AGENT_COST_LIMIT_EXCEEDED"
    assert provider.call_count == 0

    with pytest.raises(AgentError) as error:
        runner.run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider,
                   model_request=replace(request(), timeout_ms=101))
    assert error.value.code == "AGENT_TIMEOUT_LIMIT_EXCEEDED"
    assert provider.call_count == 0

    with pytest.raises(AgentError) as error:
        runner.run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider,
                   model_request=replace(request(), org_id=str(uuid4())))
    assert error.value.code == "TENANT_SCOPE_VIOLATION"
    assert provider.call_count == 0


def test_runner_retries_only_transient_errors_within_total_budget() -> None:
    registry, org_id, definition = setup()

    class TransientOnce:
        def __init__(self):
            self.budgets = []

        def generate(self, model_request):
            self.budgets.append(model_request.budget_cents)
            if len(self.budgets) == 1:
                raise ModelError("MODEL_TIMEOUT", "provider message must not be logged")
            return ModelResponse(
                {"answer": "safe"}, "fake", "fake-v1", {"input_tokens": 1, "output_tokens": 1},
                2, 3, "stop", model_request.request_hash,
            )

    provider = TransientOnce()
    delays = []
    runner = AgentRunner(registry, max_attempts=2, retry_backoff_ms=25, sleeper=delays.append)
    run = runner.run(org_id=org_id, definition=definition, input={"topic": "private topic"},
                     model_port=provider, model_request=request())

    assert provider.budgets == [5, 5]
    assert delays == [0.025]
    assert run.status == "succeeded"
    assert run.as_contract()["attempt_count"] == 2
    assert run.budget_charged_cents == 7  # unknown timeout is conservatively charged its allocation
    assert run.reported_cost_cents == 2
    assert run.reported_latency_ms == 3
    event_text = json.dumps(runner.events)
    assert "private topic" not in event_text
    assert "provider message must not be logged" not in event_text
    assert [event["type"] for event in runner.events if event["type"].endswith("completed")] == [
        "agent.model_attempt.completed", "agent.model_attempt.completed", "agent.run.completed",
    ]


def test_runner_default_does_not_retry_and_records_failed_attempt() -> None:
    registry, org_id, definition = setup()

    class AlwaysTimeout:
        call_count = 0

        def generate(self, model_request):
            self.call_count += 1
            raise ModelError("MODEL_TIMEOUT", "private provider error")

    provider = AlwaysTimeout()
    runner = AgentRunner(registry)
    with pytest.raises(AgentError) as error:
        runner.run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider,
                   model_request=request())
    assert error.value.code == "MODEL_TIMEOUT"
    assert provider.call_count == 1
    failed = next(iter(runner.runs.values()))
    assert failed.error_code == "MODEL_TIMEOUT"
    assert failed.budget_charged_cents == 10
    assert failed.attempts[0].budget_cents == 10
    assert failed.attempts[0].cost_cents is None


def test_runner_does_not_retry_nontransient_errors_or_invalid_provider_metrics() -> None:
    registry, org_id, definition = setup()

    class ErrorProvider:
        def __init__(self, error_code):
            self.error_code = error_code
            self.call_count = 0

        def generate(self, model_request):
            self.call_count += 1
            if self.error_code:
                raise ModelError(self.error_code, "private error")
            return ModelResponse({"answer": "x"}, "fake", "v1", {}, 11, 1, "stop", model_request.request_hash)

    runner = AgentRunner(registry, max_attempts=3, retry_backoff_ms=0)
    provider = ErrorProvider("MODEL_OUTPUT_SCHEMA_INVALID")
    with pytest.raises(AgentError):
        runner.run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider,
                   model_request=request())
    assert provider.call_count == 1

    over_budget = ErrorProvider(None)
    with pytest.raises(AgentError) as error:
        runner.run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=over_budget,
                   model_request=request())
    assert error.value.code == "MODEL_COST_LIMIT_EXCEEDED"
    assert over_budget.call_count == 1
    failed = list(runner.runs.values())[-1]
    assert failed.attempts[0].error_code == "MODEL_COST_LIMIT_EXCEEDED"
    assert failed.budget_charged_cents == 11


def test_runner_rejects_reported_latency_over_timeout_and_retry_policy_cap() -> None:
    registry, org_id, definition = setup()

    class LateProvider:
        def generate(self, model_request):
            return ModelResponse({"answer": "x"}, "fake", "v1", {}, 1, 101, "stop", model_request.request_hash)

    provider = LateProvider()
    runner = AgentRunner(registry, max_attempts=3, retry_backoff_ms=0)
    with pytest.raises(AgentError) as error:
        runner.run(org_id=org_id, definition=definition, input={"topic": "x"}, model_port=provider,
                   model_request=request())
    assert error.value.code == "MODEL_TIMEOUT"
    failed = next(iter(runner.runs.values()))
    assert failed.attempts[0].latency_ms == 101

    with pytest.raises(AgentError) as error:
        AgentRunner(registry, max_attempts=4)
    assert error.value.code == "AGENT_RETRY_POLICY_INVALID"
