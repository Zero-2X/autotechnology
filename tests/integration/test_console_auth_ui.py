import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
WEB = 'http://127.0.0.1:18766'
API = 'http://127.0.0.1:18000'
CSRF = 'a' * 64


def test_development_session_without_credentials_allows_cross_origin_response():
    html = f'''<!doctype html><html><head><script>window.__workflowRuntimeConfig={{apiBase:{json.dumps(API)},mode:'development',authenticationRequired:false}};</script><script src="/console-auth.js"></script></head><body><div class="shell"><div class="top-actions"></div></div></body></html>'''
    with sync_playwright() as runtime:
        browser=runtime.chromium.launch(headless=True)
        page=browser.new_page()
        def route(handler):
            url=handler.request.url
            if url.endswith('/console-auth.js'):
                handler.fulfill(body=(ROOT/'apps/web-console/src/assets/console-auth.js').read_text(encoding='utf-8'),content_type='text/javascript')
            elif url.startswith(WEB):handler.fulfill(body=html,content_type='text/html')
            else:handler.fulfill(json={'data':{'authentication_required':False,'authenticated':False}},headers={'Access-Control-Allow-Origin':WEB})
        page.route('**/*',route)
        page.goto(WEB)
        page.wait_for_function("!document.documentElement.classList.contains('console-auth-pending')")
        assert page.locator('.console-auth-overlay').is_hidden()
        assert page.locator('.shell').evaluate('(node)=>node.inert') is False
        browser.close()


def test_login_cookie_csrf_logout_and_expiry_with_isolated_browser(tmp_path):
    authenticated = False
    expired = False
    calls = []
    fixture_user = {'id': 'fixture', 'username': 'fixture', 'roles': ['editor'], 'permissions': ['resource:read', 'resource:write']}
    html = f'''<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/console-auth.css"><script>window.__workflowRuntimeConfig={{apiBase:{json.dumps(API)},mode:'production'}};</script><script src="/console-auth.js"></script></head><body><div class="shell"><div class="top-actions"></div><p>Isolated workspace</p></div></body></html>'''
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1280, 'height': 800})
        def route(request_route):
            nonlocal authenticated
            request = request_route.request
            url = request.url
            cors = {'Access-Control-Allow-Origin': WEB, 'Access-Control-Allow-Credentials': 'true', 'Access-Control-Allow-Headers': 'Content-Type,X-CSRF-Token', 'Access-Control-Allow-Methods': 'GET,POST,PUT,OPTIONS'}
            if request.method == 'OPTIONS':
                request_route.fulfill(status=204, headers=cors)
                return
            if url.startswith(WEB):
                if url.endswith('.js') or url.endswith('.css'):
                    file = ROOT / 'apps/web-console/src/assets' / url.rsplit('/', 1)[1]
                    request_route.fulfill(body=file.read_text(encoding='utf-8'), content_type='text/javascript' if file.suffix == '.js' else 'text/css')
                else:
                    request_route.fulfill(body=html, content_type='text/html')
                return
            calls.append((url, request.method, request.all_headers()))
            if url.endswith('/internal/auth/login'):
                assert request.post_data_json == {'username': 'fixture', 'password': 'synthetic UI password'}
                authenticated = True
                cors['Set-Cookie'] = 'workflow_console_session=synthetic; Path=/; HttpOnly; SameSite=Strict'
            elif url.endswith('/internal/auth/logout'):
                assert request.headers.get('x-csrf-token') == CSRF
                authenticated = False
            if '/internal/auth/' in url:
                result = {'authentication_required': True, 'authenticated': authenticated, 'configured': True, 'user': fixture_user if authenticated else None, 'csrf_token': CSRF if authenticated else None, 'expires_at': 2000000000 if authenticated else None}
                request_route.fulfill(json={'data': result}, headers=cors)
            elif url.startswith(API):
                assert request.headers.get('x-csrf-token') == CSRF
                assert 'workflow_console_session=synthetic' in request.all_headers().get('cookie', '')
                request_route.fulfill(status=401 if expired else 200, json={'data': {'ok': True}}, headers=cors)
            else:
                assert 'x-csrf-token' not in request.headers
                assert 'cookie' not in request.all_headers()
                request_route.fulfill(json={'ok': True}, headers=cors)
        page.route('**/*', route)
        page.goto(WEB)
        page.get_by_role('heading', name='登录工作台').wait_for()
        assert page.locator('.shell').evaluate('(node)=>node.inert') is True
        page.screenshot(path=str(tmp_path / 'login-desktop.png'))
        page.set_viewport_size({'width': 390, 'height': 844})
        page.screenshot(path=str(tmp_path / 'login-mobile.png'))
        page.get_by_label('用户名').fill('fixture')
        page.get_by_label('密码', exact=True).fill('synthetic UI password')
        page.get_by_role('button', name='登录', exact=True).click()
        page.get_by_text('fixture · 编辑').wait_for()
        assert page.locator('.shell').evaluate('(node)=>node.inert') is False
        assert page.evaluate('Object.keys(localStorage)') == []
        response = page.evaluate(f"async()=> (await fetch('{API}/internal/console/state', {{method:'PUT',body:'{{}}'}})).status")
        assert response == 200
        page.evaluate("async()=> (await fetch('http://127.0.0.1:19000/fixture')).json()")
        expired = True
        page.evaluate("window.unsavedFixture = 'keep this draft'")
        assert page.evaluate(f"async()=> (await fetch('{API}/internal/console/state', {{method:'PUT',body:'{{}}'}})).status") == 401
        page.get_by_text('登录已失效，请重新登录。未提交的内容仍保留在当前页面。').wait_for()
        count = len(calls)
        assert page.evaluate(f"async()=> (await fetch('{API}/internal/console/state', {{method:'PUT',body:'{{}}'}})).status") == 401
        assert len(calls) == count
        # Login again, then verify logout also locks the workspace.
        expired = False
        page.get_by_label('用户名').fill('fixture')
        page.get_by_label('密码', exact=True).fill('synthetic UI password')
        page.get_by_role('button', name='登录', exact=True).click()
        page.get_by_text('fixture · 编辑').wait_for()
        assert page.evaluate('window.unsavedFixture') == 'keep this draft'
        page.get_by_role('button', name='退出登录').click()
        page.get_by_role('heading', name='登录工作台').wait_for()
        assert page.get_by_label('密码', exact=True).input_value() == ''
        assert page.evaluate('Object.keys(localStorage)') == []
        browser.close()


def test_auth_assets_load_before_any_application_script():
    html = (ROOT / 'apps/web-console/src/index.html').read_text(encoding='utf-8')
    assert html.index('src="assets/runtime-config.js"') < html.index('src="assets/console-auth.js"') < html.index('<script>')
