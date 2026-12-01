from pathlib import Path

from fastapi.testclient import TestClient

from apps.api.main import create_app
from modules.operations import OperationsPolicyStore


def test_report_is_read_only_and_does_not_launch_browser(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('capability report must not launch a browser or publish')

    monkeypatch.setattr('apps.api.main.launch_platform_session', forbidden)
    monkeypatch.setattr('apps.api.main.dispatch_publish_package', forbidden)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', tmp_path / 'must-not-read.json')
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(tmp_path / 'policy.json')))
    before = list(tmp_path.iterdir())
    one = client.get('/internal/operations/capabilities')
    two = client.get('/internal/operations/capabilities')
    assert one.status_code == 200
    assert one.json()['data'] == two.json()['data']
    assert one.json()['data']['live_probe_performed'] is False
    assert list(tmp_path.iterdir()) == before
    assert 'access_token' not in one.text.lower()
    assert 'account_id' not in one.text.lower()


def test_report_failure_is_not_an_empty_success(tmp_path, monkeypatch):
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT', Path(tmp_path))
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(tmp_path / 'policy.json')))
    response = client.get('/internal/operations/capabilities')
    assert response.status_code == 503
    assert response.json()['detail']['code'] == 'CAPABILITY_REPORT_UNAVAILABLE'
    assert str(tmp_path) not in response.text


def test_policy_refresh_is_current_and_redacts_private_fields(tmp_path, monkeypatch):
    monkeypatch.setenv('WORKFLOW_DEV_DIRECT_PUBLISH', '1')
    store = OperationsPolicyStore(tmp_path / 'policy.json')
    policy = store.get()
    policy.update(manual_only_platforms=['X'], accounts={'private-account': {'owner': 'private-owner'}}, emergency_stop_reason='private-stop-reason')
    store.replace(policy)
    client = TestClient(create_app(operations_policy_store=store))
    def publish(response, platform):
        row = next(p for p in response.json()['data']['platforms'] if p['platform'] == platform)
        return next(c for c in row['capabilities'] if c['action'] == 'publish')['operation']
    first = client.get('/internal/operations/capabilities')
    assert first.status_code == 200
    assert publish(first, 'X')['mode'] == 'policy_blocked'
    assert publish(first, '抖音')['mode'] == 'conditional'
    policy = store.get(); policy['emergency_stop'] = True; store.replace(policy)
    before = store.path.read_bytes()
    second = client.get('/internal/operations/capabilities')
    assert publish(second, '抖音')['mode'] == 'policy_blocked'
    assert store.path.read_bytes() == before
    for secret in ('private-account', 'private-owner', 'private-stop-reason'):
        assert secret not in second.text


def test_corrupt_policy_is_sanitized_failure(tmp_path):
    path = tmp_path / 'policy.json'; path.write_text('{private-content', encoding='utf-8')
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(path)))
    response = client.get('/internal/operations/capabilities')
    assert response.status_code == 503
    assert response.json()['detail']['code'] == 'CAPABILITY_POLICY_UNAVAILABLE'
    assert 'private-content' not in response.text and str(tmp_path) not in response.text
