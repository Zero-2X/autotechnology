import json

import httpx
import pytest

from integrations.langchain.responses import ResponsesProvider, zpproxy_adapter
from integrations.langchain.model import ModelError


def completed(text='draft'):
    return {'status': 'completed', 'output': [{'type': 'reasoning'},
            {'type': 'message', 'content': [{'type': 'output_text', 'text': text}]}],
            'usage': {'input_tokens': 12, 'output_tokens': 5}}


def test_proxy_payload_parsing_and_deduplication(monkeypatch):
    calls = []
    def handle(request):
        calls.append(request)
        assert str(request.url) == 'https://webaiproxy.top/v1/responses'
        assert request.headers['authorization'] == 'Bearer test-secret'
        payload = json.loads(request.content)
        assert payload['store'] is False and payload['stream'] is False
        assert payload['model'] == 'test-model'
        return httpx.Response(200, json=completed())
    monkeypatch.setenv('MODEL_PROVIDER', 'zpproxy')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-secret')
    adapter = zpproxy_adapter(transport=httpx.MockTransport(handle))
    args = dict(messages=[{'role': 'user', 'content': 'test'}], model='test-model',
                trace_id='trace', idempotency_key='once')
    first = adapter.generate(**args)
    assert adapter.generate(**args) is first
    assert first.output == 'draft' and first.input_tokens == 12 and len(calls) == 1


def test_explicit_provider_transport_ignores_ambient_proxy(monkeypatch):
    captured = {}

    def handle(request):
        captured.update({"url": str(request.url), "headers": dict(request.headers)})
        return httpx.Response(200, json=completed('{"ok":true}'))

    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    provider = ResponsesProvider(
        base_url="https://proxy.example/v1",
        api_key="test-secret",
        transport=httpx.MockTransport(handle),
    )
    result = provider(
        messages=[{"role": "user", "content": "test"}],
        model="test",
        response_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]},
    )
    assert result["output"] == {"ok": True}
    assert captured["url"] == "https://proxy.example/v1/responses"


@pytest.mark.parametrize('status', [302, 401, 429, 500])
def test_errors_do_not_expose_body_or_credentials(status):
    provider = ResponsesProvider(base_url='https://proxy.example/v1', api_key='test-secret',
        transport=httpx.MockTransport(lambda _: httpx.Response(status, text='test-secret')))
    with pytest.raises(ModelError) as exc:
        provider(messages=[], model='test')
    assert 'test-secret' not in str(exc.value)
    assert exc.value.retryable == (status in [429, 500])


@pytest.mark.parametrize('body', [{'status': 'incomplete'}, completed(''), completed('{"x":1}')])
def test_invalid_structured_results_are_rejected(body):
    provider = ResponsesProvider(base_url='https://proxy.example/v1', api_key='test-secret',
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body)))
    with pytest.raises(ModelError):
        provider(messages=[], model='test', response_schema={'type': 'object',
                 'properties': {'title': {'type': 'string'}}, 'required': ['title']})


def test_credential_destination_requires_explicit_selection(monkeypatch):
    monkeypatch.delenv('MODEL_PROVIDER', raising=False)
    with pytest.raises(ValueError, match='explicitly'):
        zpproxy_adapter()


def test_provider_timeout_has_a_safe_distinct_error_code():
    def timeout(request):
        raise httpx.ReadTimeout('private transport context',request=request)
    provider=ResponsesProvider(base_url='https://proxy.example/v1',api_key='test-secret',transport=httpx.MockTransport(timeout))
    with pytest.raises(ModelError) as error:provider(messages=[],model='test')
    assert error.value.code=='MODEL_TIMEOUT' and error.value.retryable
    assert 'private' not in str(error.value) and 'test-secret' not in str(error.value)


def test_tools_are_forwarded_to_the_provider_payload():
    captured = {}

    def handle(request):
        captured.update(json.loads(request.content))
        return httpx.Response(200, json=completed('{"ok":true}'))

    provider = ResponsesProvider(
        base_url="https://proxy.example/v1",
        api_key="test-secret",
        transport=httpx.MockTransport(handle),
    )
    provider(
        messages=[{"role": "user", "content": "test"}],
        model="test",
        response_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]},
        tools=[{"type": "web_search"}],
    )
    assert captured["tools"] == [{"type": "web_search"}]


def test_no_tools_key_when_tools_not_requested():
    captured = {}

    def handle(request):
        captured.update(json.loads(request.content))
        return httpx.Response(200, json=completed('{"ok":true}'))

    provider = ResponsesProvider(
        base_url="https://proxy.example/v1",
        api_key="test-secret",
        transport=httpx.MockTransport(handle),
    )
    provider(messages=[{"role": "user", "content": "test"}], model="test")
    assert "tools" not in captured


def test_multiple_message_items_pick_the_richest_schema_valid_text():
    def handle(request):
        return httpx.Response(200, json={
            'status': 'completed',
            'output': [
                {'type': 'reasoning'},
                {'type': 'message', 'content': [{'type': 'output_text', 'text': '{"ok":false}'}]},
                {'type': 'message', 'content': [{'type': 'output_text', 'text': '{"ok":true,"note":"full"}'}]},
            ],
            'usage': {'input_tokens': 1, 'output_tokens': 1},
        })

    provider = ResponsesProvider(
        base_url="https://proxy.example/v1",
        api_key="test-secret",
        transport=httpx.MockTransport(handle),
    )
    schema = {
        "type": "object", "additionalProperties": False, "required": ["ok", "note"],
        "properties": {"ok": {"type": "boolean"}, "note": {"type": "string"}},
    }
    result = provider(messages=[{"role": "user", "content": "x"}], model="test", response_schema=schema)
    assert result["output"] == {"ok": True, "note": "full"}


def test_multiple_message_items_with_no_valid_json_still_raise():
    def handle(request):
        return httpx.Response(200, json={
            'status': 'completed',
            'output': [
                {'type': 'message', 'content': [{'type': 'output_text', 'text': '{"wrong":1}'}]},
                {'type': 'message', 'content': [{'type': 'output_text', 'text': 'not json'}]},
            ],
            'usage': {},
        })

    provider = ResponsesProvider(
        base_url="https://proxy.example/v1",
        api_key="test-secret",
        transport=httpx.MockTransport(handle),
    )
    schema = {"type": "object", "required": ["ok"], "properties": {"ok": {"type": "boolean"}}}
    with pytest.raises(ModelError) as error:
        provider(messages=[{"role": "user", "content": "x"}], model="test", response_schema=schema)
    assert error.value.code == "MODEL_RESPONSE_INVALID"
