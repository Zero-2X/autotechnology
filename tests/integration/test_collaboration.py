import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
from threading import Thread
import time
from uuid import uuid4

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
import pytest
import uvicorn

from apps.api.console_auth import COOKIE, PARTNER_COOKIE
from apps.api.main import create_app
from modules.content_studio.collaboration import CollaborationStore
from modules.iam.infrastructure.console_auth import ConsoleAuthError, ConsoleAuthStore
from modules.operations import OperationsPolicyStore
from modules.operations.offline_backup import create_offline_backup, restore_offline_backup


ORIGIN = 'http://127.0.0.1:18766'
API = 'http://127.0.0.1:18000'
ADMIN = '/internal/collaboration'
PORTAL = '/collaboration/api'
PASSWORD = 'Synthetic collaboration fixture password'
ASSETS = Path(__file__).resolve().parents[2] / 'apps/web-console/src/assets'


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / 'workspace'
    local = root / '.local'
    monkeypatch.setenv('WORKFLOW_MODE', 'production')
    monkeypatch.setenv('WORKFLOW_WEB_ORIGIN', ORIGIN)
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT', root)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', local / 'workflow-state.json')
    auth = ConsoleAuthStore(local / 'console-auth.sqlite3')
    users = {name: auth.create_user(name, PASSWORD, [role]) for name, role in (
        ('owner', 'owner'), ('viewer', 'viewer'), ('creator', 'partner'), ('client', 'partner'))}
    policy = OperationsPolicyStore(local / 'operations-policy.json')
    app = create_app(console_auth_store=auth, operations_policy_store=policy)
    return app, auth, users, root


def _client(app, username=None, *, partner=False):
    client = TestClient(app, base_url=API)
    if username:
        origin, base = (API, PORTAL) if partner else (ORIGIN, '/internal/auth')
        response = client.post(base + '/login', json={'username': username, 'password': PASSWORD}, headers={'Origin': origin})
        assert response.status_code == 200, response.text
        client.headers.update({'Origin': origin, 'X-CSRF-Token': response.json()['data']['csrf_token']})
    return client


def _create(owner, title):
    identifier = str(uuid4())
    body = {'id': identifier, 'name': title}
    assert owner.post(ADMIN + '/projects', json=body).json()['data'] == body
    assert owner.post(ADMIN + '/projects', json=body).json()['data'] == body
    assert owner.post(ADMIN + '/projects', json={**body, 'name': title + '!'}).status_code == 409
    return identifier


def test_scoped_login_and_admin_permissions(workspace):
    app, auth, users, _ = workspace
    anonymous = _client(app)
    assert anonymous.get('/collaboration/').status_code == 200
    assert 'frame-ancestors' in anonymous.get('/collaboration/').headers['content-security-policy']
    assert anonymous.get(PORTAL + '/projects').status_code == 401
    assert anonymous.get(ADMIN + '/identities').status_code == 401
    partner_login = {'username': 'creator', 'password': PASSWORD}
    assert anonymous.post('/internal/auth/login', json=partner_login, headers={'Origin': ORIGIN}).status_code == 401
    assert anonymous.post(PORTAL + '/login', json=partner_login, headers={'Origin': ORIGIN}).status_code == 403
    assert anonymous.post(PORTAL + '/login', json={**partner_login, 'username': 'owner'}).status_code == 401
    owner, viewer = (_client(app, role) for role in ('owner', 'viewer'))
    assert viewer.get(ADMIN + '/projects', headers={'X-Role': 'owner'}).status_code == 403
    assert owner.get(PORTAL + '/projects', headers={'Origin': API}).status_code == 401
    portal = _client(app, 'creator', partner=True)
    cookie, = portal.cookies.jar
    assert cookie.name == PARTNER_COOKIE and cookie.path == PORTAL and cookie.has_nonstandard_attr('HttpOnly')
    spoofed = {'Cookie': f'{COOKIE}={cookie.value}'}
    assert anonymous.get('/internal/auth/session', headers=spoofed).json()['data']['authenticated'] is False
    assert anonymous.get('/internal/console/state', headers=spoofed).status_code == 401
    assert portal.get(ADMIN + '/projects').status_code == 401
    assert portal.get(PORTAL + '/session', headers={'Origin': ORIGIN}).status_code == 403
    assert portal.get(PORTAL + '/projects', headers={'Origin': ORIGIN}).status_code == 403
    assert portal.get(PORTAL + '/projects').headers['cache-control'] == 'no-store'
    assert portal.post(PORTAL + '/logout', headers={'X-CSRF-Token': ''}).status_code == 403
    assert portal.post(PORTAL + '/logout').status_code == 200
    assert portal.get(PORTAL + '/projects').status_code == 401
    assert owner.get('/internal/auth/session').json()['data']['user']['id'] == users['owner']['id']
    assert owner.post(ADMIN + '/projects', json={'id': str(uuid4()), 'name': 'Denied'}, headers={'X-CSRF-Token': ''}).status_code == 403
    with pytest.raises(ConsoleAuthError, match='独立创建'):
        auth.create_user('mixed', PASSWORD, ['partner', 'viewer'])
    with pytest.raises(ConsoleAuthError, match='分别创建'):
        auth.update_user('creator', roles=['owner'])


def test_project_versions_feedback_and_revocation(workspace):
    app, auth, users, root = workspace
    owner = _client(app, 'owner')
    creator = _client(app, 'creator', partner=True)
    client = _client(app, 'client', partner=True)
    first, other = _create(owner, 'Fixture A'), _create(owner, 'Fixture B')
    admin_project = f'{ADMIN}/projects/{first}'
    portal_project = f'{PORTAL}/projects/{first}'
    creator_member = f"{admin_project}/members/{users['creator']['id']}"
    grant = {'role': 'creator', 'expected_version': 0}
    membership = owner.put(creator_member, json=grant).json()['data']
    assert owner.put(creator_member, json=grant).json()['data'] == membership
    assert owner.put(f"{admin_project}/members/{users['viewer']['id']}", json=grant).status_code == 404
    assert owner.put(f"{admin_project}/members/{users['client']['id']}", json={'role': 'client', 'expected_version': 0}).status_code == 200
    assert creator.get(PORTAL + '/projects').json()['data'] == [{'id': first, 'name': 'Fixture A', 'role': 'creator'}]
    assert creator.get(f'{PORTAL}/projects/{other}').status_code == 404
    assert 'members' not in creator.get(portal_project).json()['data']

    delivery_id = str(uuid4())
    shared = {'title': 'Shared <script> title', 'body': 'Synthetic share', 'expected_version': 0, 'confirmed': True}
    admin_delivery = f'{admin_project}/deliveries/{delivery_id}'
    assert owner.put(admin_delivery, json={**shared, 'confirmed': False}).status_code == 422
    assert owner.put(admin_delivery, json={**shared, 'confirmed': 1}).status_code == 422
    assert owner.put(admin_delivery, json={**shared, 'platform_token': 'invalid field'}).status_code == 422
    result = owner.put(admin_delivery, json=shared).json()['data']
    assert owner.put(admin_delivery, json=shared).json()['data'] == result
    assert owner.put(admin_delivery, json={**shared, 'body': 'stale payload'}).status_code == 409
    version = f'{portal_project}/deliveries/{delivery_id}/versions/1'
    feedback = f'{version}/feedback'
    assert creator.get(version.replace(first, other)).status_code == 404
    assert creator.post(feedback.replace(first, other), json={'kind': 'proposal', 'note': 'No'}).status_code == 404
    assert creator.get(version).json()['data']['title'] == shared['title']
    assert creator.post(feedback, json={'kind': 'approved', 'note': ''}).status_code == 403
    assert client.post(feedback, json={'kind': 'proposal', 'note': 'No'}).status_code == 403
    assert client.post(feedback, json={'kind': 'changes_requested', 'note': '   '}).status_code == 422
    proposal = {'kind': 'proposal', 'note': 'Clarify the example.'}
    posted = creator.post(feedback, json=proposal, headers={'X-Actor-Id': users['client']['id']}).json()['data']
    assert creator.post(feedback, json=proposal).json()['data'] == posted
    assert creator.post(feedback, json={**proposal, 'note': 'Different change'}).status_code == 409
    assert client.post(feedback, json={'kind': 'approved', 'note': ''}).status_code == 200
    assert set(creator.get(version).json()['data']['feedback'][0]) == {'kind', 'note', 'created_at'}
    audit = owner.get(f'{admin_delivery}/versions/1').json()['data']
    assert audit['feedback'][0]['actor_id'] == users['creator']['id']

    assert owner.put(admin_delivery, json={**shared, 'expected_version': 1, 'body': 'Updated'}).json()['data']['version'] == 2
    assert client.post(feedback, json={'kind': 'approved', 'note': ''}).status_code == 409
    assert creator.get(version).json()['data']['body'] == shared['body']
    assert creator.get(version[:-1] + '2').json()['data']['feedback'] == []
    assert owner.put(creator_member, json={'role': None, 'expected_version': membership['version']}).status_code == 200
    assert owner.put(creator_member, json=grant).status_code == 409
    assert creator.get(PORTAL + '/session').json()['data']['authenticated'] is True
    assert creator.get(portal_project).status_code == 404
    assert creator.get(version).status_code == 404
    assert creator.post(feedback, json=proposal).status_code == 404
    auth.update_user('client', active=False)
    assert client.get(PORTAL + '/projects').status_code == 401
    assert not (root / '.local/workflow-state.json').exists()


def test_collaboration_disabled_without_console_auth(workspace, monkeypatch):
    _, auth, _, root = workspace
    monkeypatch.setenv('WORKFLOW_MODE', 'development')
    monkeypatch.setenv('WORKFLOW_AUTH_REQUIRED', '0')
    app = create_app(console_auth_store=auth)
    client = _client(app)
    for path in ('/collaboration/', PORTAL + '/session', ADMIN + '/projects'):
        assert client.get(path).status_code == 404
    assert not (root / '.local/collaboration.sqlite3').exists()


def test_collaboration_backup_preserves_business_records_without_identities(workspace, tmp_path):
    _, _, users, root = workspace
    local = root / '.local'
    state = {'accounts': [], 'contents': [], 'tasks': [], 'inbox': [], 'settings': {}}
    (local / 'workflow-state.json').write_text(json.dumps({'state': state}), encoding='utf-8')
    OperationsPolicyStore(local / 'operations-policy.json').update_stop(paused=True, reason='隔离恢复演练')
    store = CollaborationStore(local / 'collaboration.sqlite3')
    project, delivery = str(uuid4()), str(uuid4())
    owner, member = users['owner']['id'], users['client']['id']
    store.create_project(project, 'Synthetic project', owner)
    store.set_membership(project, member, 'client', 0, owner)
    store.share(project, delivery, 0, 'Synthetic', 'Text snapshot', owner)
    store.feedback(project, delivery, 1, 'approved', '', member)

    backup = tmp_path / 'backup'
    manifest = create_offline_backup(root, backup, offline=True)
    assert 'collaboration.sqlite3' in {entry['path'] for entry in manifest['files']}
    assert 'console-auth.sqlite3' not in {entry['path'] for entry in manifest['files']}
    restored = tmp_path / 'restored'
    restore_offline_backup(backup, restored)
    restored_local = restored / '.local'
    assert not (restored_local / 'console-auth.sqlite3').exists()
    restored_store = CollaborationStore(restored_local / 'collaboration.sqlite3')
    assert restored_store.delivery(project, delivery, 1, member)['feedback'][0]['kind'] == 'approved'
    assert restored_store.projects(str(uuid4())) == []


def test_owner_to_customer_browser_flow(workspace, monkeypatch):
    _, auth, users, _ = workspace
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        origin = f'http://127.0.0.1:{listener.getsockname()[1]}'
        runtime = json.dumps({'apiBase': origin, 'authenticationRequired': True})
        html = f'''<!doctype html><meta charset="utf-8">
        <script>window.__workflowRuntimeConfig={runtime};</script><script src="/console-auth.js"></script>
        <div class="shell"><div class="top-actions"></div><section id="view-settings"><div class="settings-grid"></div></section></div>
        <script src="/collaboration-controls.js"></script>'''

        class WebHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                name = self.path.lstrip('/')
                if name in {'console-auth.js', 'collaboration-controls.js'}:
                    body, kind = (ASSETS / name).read_bytes(), 'application/javascript'
                else:
                    body, kind = html.encode(), 'text/html'
                self.send_response(200)
                self.send_header('Content-Type', kind + '; charset=utf-8')
                self.end_headers()
                self.wfile.write(body)

        with ThreadingHTTPServer(('127.0.0.1', 0), WebHandler) as web:
            web_origin = f'http://127.0.0.1:{web.server_port}'
            monkeypatch.setenv('WORKFLOW_WEB_ORIGIN', web_origin)
            app = create_app(console_auth_store=auth)
            server = uvicorn.Server(uvicorn.Config(app, lifespan='off', log_level='error'))
            api_thread = Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
            web_thread = Thread(target=web.serve_forever, daemon=True)
            api_thread.start()
            web_thread.start()
            try:
                deadline = time.monotonic() + 5
                while not server.started and api_thread.is_alive() and time.monotonic() < deadline:
                    time.sleep(.02)
                assert server.started
                _exercise_browser(origin, web_origin, users['client']['id'])
            finally:
                server.should_exit = True
                web.shutdown()
                web_thread.join(timeout=5)
                api_thread.join(timeout=5)
            assert not api_thread.is_alive()


def _exercise_browser(origin, web_origin, client_id):
    with sync_playwright() as playwright, playwright.chromium.launch() as browser:
        owner = browser.new_page()
        owner.goto(web_origin)
        owner.get_by_label('用户名').fill('owner')
        owner.get_by_label('密码', exact=True).fill(PASSWORD)
        with owner.expect_response(lambda result: result.url.endswith('/internal/auth/login'), timeout=6000) as login:
            owner.get_by_role('button', name='登录', exact=True).click()
        assert login.value.status == 200, login.value.text()
        expect(owner.get_by_role('heading', name='合作项目')).to_be_visible()
        owner.get_by_text('管理项目', exact=True).click()
        owner.get_by_label('新项目名称').fill('移动端交付')
        owner.get_by_role('button', name='创建项目').click()
        expect(owner.get_by_role('status')).to_have_text('项目已创建。')
        owner.get_by_label('合作身份').select_option(client_id)
        owner.get_by_label('项目权限').select_option('client')
        owner.get_by_role('button', name='保存成员权限').click()
        expect(owner.get_by_role('status')).to_have_text('成员权限已保存。')
        owner.get_by_label('稿件标题').fill('示例交付')
        plain_text = '<img src=x onerror="window.injected=true">\n第二行'
        owner.get_by_label('稿件正文').fill(plain_text)
        owner.get_by_role('checkbox').check()
        owner.get_by_role('button', name='共享新版本').click()
        expect(owner.get_by_role('status')).to_have_text('稿件版本已共享。')

        partner = browser.new_page(viewport={'width': 390, 'height': 844})
        partner.goto(origin + '/collaboration/')
        partner.get_by_label('用户名').fill('client')
        partner.get_by_label('密码', exact=True).fill(PASSWORD)
        partner.get_by_role('button', name='登录合作工作区').click()
        partner.get_by_label('项目', exact=True).select_option(label='移动端交付')
        partner.get_by_label('交付稿件').select_option(label='示例交付 · 版本 1')
        expect(partner.get_by_role('heading', name='示例交付')).to_be_visible()
        assert partner.locator('#body').inner_text() == plain_text
        assert partner.locator('#body img').count() == 0
        assert partner.evaluate('document.documentElement.scrollWidth <= innerWidth')
        partner.get_by_label('反馈类型').select_option('changes_requested')
        partner.get_by_label('反馈内容').fill('请补充技术示例。')
        partner.get_by_role('button', name='提交此版本反馈').click()
        expect(partner.get_by_role('status')).to_have_text('反馈已保存。')
        owner.get_by_role('button', name='刷新版本反馈').click()
        expect(owner.get_by_text('client · 请求修改 · 请补充技术示例。')).to_be_visible()
        partner.get_by_role('button', name='退出登录').click()
        expect(partner.get_by_role('heading', name='示例交付')).to_have_count(0)
        assert partner.evaluate('Object.keys(localStorage)') == []
