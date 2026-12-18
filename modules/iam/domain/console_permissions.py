"""Pure console authorization rules, including bulk snapshot field boundaries."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import re
from collections.abc import Mapping

from .models import PERMISSIONS


class ConsolePermissionError(ValueError):
    code = 'CONSOLE_FORBIDDEN'


def has_permission(user: Mapping, permission: str) -> bool:
    # Recompute from server-bound roles, never accept a client permission list.
    roles = user.get('roles', [])
    return 'owner' in roles or any(permission in PERMISSIONS.get(role, ()) for role in roles)


def require_permission(user: Mapping, permission: str) -> None:
    if not has_permission(user, permission):
        raise ConsolePermissionError('当前身份没有执行此操作的权限')


def require_route(user: Mapping, method: str, path: str) -> None:
    if method in {'GET', 'HEAD'}:
        require_permission(user, 'resource:read')
        return
    if path == '/internal/console/state' and method == 'PUT':
        if not any(has_permission(user, p) for p in ('resource:write', 'approval:review')):
            raise ConsolePermissionError('当前身份只有查看权限')
        return
    if path in {'/internal/operations/guard', '/internal/console/backups:export'}:
        permission = 'resource:read'
    elif method == 'POST' and re.fullmatch(r'/internal/media/assets/[^/]+:download-ticket',path):
        permission = 'resource:read'
    elif method == 'POST' and re.fullmatch(r'/internal/media/assets/[^/]+:restore', path):
        permission = 'media:restore'
    elif re.fullmatch(r'/internal/media/drafts/[^/]+:register|/internal/media/assets/[^/]+:(?:retain|release-retention)',path):
        permission = 'resource:write'
    elif path in {'/internal/terminology/memory:suggest', '/internal/terminology/check'}:
        permission = 'resource:read'
    elif re.fullmatch(r'/internal/content/drafts/[^/]+/revisions', path) and method in {'GET', 'HEAD'}:
        permission = 'resource:read'
    elif path in {'/internal/terminology/glossaries', '/internal/terminology/memory'}:
        permission = 'approval:review'
    elif path=='/internal/operations/emergency-stop' or re.fullmatch(r'/internal/operations/accounts/[^/]+/(?:pause|resume)',path):
        permission = 'operation:run'
    elif re.fullmatch(r'/internal/operations/browser-recovery/[^/]+:confirm', path):
        permission = 'publish:execute'
    elif re.fullmatch(r'/internal/operations/browser-scheduling/[^/]+:release', path):
        permission = 'publish:execute'
    elif path == '/internal/hotspots:run' or re.fullmatch(r'/internal/hotspots/[^/]+:(?:reject|publish|cover|expand)', path) or re.fullmatch(r'/internal/hotspots/accounts/[^/]+:open', path):
        # Editors own the hotspot desk; `publish:execute` is owner/operator only.
        permission = 'resource:write'
    elif re.fullmatch(r'/internal/content/impact-tracking/cases(?:/[^/:]+:(?:scan|link)|/[^/]+/items/[^/]+:resolve)?', path):
        permission = 'approval:review'
    elif re.fullmatch(r'/internal/content/owned-site/[^/]+/(?:approve|withdraw)', path):
        permission = 'approval:review'
    elif re.fullmatch(r'/internal/(?:platforms/[^/]+/(?:browser:open|publish(?::prepare|:status)?)|xhs/accounts/[^/]+/browser:open|content/queue(?::tick|/[^/]+:cancel)?)', path):
        permission = 'publish:execute'
    elif path == '/internal/support/knowledge-cores:build':
        permission = 'approval:review'
    elif path in {'/internal/support/replies:generate', '/internal/support/douyin/comments:check',
                  '/internal/content/performance', '/internal/content/performance:import', '/internal/content/owned-site/export'} or re.fullmatch(
                    r'/internal/content/(?:costs/[^/]+(?:/[^/]+:void)?|publishing-experiments(?:/[^/]+/(?:stop|conclude))?)', path):
        permission = 'operation:run'
    elif re.fullmatch(r'/internal/content/sources/snapshots/[^/]+:(?:mark_usable|expire|revoke|block)',path) or re.fullmatch(r'/internal/content/sources/snapshots/[^/]+/rights/[^/]+:(?:verify|expire|revoke|hold_complaint)',path):
        permission = 'approval:review'
    elif re.fullmatch(r'/internal/content/source-collections/subscriptions/[^/]+:enable',path):
        permission = 'approval:review'
    elif re.fullmatch(r'/internal/content/source-collections/subscriptions/[^/]+:run',path):
        permission = 'operation:run'
    elif path=='/internal/content/source-collections/subscriptions' or re.fullmatch(r'/internal/content/source-collections/subscriptions/[^/]+(?::pause|/runs)?',path):
        permission = 'resource:write'
    elif re.fullmatch(r'/internal/content/studio/editorial/(?:columns(?:/[^/]+)?|series(?:/[^/]+(?:/episodes(?:/\d+/[^/]+:remove)?)?)?)', path):
        permission = 'resource:write'
    elif path=='/internal/content/sources' or re.fullmatch(r'/internal/content/sources/[^/]+/snapshots',path) or re.fullmatch(r'/internal/content/sources/snapshots/[^/]+(?::quarantine|/rights)',path):
        permission = 'resource:write'
    elif re.fullmatch(r'/internal/content/studio/experiments/[^:]+:run', path):
        permission = 'operation:run'
    elif re.fullmatch(r'/internal/topic-pool/families(?:/[^/]+(?:/candidates)?)?|/internal/topic-pool/candidates/[^/]+(?::archive)?',path):
        permission = 'resource:write'
    elif re.fullmatch(r'/internal/topic-opportunities/[^/]+:shortlist',path):
        permission = 'approval:review'
    elif path in {'/internal/topic-opportunities:score','/internal/topic-opportunities:score-family'} or re.fullmatch(r'/internal/topic-opportunities/[^/]+:(?:reject|defer|expire|resume|schedule|override)',path):
        permission = 'resource:write'
    elif path == '/internal/topic-briefs' or re.fullmatch(r'/internal/topic-briefs/[^/]+:supersede', path):
        permission = 'resource:write'
    elif re.fullmatch(r'/internal/topic-briefs/[^/]+:(?:ground|lock)', path) or re.fullmatch(r'/v1/topic-briefs/[^/]+/approve', path):
        permission = 'approval:review'
    elif re.fullmatch(r'/internal/content/(?:studio:(?:source-preview|generate|fact-review|contributions|experiments|assemble-motion-video|assemble-video|quality-check|import-narration)|studio/(?:experiments(?:/[^/]+/versions/\d+)?|jobs(?:/[^/]+:(?:resume|imported))?|recordings|recording-renders(?:/[^/]+:resume)?)|drafts:generate|production-backlog)', path):
        permission = 'resource:write'
    elif re.fullmatch(r'/internal/operations/pilot-runs/[^/]+/(?:review|expansion/decisions)', path):
        permission = 'approval:review'
    elif re.fullmatch(r'/internal/operations/pilot-runs(?:/[^/]+(?::(?:start|stop|complete)|/items|/expansion/(?:plan|weeks/[1-4]))?)?', path):
        permission = 'operation:run'
    else:
        # New mutations and privileged configuration stay closed by default.
        permission = 'identity:create'
    require_permission(user, permission)


_PUBLICATION_FIELDS = {'deliveries', 'platformPostId', 'publishedAt', 'submittedAt', 'externalId', 'publishedUrl'}
_PUBLICATION_STATUSES = {'published', 'submitted', 'dispatching', 'outcome_unknown', 'verified'}


def _rows(value, field):
    if value is None:
        return {}
    if not isinstance(value, list) or any(not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id'] for row in value):
        raise ConsolePermissionError(f'{field} 需要唯一的非空字符串 id')
    rows = {row['id']: row for row in value}
    if len(rows) != len(value):
        raise ConsolePermissionError(f'{field} 存在重复 id')
    return rows


def _editorial(row):
    return {key: value for key, value in row.items() if key not in _PUBLICATION_FIELDS | {
        'approval', 'status', 'updated', 'editorialRevision',
    }}


def _review_basis_only(before, after):
    """Allow the existing review dialog's rights basis fields, not arbitrary edits."""
    left, right = deepcopy(_editorial(before)), deepcopy(_editorial(after))
    for row in (left, right):
        if isinstance(row.get('sourceRecord'), dict):
            row['sourceRecord'].pop('rights_basis', None)
            row['sourceRecord'].pop('rights_status', None)
        if isinstance(row.get('quality'), dict):
            row['quality'].pop('source_rights_ready', None)
            row['quality']['risk_flags'] = [flag for flag in row['quality'].get('risk_flags', []) if flag != 'source_rights_review']
    return left == right


def authorize_snapshot(before: Mapping | None, after: Mapping, user: Mapping, *, now: datetime | None = None) -> dict:
    """Validate and normalize inside the existing revision/write lock."""
    before = before or {}
    result = deepcopy(dict(after))
    previous, proposed = _rows(before.get('contents'), 'contents'), _rows(result.get('contents'), 'contents')
    old_settings, new_settings = before.get('settings', {}), result.get('settings', {})
    if not isinstance(old_settings, dict) or not isinstance(new_settings, dict):
        raise ConsolePermissionError('settings 必须是对象')
    preferences = {'apiBase', 'runMode', 'toggles', 'xhsInboxAccountId'}
    if {k: v for k, v in old_settings.items() if k not in preferences} != {k: v for k, v in new_settings.items() if k not in preferences}:
        require_permission(user, 'resource:write')
    for field in set(before) | set(result):
        if before.get(field) == result.get(field) or field in {'contents', 'settings'}:
            continue
        if field == 'accounts':
            old, new = _rows(before.get(field), field), _rows(result.get(field), field)
            # Login status and health text are UI projections, not account authority.
            stripped = lambda rows: {key: {k: v for k, v in row.items() if k not in {'status', 'health'}} for key, row in rows.items()}
            if stripped(old) != stripped(new):
                require_permission(user, 'operation:run')
        elif field == 'tasks':
            require_permission(user, 'resource:write')
        elif field == 'inbox':
            require_permission(user, 'operation:run')
        else:
            require_permission(user, 'identity:create')
    for identifier in set(previous) | set(proposed):
        old, new = previous.get(identifier, {}), proposed.get(identifier, {})
        if old == new:
            continue
        if not new:
            require_permission(user, 'resource:write')
            if old.get('approval') or any(old.get(key) for key in _PUBLICATION_FIELDS) or old.get('status') in _PUBLICATION_STATUSES:
                raise ConsolePermissionError('有审批或发布记录的内容不能通过整份状态保存删除')
            continue
        if any((old.get(key) or None) != (new.get(key) or None) for key in _PUBLICATION_FIELDS) or (old.get('status') != new.get('status') and (old.get('status') in _PUBLICATION_STATUSES or new.get('status') in _PUBLICATION_STATUSES)):
            require_permission(user, 'publish:execute')
        changed = _editorial(old) != _editorial(new)
        approval_added = bool(new.get('approval')) and (new.get('approval') != old.get('approval') or (new.get('status') == 'ready' and old.get('status') != 'ready'))
        if approval_added:
            require_permission(user, 'approval:review')
            if not old or old.get('status') not in {'review', 'ready'} or not _review_basis_only(old, new):
                raise ConsolePermissionError('请先保存内容，再单独执行审核')
            approval = new['approval']
            if not isinstance(approval, dict) or new.get('status') != 'ready' or not all(approval.get(key) is True for key in ('facts_checked', 'style_checked', 'rights_checked', 'media_checked')) or not isinstance(approval.get('platforms'), list) or not approval['platforms'] or any(not isinstance(p, str) or not p for p in approval['platforms']):
                raise ConsolePermissionError('审核记录不完整')
            new['approval'] = {key: approval[key] for key in ('facts_checked', 'style_checked', 'rights_checked', 'media_checked', 'platforms')}
            new['approval'].update(reviewedAt=(now or datetime.now(timezone.utc)).isoformat(), reviewedBy=user['id'], reviewerUsername=user['username'])
        else:
            if changed or not old:
                require_permission(user, 'resource:write')
                new.pop('approval', None)
                if new.get('status') == 'ready':
                    new['status'] = 'review'
            elif old.get('approval') != new.get('approval'):
                require_permission(user, 'resource:write')
                if new.get('status') == 'ready':
                    new['status'] = 'review'
            if new.get('status') == 'ready' and not old.get('approval'):
                raise ConsolePermissionError('内容需经过审核才能进入可发布状态')
        if old.get('status') != new.get('status') and not approval_added and new.get('status') not in _PUBLICATION_STATUSES:
            require_permission(user, 'resource:write')
            new.pop('approval', None)
    return result
