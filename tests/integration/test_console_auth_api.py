from copy import deepcopy
import json
from pathlib import Path
import jsonschema

from fastapi.testclient import TestClient
import pytest

from apps.api.main import create_app
from modules.iam.infrastructure.console_auth import ConsoleAuthStore
from modules.operations import OperationsPolicyStore

PASSWORD = 'synthetic API password only'
ORIGIN = 'http://127.0.0.1:18766'


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE', 'production')
    monkeypatch.setenv('WORKFLOW_AUTH_REQUIRED', '0')  # production cannot opt out
    monkeypatch.setenv('WORKFLOW_WEB_ORIGIN', ORIGIN)
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT', tmp_path)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', tmp_path / 'state.json')
    auth = ConsoleAuthStore(tmp_path / 'auth.sqlite3')
    auth.create_user('owner', PASSWORD, ['owner'])
    policy = OperationsPolicyStore(tmp_path / 'policy.json')
    app = create_app(console_auth_store=auth, operations_policy_store=policy)
    def client(role='owner'):
        if role != 'owner':
            auth.create_user(role, PASSWORD, [role])
        value = TestClient(app)
        response = value.post('/internal/auth/login', json={'username': role, 'password': PASSWORD}, headers={'Origin': ORIGIN})
        assert response.status_code == 200
        value.headers.update({'X-CSRF-Token': response.json()['data']['csrf_token'], 'Origin': ORIGIN})
        return value
    return app, auth, client, tmp_path


def test_anonymous_headers_do_not_authenticate_and_cors_covers_denials(setup):
    app, _, _, root = setup
    client = TestClient(app)
    for method, path in [('GET', '/internal/console/state'), ('PUT', '/internal/operations/policy'), ('POST', '/internal/platforms/X/browser:open'), ('POST', '/internal/dev-identities')]:
        response = client.request(method, path, json={}, headers={'X-Actor-Id': 'owner', 'X-Role': 'owner', 'Origin': ORIGIN})
        assert response.status_code == 401
        assert response.headers['access-control-allow-origin'] == ORIGIN
        assert response.headers['access-control-allow-credentials'] == 'true'
    assert not (root / 'state.json').exists()
    assert not (root / 'policy.json').exists()
    assert client.get('/health/live').status_code == 200
    assert client.get('/internal/operations/runtime').json()['data']['authentication_required'] is True


def test_cookie_login_logout_csrf_and_origin(setup):
    app, _, make_client, _ = setup
    client = make_client()
    session = client.get('/internal/auth/session').json()['data']
    schema = json.loads((Path(__file__).resolve().parents[2] / 'packages/contracts/jsonschema/console-auth.schema.json').read_text())
    jsonschema.validate(session, schema)
    assert session['authenticated'] is True
    assert 'session_token' not in session
    assert 'password_hash' not in json.dumps(session)
    cookie = next(iter(client.cookies.jar))
    assert cookie._rest['HttpOnly'] is None
    assert cookie._rest['SameSite'] == 'strict'
    assert client.post('/internal/auth/logout', headers={'X-CSRF-Token': ''}).status_code == 403
    assert client.post('/internal/auth/logout', headers={'Origin': 'http://127.0.0.1:19000'}).status_code == 403
    assert client.post('/internal/auth/logout').status_code == 200
    assert client.get('/internal/console/state').status_code == 401
    jsonschema.validate(client.get('/internal/auth/session').json()['data'], schema)
    foreign = TestClient(app)
    assert foreign.post('/internal/auth/login', json={'username': 'owner', 'password': PASSWORD}, headers={'Origin': 'null'}).status_code == 403
    assert foreign.post('/internal/auth/login', content='x' * 5000).status_code == 400


def test_authenticated_role_headers_cannot_elevate_viewer(setup, monkeypatch):
    _, _, make_client, _ = setup
    viewer = make_client('viewer')
    def forbidden(*args, **kwargs): raise AssertionError('no browser process may start')
    monkeypatch.setattr('apps.api.main.launch_platform_session', forbidden)
    read = viewer.get('/internal/console/state', headers={'X-Actor-Id': 'forged', 'X-Org-Id': 'forged'})
    assert read.status_code == 200
    assert read.json()['actor_id'] == viewer.get('/internal/auth/session').json()['data']['user']['id']
    response = viewer.post('/internal/platforms/X/browser:open', json={'target': 'home', 'account_key': 'fixture'}, headers={'X-Role': 'owner', 'X-Actor-Id': 'forged'})
    assert response.status_code == 403
    assert viewer.put('/internal/console/state', json={'state': {}}).status_code == 403


def test_performance_import_requires_operator_and_records_session_actor(setup):
    app, _, make_client, root = setup
    state = {'accounts': [{'id': 'acct', 'platform': 'X', 'name': 'Fixture'}],
             'contents': [{'id': 'content', 'deliveries': {'X': {'status': 'verified', 'accountId': 'acct', 'externalId': 'post'}}}]}
    (root / 'state.json').write_text(json.dumps({'state': state}), encoding='utf-8')
    command = {'csv_text': 'content_id,platform,account_id,post_id,observed_at,views\ncontent,X,acct,post,2026-11-10T00:00:00Z,12\n',
               'evidence_note': 'Synthetic creator export'}
    path = '/internal/content/performance:import'
    viewer, operator = make_client('viewer'), make_client('operator')
    assert TestClient(app).post(path, json=command, headers={'Origin': ORIGIN}).status_code == 401
    assert viewer.post(path, json=command, headers={'X-Role': 'owner'}).status_code == 403
    assert operator.post(path, json=command, headers={'X-CSRF-Token': ''}).status_code == 403
    assert operator.post(path, json={**command, 'source': 'official_visible_ui'}).status_code == 400
    preview = {'csv_text': '\ufeff"作品编号","播放次数",完播率\r\npost,"1,200",9.54%\r\n', 'preview': True}
    assert viewer.post(path, json=preview).status_code == 403
    assert operator.post(path, json=preview).json()['data']['columns'] == ['作品编号', '播放次数', '完播率']
    assert not (root / 'content-performance.sqlite3').exists()
    imported = operator.post(path, json=command, headers={'X-Actor-Id': 'forged'})
    assert imported.status_code == 200, imported.text
    assert imported.json()['data']['inserted'] == 1
    row, = viewer.get('/internal/content/performance').json()['data']['observations']
    assert row['source'] == 'operator_csv_import'
    assert row['import_evidence']['actor_id'] == operator.get('/internal/auth/session').json()['data']['user']['id']

    mapped = {'csv_text': preview['csv_text'], 'evidence_note': 'Fixture with original headers', 'export': {
        'platform': 'X', 'account_id': 'acct', 'observed_at': '2026-11-11T00:00:00Z',
        'columns': {'post_id': '作品编号', 'views': '播放次数', 'completion_pct': '完播率'},
        'report_window': {'kind': 'date_range', 'start': '2026-11-01', 'end': '2026-11-09'},
    }}
    assert operator.post(path, json=mapped).json()['data']['inserted'] == 1
    newest = viewer.get('/internal/content/performance').json()['data']['observations'][0]
    assert newest['metrics'] == {'views': 1200, 'completion_pct': 9.54}
    assert newest['report_window'] == mapped['export']['report_window']
    assert newest['import_evidence']['columns'] == mapped['export']['columns']
    assert operator.post(path, json=mapped).json()['data']['replayed'] == 1
    mapped['export']['report_window'] = {'kind': 'lifetime'}
    assert operator.post(path, json=mapped).status_code == 400


def test_owned_site_requires_reviewer_and_operator_roles(setup):
    app, _, make_client, root = setup
    path = '/internal/content/owned-site'
    assert TestClient(app).get(path).status_code == 401
    viewer, operator, reviewer = (make_client(role) for role in ('viewer', 'operator', 'reviewer'))
    assert viewer.get(path).json()['data'] == {'articles': []}
    assert viewer.post(path + '/export', json={'origin': 'https://notes.example.test'}).status_code == 403
    assert operator.post(path + '/fixture/approve', json={}, headers={'X-Role': 'owner'}).status_code == 403
    assert reviewer.post(path + '/export', json={'origin': 'https://notes.example.test'}).status_code == 403
    assert reviewer.post(path + '/fixture/approve', json={}, headers={'X-CSRF-Token': ''}).status_code == 403
    assert not (root / 'owned-site.sqlite3').exists()
    assert operator.post(path + '/export', json={'origin': 'https://notes.example.test'}).status_code == 200


def test_publishing_experiments_require_session_and_operations_role(setup):
    app, _, make_client, root = setup
    path = '/internal/content/publishing-experiments'
    assert TestClient(app).get(path).status_code == 401
    viewer, operator = make_client('viewer'), make_client('operator')
    assert viewer.get(path).json()['data'] == {'experiments': []}
    assert viewer.post(path, json={}, headers={'X-Role': 'owner'}).status_code == 403
    assert operator.post(path, json={}, headers={'X-CSRF-Token': ''}).status_code == 403
    assert not (root / 'content-experiments.sqlite3').exists()


def test_column_performance_requires_session_and_allows_viewer(setup):
    app, _, make_client, root = setup
    (root / 'state.json').write_text(json.dumps({'state': {'accounts': [{'id': 'acct', 'platform': 'X'}]}}), encoding='utf-8')
    path = '/internal/content/studio/editorial/performance'
    params = {'account_id': 'acct', 'from_date': '2026-11-01', 'through_date': '2026-11-02'}
    assert TestClient(app).get(path, params=params).status_code == 401
    response = make_client('viewer').get(path, params=params, headers={'X-Org-Id': 'forged'})
    assert response.status_code == 200, response.text
    assert response.json()['data']['cohorts'] == []
    assert not (root / 'content-performance.sqlite3').exists()


def test_draft_costs_permissions_currency_totals_and_void(setup):
    _, _, make_client, root = setup
    (root / 'state.json').write_text(json.dumps({'state': {'contents': [{'id': 'c'}, {'id': 'other'}]}}), encoding='utf-8')
    operator, viewer = make_client('operator'), make_client('viewer')
    path = '/internal/content/costs/c'
    command = {'id': '00000000-0000-4000-a000-000000000001', 'category': 'labor', 'currency': 'CNY',
               'amount_minor': 1501, 'labor_minutes': 35, 'note': 'Synthetic receipt'}
    assert viewer.get(path).json()['data']['amounts_minor'] == {}
    assert not (root / 'content-costs.sqlite3').exists()
    assert viewer.post(path, json=command).status_code == 403
    assert operator.post(path, json=command, headers={'X-CSRF-Token': ''}).status_code == 403
    assert operator.post(path, json={**command, 'amount_minor': 10.1}).status_code == 400
    assert operator.post('/internal/content/costs/missing', json=command).status_code == 404
    recorded = operator.post(path, json=command, headers={'X-Actor-Id': 'forged'})
    assert recorded.status_code == 200, recorded.text
    row = recorded.json()['data']
    assert row['actor_id'] == operator.get('/internal/auth/session').json()['data']['user']['id']
    assert operator.post(path, json=command).json()['data'] == row
    assert operator.post(path, json={**command, 'note': 'Different receipt'}).status_code == 400
    usd = {**command, 'id': '00000000-0000-4000-a000-000000000002', 'category': 'model',
           'currency': 'USD', 'amount_minor': 0, 'labor_minutes': None}
    assert operator.post(path, json=usd).status_code == 200
    summary = viewer.get(path).json()['data']
    assert summary['amounts_minor'] == {'CNY': 1501, 'USD': 0} and summary['labor_minutes'] == 35
    assert all(value is None for value in summary['model'].values())
    body = {'reason': 'Synthetic correction'}
    assert operator.post(f'/internal/content/costs/other/{row["id"]}:void', json=body).status_code == 400
    void_path = f'{path}/{row["id"]}:void'
    assert viewer.post(void_path, json=body).status_code == 403
    voided = operator.post(void_path, json=body).json()['data']
    assert voided['void_reason'] == body['reason'] and voided['voided_by'] == row['actor_id']
    assert operator.post(void_path, json=body).json()['data'] == voided
    summary = viewer.get(path).json()['data']
    assert summary['amounts_minor'] == {'USD': 0} and summary['labor_minutes'] is None
    assert len(summary['entries']) == 2


def test_editor_review_publish_permissions_and_atomic_revision(setup, monkeypatch):
    _, _, make_client, root = setup
    owner, editor, reviewer, operator = [make_client(role) for role in ('owner', 'editor', 'reviewer', 'operator')]
    state = {'accounts': [{'id': 'acct', 'platform': 'X', 'name': 'fixture'}], 'contents': [{'id': 'content', 'accountId': 'acct', 'body': 'original', 'status': 'review'}]}
    saved = owner.put('/internal/console/state', json={'state': state}).json()['data']
    revision = saved['revision']
    candidate = deepcopy(state)
    candidate['contents'][0].update(status='ready', approval={'reviewedAt': 'forged', 'reviewedBy': 'forged', 'facts_checked': True, 'style_checked': True, 'rights_checked': True, 'media_checked': True, 'platforms': ['X']})
    command = {'state': candidate, 'expected_revision': revision}
    assert editor.put('/internal/console/state', json=command).status_code == 403
    reviewed = reviewer.put('/internal/console/state', json=command)
    assert reviewed.status_code == 200, reviewed.text
    record = reviewed.json()['data']
    assert record['state']['contents'][0]['approval']['reviewerUsername'] == 'reviewer'
    assert record['state']['contents'][0]['approval']['reviewedBy'] != 'forged'
    assert editor.put('/internal/console/state', json={'state': state, 'expected_revision': revision}).status_code == 409
    # An editor cannot delete the delivery facts by swapping a whole snapshot.
    changed = deepcopy(record['state'])
    changed['contents'][0]['deliveries'] = {'X': {'status': 'verified'}}
    assert editor.put('/internal/console/state', json={'state': changed, 'expected_revision': record['revision']}).status_code == 403
    calls = []
    monkeypatch.setattr('apps.api.main.launch_platform_session', lambda *a, **kw: calls.append(kw) or {'job_id': 'fixture', 'status': 'browser_starting'})
    request = {'target': 'publish', 'content_id': 'content', 'account': {'id': 'acct'}, 'auto_publish': False}
    assert editor.post('/internal/platforms/X/browser:open', json=request).status_code == 403
    dispatched = operator.post('/internal/platforms/X/browser:open', json=request)
    assert dispatched.status_code == 200, dispatched.text
    assert len(calls) == 1
    assert calls[0]['auto_publish'] is False
    assert json.loads((root / 'state.json').read_text())['state']['contents'][0]['approval']['reviewerUsername'] == 'reviewer'


def test_disabled_user_and_role_changes_invalidate_cookie(setup):
    _, auth, make_client, _ = setup
    editor = make_client('editor')
    auth.update_user('editor', roles=['viewer'])
    assert editor.get('/internal/console/state').status_code == 401


def test_production_reads_do_not_accept_foreign_origin_cors(setup):
    app, _, _, _ = setup
    response = TestClient(app).get('/internal/auth/session', headers={'Origin': 'http://127.0.0.1:9999'})
    assert 'access-control-allow-origin' not in response.headers
