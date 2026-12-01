"""Credential-excluding business exchange; full delivery recovery is offline.

Owner: team/operations. Never reads profiles, identity stores or environment files.
"""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from urllib.parse import parse_qsl, urlsplit

MAX_BACKUP_BYTES = 128 * 1024 * 1024
COLLECTIONS = ('tasks', 'accounts', 'contents', 'inbox')
SETTINGS = {'runMode', 'toggles', 'xhsInboxAccountId', 'inboxAccountId', 'writingStyle',
            'supportKnowledge', 'supportKnowledgeHistory', 'supportKnowledgeCore', 'supportTone', 'supportStrategy'}
EDITORIAL_SETTINGS = {'writingStyle', 'supportKnowledge', 'supportKnowledgeHistory', 'supportKnowledgeCore', 'supportTone'}
PUBLICATION_FIELDS = {'deliveries', 'platformPostId', 'publishedAt', 'submittedAt', 'externalId', 'publishedUrl'}
PUBLICATION_STATUSES = {'published', 'submitted', 'dispatching', 'outcome_unknown', 'verified', 'verification_required', 'publish_submitted', 'submitted_unknown', 'submitting_publish'}
EXCLUDED = ['browser_sessions', 'console_identities', 'service_configuration', 'media_files']
_SENSITIVE = re.compile(r'password|passwd|secret|cookie|authorization|credential|privatekey|apikey|accesstoken|refreshtoken|csrftoken|sessiontoken|sessionid|signature', re.I)
_URL = re.compile(r'https?://[^\s<>"\']+')


class BusinessBackupError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def digest(value):
    return sha256(canonical(value)).hexdigest()


def sensitive_key(key):
    normalized = re.sub(r'[^a-z0-9]', '', key.lower())
    return normalized in {'token', 'key', 'auth', 'jwt', 'session', 'headers', 'browserprofile', 'storagestate'} or normalized.endswith(('token','tokens')) or normalized.startswith(('oauth','bearer')) or bool(_SENSITIVE.search(normalized))


def redact(value, *, depth=0):
    if depth > 50:
        raise BusinessBackupError('BACKUP_INVALID', '业务数据嵌套层级过深')
    if isinstance(value, dict):
        return {key: redact(item, depth=depth+1) for key, item in value.items() if isinstance(key, str) and not sensitive_key(key)}
    if isinstance(value, list):
        return [redact(item, depth=depth+1) for item in value]
    if isinstance(value, str):
        def safe_url(match):
            try:
                parsed = urlsplit(match.group())
                if parsed.username or parsed.password or any(sensitive_key(key) or key.lower() in {'code', 'sig', 'signed'} for key, _ in parse_qsl(parsed.query) + parse_qsl(parsed.fragment)):
                    return '[认证链接已省略]'
            except ValueError:
                return '[无效链接已省略]'
            return match.group()
        return _URL.sub(safe_url, value)
    return value


def validate_state(state):
    if not isinstance(state, dict) or not isinstance(state.get('settings'), dict):
        raise BusinessBackupError('BACKUP_INVALID', '备份需要业务集合与 settings 对象')
    for name in COLLECTIONS:
        rows = state.get(name)
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id'] for row in rows):
            raise BusinessBackupError('BACKUP_INVALID', f'{name} 需要非空字符串 id')
        if len({row['id'] for row in rows}) != len(rows):
            raise BusinessBackupError('BACKUP_INVALID', f'{name} 存在重复 id')
    try:
        if len(canonical(state)) > MAX_BACKUP_BYTES:
            raise BusinessBackupError('BACKUP_TOO_LARGE', '备份超过 128 MB')
    except (ValueError, TypeError, RecursionError) as exc:
        if isinstance(exc, BusinessBackupError):
            raise
        raise BusinessBackupError('BACKUP_INVALID', '备份包含无效 JSON 值') from exc


def export_business(state):
    validate_state(state)
    safe = redact({**{key: state[key] for key in COLLECTIONS},
                   'settings': {key: value for key, value in state['settings'].items() if key in SETTINGS}})
    return {'kind': 'workflow-business-export', 'format_version': 2,
            'exported_at': datetime.now(timezone.utc).isoformat(), 'state': safe, 'state_sha256': digest(safe),
            'excluded': EXCLUDED.copy()}


def read_business(payload):
    if not isinstance(payload, dict):
        raise BusinessBackupError('BACKUP_INVALID', '备份必须是 JSON 对象')
    version = payload.get('format_version')
    if version is not None and (type(version) is not int or version not in {1, 2}):
        raise BusinessBackupError('BACKUP_VERSION', '不支持此备份版本')
    if version == 2 and (set(payload) != {'kind','format_version','exported_at','state','state_sha256','excluded'} or not isinstance(payload.get('exported_at'),str) or payload.get('excluded') != EXCLUDED):
        raise BusinessBackupError('BACKUP_INVALID', '备份清单字段无效')
    state = payload.get('state') if 'state' in payload else payload
    validate_state(state)
    if version == 2 and (payload.get('kind') != 'workflow-business-export' or payload.get('state_sha256') != digest(state)):
        raise BusinessBackupError('BACKUP_CHECKSUM', '备份内容校验失败，未导入')
    return export_business(state)['state']


def protected_content(row):
    return row.get('status') in PUBLICATION_STATUSES or bool(row.get('requires_requery') or row.get('submission_started')) or any(row.get(key) for key in PUBLICATION_FIELDS)


def merge_drafts(current, incoming):
    """Merge only drafts; a JSON exchange must never recreate delivery authority."""
    validate_state(incoming)
    if any(protected_content(row) for row in incoming['contents']):
        raise BusinessBackupError('BACKUP_OFFLINE_REQUIRED', '备份包含投递历史，请使用完整离线恢复以保留防重复记录')
    result = deepcopy(current) if current else {**{name: [] for name in COLLECTIONS}, 'settings': {}}
    validate_state(result)
    for name in COLLECTIONS:
        rows = {row['id']: row for row in result[name]}
        for item in incoming[name]:
            row = deepcopy(item)
            old = rows.get(row['id'])
            if name != 'contents' and old is not None:
                continue
            if name == 'contents':
                if old is not None and (old.get('approval') or protected_content(old)):
                    raise BusinessBackupError('BACKUP_PROTECTED', '不能用普通导入覆盖已有审批或投递记录')
                row.pop('approval', None)
                row['status'] = 'review'
            elif name == 'accounts':
                row['status'] = 'pending'
                row['health'] = '恢复后需重新登录核对'
            if old is None:
                result[name].append(row)
            else:
                result[name][result[name].index(old)] = row
            rows[row['id']] = row
    for key in EDITORIAL_SETTINGS & incoming['settings'].keys():
        result['settings'][key] = deepcopy(incoming['settings'][key])
    return result
