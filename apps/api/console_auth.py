"""HTTP session boundary for the existing local workflow console."""
from __future__ import annotations

import hmac
import json

from fastapi import Request
from starlette._utils import get_route_path
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from modules.iam.domain.console_permissions import ConsolePermissionError, require_route
from modules.iam.infrastructure.console_auth import ConsoleAuthError, ConsoleAuthStore, PARTNER_ROLE, SESSION_SECONDS
from modules.operations.pilot import LOCAL_ORG_ID


COOKIE = 'workflow_console_session'
PARTNER_PATH = '/collaboration/api'
PARTNER_COOKIE = 'workflow_partner_session'
PUBLIC = {
    ('GET', '/health/live'), ('GET', '/internal/operations/runtime'),
    ('GET', '/internal/auth/session'), ('POST', '/internal/auth/login'),
    ('GET', PARTNER_PATH + '/session'), ('POST', PARTNER_PATH + '/login'),
    ('GET', '/collaboration/'), ('GET', '/collaboration/portal.js'), ('GET', '/collaboration/portal.css'),
}


def error_response(code, message, status):
    return JSONResponse({'detail': {'code': code, 'message': message}}, status_code=status, headers={'Cache-Control': 'no-store'})


def same_origin(request):
    return f'{request.url.scheme}://{request.url.netloc}'


def origin_allowed(request, origin):
    # Non-browser clients may omit Origin.  A browser mutation is allowed only
    # from the configured console origin or the API's own origin (the hotspot
    # desk is served by the API process); CSRF is independently required.
    return request.headers.get('origin') in {None, origin, same_origin(request)}


def partner_origin(request):
    return f'{request.url.scheme}://{request.url.netloc}'


async def scoped_session(store, token, *, partner=False):
    try:
        session = await run_in_threadpool(store.session, token)
    except (ConsoleAuthError, ValueError):
        return None
    if not session:
        return None
    roles = session['user']['roles']
    if (roles == [PARTNER_ROLE] if partner else PARTNER_ROLE not in roles):
        return session
    return None


async def login_response(request, store, *, origin, partner=False):
    if not origin_allowed(request, origin):
        return error_response('ORIGIN_REJECTED', '请从配置的控制台地址登录', 403)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 4096:
            return error_response('LOGIN_INVALID', '登录请求无效', 400)
        raw.extend(chunk)
    try:
        body = json.loads(raw)
        if not isinstance(body, dict) or set(body) != {'username', 'password'}:
            raise ValueError()
    except (ValueError, UnicodeError):
        return error_response('LOGIN_INVALID', '登录请求无效', 400)
    try:
        result = await run_in_threadpool(store.login, body['username'], body['password'],
                                         peer=request.client.host if request.client else 'local', partner=partner)
    except ConsoleAuthError as exc:
        return error_response(exc.code, str(exc), exc.status)
    cookie, path = (PARTNER_COOKIE, PARTNER_PATH) if partner else (COOKIE, '/')
    previous = request.cookies.get(cookie)
    if previous and await scoped_session(store, previous, partner=partner):
        await run_in_threadpool(store.logout, previous)
    token = result.pop('session_token')
    response = JSONResponse({'data': {'authentication_required': True, 'authenticated': True, 'configured': True, **result}}, headers={'Cache-Control': 'no-store'})
    response.set_cookie(cookie, token, httponly=True, secure=request.url.scheme == 'https', samesite='strict', max_age=SESSION_SECONDS, path=path)
    return response


class ConsoleAuthMiddleware:
    def __init__(self, app, *, store: ConsoleAuthStore, web_origin: str):
        self.app, self.store, self.web_origin = app, store, web_origin

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] == 'OPTIONS':
            await self.app(scope, receive, send)
            return
        path = get_route_path(scope)
        partner = path.startswith(PARTNER_PATH + '/')
        request = Request(scope, receive=receive)
        if partner and not origin_allowed(request, partner_origin(request)):
            await error_response('ORIGIN_REJECTED', '请从合作工作区访问', 403)(scope, receive, send)
            return
        if (scope['method'], path) in PUBLIC:
            await self.app(scope, receive, send)
            return
        cookie = PARTNER_COOKIE if partner else COOKIE
        session = await scoped_session(self.store, request.cookies.get(cookie), partner=partner)
        if not session:
            await error_response('AUTH_REQUIRED', '请先登录控制台', 401)(scope, receive, send)
            return
        user = session['user']
        if scope['method'] not in {'GET', 'HEAD'}:
            if ((not partner and not origin_allowed(request, self.web_origin))
                    or not hmac.compare_digest(request.headers.get('x-csrf-token', '').encode('utf-8'), session['csrf_token'].encode('ascii'))):
                await error_response('CSRF_REJECTED', '会话校验失败，请刷新后重试', 403)(scope, receive, send)
                return
        try:
            if not partner and path != '/internal/auth/logout':
                require_route(user, scope['method'], path)
        except ConsolePermissionError as exc:
            await run_in_threadpool(self.store.audit, 'request.denied', user['id'], result='forbidden')
            await error_response(exc.code, str(exc), 403)(scope, receive, send)
            return
        scope.setdefault('state', {})['partner_user' if partner else 'console_user'] = user
        # Correlation/audit identity comes from the authenticated session.
        scope['headers'] = [(k, v) for k, v in scope['headers'] if k.lower() not in {b'x-actor-id', b'x-org-id', b'x-role', b'x-roles', b'x-actor-type'}]
        scope['headers'] += [(b'x-actor-id', user['id'].encode()), (b'x-org-id', str(LOCAL_ORG_ID).encode()), (b'x-actor-type', b'user')]
        response_status = 500
        async def capture(message):
            nonlocal response_status
            if message['type'] == 'http.response.start':
                response_status = message['status']
                message['headers'] = [(k, v) for k, v in message.get('headers', []) if k.lower() != b'cache-control'] + [(b'cache-control', b'no-store')]
            await send(message)
        await self.app(scope, receive, capture)
        if scope['method'] not in {'GET', 'HEAD'}:
            await run_in_threadpool(self.store.audit, 'request.' + scope['method'].lower(), user['id'], result=f'http_{response_status}')


def install_console_auth(app, *, store: ConsoleAuthStore | None, runtime: dict):
    required = runtime['authentication_required']

    @app.get('/internal/auth/session', include_in_schema=False)
    async def current_session(request: Request):
        session = await scoped_session(store, request.cookies.get(COOKIE)) if required else None
        data = {'authentication_required': required, 'authenticated': bool(session),
                'configured': bool(await run_in_threadpool(store.list_users)) if required else False,
                **(session or {'user': None, 'csrf_token': None, 'expires_at': None})}
        return JSONResponse({'data': data}, headers={'Cache-Control': 'no-store'})

    @app.post('/internal/auth/login', include_in_schema=False)
    async def login(request: Request):
        if not required:
            return error_response('AUTH_NOT_ENABLED', '当前是兼容开发模式', 409)
        return await login_response(request, store, origin=runtime['web_origin'])

    @app.post('/internal/auth/logout', include_in_schema=False)
    async def logout(request: Request):
        if required:
            await run_in_threadpool(store.logout, request.cookies.get(COOKIE, ''))
        response = JSONResponse({'data': {'authenticated': False}}, headers={'Cache-Control': 'no-store'})
        response.delete_cookie(COOKIE, path='/', httponly=True, samesite='strict')
        return response

    if required:
        app.add_middleware(ConsoleAuthMiddleware, store=store, web_origin=runtime['web_origin'])
