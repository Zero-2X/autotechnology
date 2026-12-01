"""Local API for isolated partner collaboration and owner administration."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, field_validator
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, JSONResponse

from apps.api.console_auth import PARTNER_COOKIE, PARTNER_PATH, login_response, partner_origin, scoped_session
from modules.content_studio.collaboration import CollaborationError, CollaborationStore
from modules.iam.infrastructure.console_auth import PARTNER_ROLE, ConsoleAuthStore


_Name = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=120)]
_Title = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=512)]
_Body = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=20000)]
_Note = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, max_length=4000)]
_Version = Annotated[int, Field(strict=True, ge=0, le=2_147_483_646)]
_ASSETS = Path(__file__).with_name('collaboration_assets')
_PAGE_HEADERS = {
    'Content-Security-Policy': "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    'Referrer-Policy': 'no-referrer',
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': 'no-store',
}


class _Command(BaseModel):
    model_config = ConfigDict(extra='forbid')

    @field_validator('name', 'title', 'body', 'note', check_fields=False)
    @classmethod
    def validate_text(cls, value):
        if any((ord(char) < 32 and char not in '\n\r\t') or 0xd800 <= ord(char) <= 0xdfff for char in value):
            raise ValueError('文本包含不支持的字符')
        return value


class ProjectCommand(_Command):
    id: UUID
    name: _Name


class MembershipCommand(_Command):
    role: Literal['creator', 'client'] | None
    expected_version: _Version


class ShareCommand(_Command):
    expected_version: _Version
    title: _Title
    body: _Body
    confirmed: StrictBool


class FeedbackCommand(_Command):
    kind: Literal['proposal', 'approved', 'changes_requested']
    note: _Note


def _owner(request: Request) -> str:
    user = getattr(request.state, 'console_user', None)
    if not user or 'owner' not in user['roles']:
        raise HTTPException(403, '只有所有者可管理合作项目')
    return user['id']


def _partner(request: Request) -> str:
    user = getattr(request.state, 'partner_user', None)
    if not user or user['roles'] != [PARTNER_ROLE]:
        raise HTTPException(401, '请先登录合作工作区')
    return user['id']


def install_collaboration(app, auth: ConsoleAuthStore | None, path: Path):
    if auth is None:
        return

    @lru_cache(maxsize=1)
    def store():
        return CollaborationStore(path)

    @app.exception_handler(CollaborationError)
    async def collaboration_error(request, exc):
        return JSONResponse({'detail': {'code': exc.code, 'message': str(exc)}}, status_code=exc.status,
                            headers={'Cache-Control': 'no-store'})

    portal = APIRouter(prefix=PARTNER_PATH, include_in_schema=False)
    admin = APIRouter(prefix='/internal/collaboration', dependencies=[Depends(_owner)])

    @app.get('/collaboration/', include_in_schema=False)
    def portal_page():
        return FileResponse(_ASSETS / 'index.html', media_type='text/html', headers=_PAGE_HEADERS)

    @app.get('/collaboration/portal.css', include_in_schema=False)
    def portal_styles():
        return FileResponse(_ASSETS / 'portal.css', media_type='text/css', headers=_PAGE_HEADERS)

    @app.get('/collaboration/portal.js', include_in_schema=False)
    def portal_script():
        return FileResponse(_ASSETS / 'portal.js', media_type='text/javascript', headers=_PAGE_HEADERS)

    @portal.get('/session')
    async def session(request: Request):
        value = await scoped_session(auth, request.cookies.get(PARTNER_COOKIE), partner=True)
        return JSONResponse({'data': {'authenticated': bool(value), **(value or {})}},
                            headers={'Cache-Control': 'no-store'})

    @portal.post('/login')
    async def login(request: Request):
        return await login_response(request, auth, origin=partner_origin(request), partner=True)

    @portal.post('/logout', dependencies=[Depends(_partner)])
    async def logout(request: Request):
        await run_in_threadpool(auth.logout, request.cookies[PARTNER_COOKIE])
        response = JSONResponse({'data': {'authenticated': False}})
        response.delete_cookie(PARTNER_COOKIE, path=PARTNER_PATH, httponly=True, samesite='strict')
        return response

    @portal.get('/projects')
    def partner_projects(member: Annotated[str, Depends(_partner)]):
        return {'data': store().projects(member)}

    @portal.get('/projects/{project_id}')
    def partner_project(project_id: UUID, member: Annotated[str, Depends(_partner)]):
        return {'data': store().project(str(project_id), member)}

    @portal.get('/projects/{project_id}/deliveries/{delivery_id}/versions/{version}')
    def partner_delivery(project_id: UUID, delivery_id: UUID, version: int, member: Annotated[str, Depends(_partner)]):
        if not 1 <= version <= 2_147_483_647:
            raise HTTPException(404, '找不到共享版本')
        return {'data': store().delivery(str(project_id), str(delivery_id), version, member)}

    @portal.post('/projects/{project_id}/deliveries/{delivery_id}/versions/{version}/feedback')
    def partner_feedback(project_id: UUID, delivery_id: UUID, version: int, body: FeedbackCommand,
                         member: Annotated[str, Depends(_partner)]):
        if not 1 <= version <= 2_147_483_647:
            raise HTTPException(404, '找不到共享版本')
        if body.kind != 'approved' and not body.note:
            raise HTTPException(422, '请填写反馈内容')
        return {'data': store().feedback(str(project_id), str(delivery_id), version, body.kind, body.note, member)}

    @admin.get('/identities')
    def partner_identities():
        return {'data': [{key: user[key] for key in ('id', 'username', 'active')}
                         for user in auth.list_users() if user['roles'] == [PARTNER_ROLE]]}

    @admin.get('/projects')
    def projects():
        return {'data': store().projects()}

    @admin.post('/projects')
    def create_project(body: ProjectCommand, owner: Annotated[str, Depends(_owner)]):
        return {'data': store().create_project(str(body.id), body.name, owner)}

    @admin.get('/projects/{project_id}')
    def project(project_id: UUID):
        return {'data': store().project(str(project_id))}

    @admin.put('/projects/{project_id}/members/{member_id}')
    def membership(project_id: UUID, member_id: UUID, body: MembershipCommand, owner: Annotated[str, Depends(_owner)]):
        identifier = str(member_id)
        if body.role is not None and not any(
                user['id'] == identifier and user['active'] and user['roles'] == [PARTNER_ROLE] for user in auth.list_users()):
            raise HTTPException(404, '找不到启用的合作身份')
        return {'data': store().set_membership(str(project_id), identifier, body.role, body.expected_version, owner)}

    @admin.put('/projects/{project_id}/deliveries/{delivery_id}')
    def share(project_id: UUID, delivery_id: UUID, body: ShareCommand, owner: Annotated[str, Depends(_owner)]):
        if body.confirmed is not True:
            raise HTTPException(422, '请确认可对项目成员共享此稿件')
        return {'data': store().share(str(project_id), str(delivery_id), body.expected_version, body.title, body.body, owner)}

    @admin.get('/projects/{project_id}/deliveries/{delivery_id}/versions/{version}')
    def delivery(project_id: UUID, delivery_id: UUID, version: int):
        if not 1 <= version <= 2_147_483_647:
            raise HTTPException(404, '找不到共享版本')
        return {'data': store().delivery(str(project_id), str(delivery_id), version)}

    app.include_router(portal)
    app.include_router(admin)
