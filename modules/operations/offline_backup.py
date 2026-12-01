"""Allowlisted offline recovery snapshots; never inspect authentication stores.

Owner: team/operations. Caller must stop all services and browser Workers first.
"""
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import time
from uuid import uuid4

from .business_backup import canonical, export_business, redact, BusinessBackupError
from .policy import OperationsPolicyStore
from packages.contracts.browser_media import BACKUP_IMAGE_HASHES, checked_image_hashes

# Compatibility alias for existing offline-backup callers.
from packages.contracts.workspace_persistence import WORKSPACE_DATABASE_TABLES as DATABASES

SOURCE_LIBRARY_KNOWLEDGE_TABLES = {
    'entities','claims','evidences','entity_claims','claim_evidences','knowledge_commands','knowledge_events',
    'knowledge_cores','knowledge_core_versions','knowledge_conflict_sets','knowledge_core_commands',
}
LEGACY_DATABASE_TABLES = {
    'source-library.sqlite3': DATABASES['source-library.sqlite3'] - SOURCE_LIBRARY_KNOWLEDGE_TABLES,
    'topic-intelligence.sqlite3': DATABASES['topic-intelligence.sqlite3'] - {
        'topic_briefs', 'topic_brief_commands', 'topic_brief_events',
        'topic_editorial_plans', 'topic_editorial_commands', 'topic_editorial_audit',
    },
}
FIXED = {'workflow-state.json', 'operations-policy.json', 'pilot-runs.json'} | DATABASES.keys()
JOB_FIELDS = {'job_id', 'account_key', 'account_id', 'platform', 'content_id', 'target', 'status',
              'submission_started', 'submission_not_attempted', 'launch_not_started', 'requires_requery',
              'external_id', 'published_url', 'submitted_at', 'verified_at', 'verification_source',
              'confirmation', 'error_code', 'started_at', 'updated_at', 'attempt_id', 'operations_policy_revision', 'runtime_mode',
              'browser_context_closed','resource_task_finished'}
EXCLUDED = ['browser_sessions', 'console_identities', 'service_configuration', 'raw_logs_and_screenshots', 'command_queues', 'media_files']


def fail(message):
    raise BusinessBackupError('OFFLINE_BACKUP_INVALID', message)


def _no_links(path, boundary):
    if not path.is_relative_to(boundary):
        fail('路径超出指定目录')
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, 'is_junction', lambda: False)():
            fail('备份和恢复不接受链接或目录联接')
        if part == boundary:
            break


def _allowed(name):
    if not isinstance(name, str) or '\\' in name or ':' in name:
        return False
    parts = PurePosixPath(name).parts
    if not parts or PurePosixPath(name).as_posix() != name or PurePosixPath(name).is_absolute() or any(part in {'.', '..'} or not re.fullmatch(r'[\w.-]+', part) or part.endswith(('.', ' ')) or re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?', part, re.I) for part in parts):
        return False
    return name in FIXED or len(parts) == 4 and parts[0] == 'platform-browser-jobs' and parts[-1] in {'job.json', 'status.json'} or len(parts) == 2 and parts[0] == 'xhs-launches' and parts[-1].endswith('.json')


def _sources(root):
    local = root / '.local'
    _no_links(local, root)
    paths = []
    for name in sorted(FIXED):
        path = local / name
        _no_links(path, root)
        if path.exists():
            if not path.is_file(): fail('业务文件路径不是普通文件')
            paths.append(path)
    jobs = local / 'platform-browser-jobs'
    _no_links(jobs, root)
    if jobs.exists():
        for platform in jobs.iterdir():
            _no_links(platform, root)
            if not platform.is_dir(): continue
            for directory in platform.iterdir():
                _no_links(directory, root)
                if not directory.is_dir(): continue
                for leaf in ('job.json', 'status.json'):
                    path = directory / leaf
                    _no_links(path, root)
                    if path.is_file(): paths.append(path)
    launches = local / 'xhs-launches'
    _no_links(launches, root)
    if launches.exists():
        for path in launches.glob('*.json'):
            _no_links(path, root)
            if path.is_file(): paths.append(path)
    if len(paths) > 10000: fail('恢复文件数量超过本机备份限制')
    if any(not _allowed(path.relative_to(local).as_posix()) for path in paths):
        fail('业务路径不在固定白名单内')
    return paths


def _hash(path):
    with path.open('rb') as handle:
        result = sha256()
        while chunk := handle.read(1024 * 1024):
            result.update(chunk)
        return result.hexdigest()


def _source_signature(root):
    signature = {}
    for path in _sources(root):
        signature[path.relative_to(root / '.local').as_posix()] = _hash(path)
        if path.suffix == '.sqlite3':
            wal = path.with_name(path.name + '-wal')
            _no_links(wal, root)
            signature[path.relative_to(root / '.local').as_posix() + '-wal'] = _hash(wal) if wal.exists() else None
    return signature


def offline_source_signature(root):
    """Fingerprint the same allowlisted business sources as the offline backup."""
    return _source_signature(Path(root).resolve())


def _check_database(path, name):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            fail('业务数据库完整性检查失败')
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if tables != DATABASES[name] and tables != LEGACY_DATABASE_TABLES.get(name):
            fail('数据库表不符合已登记的业务存储结构')


def _write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as handle:
        handle.write(canonical(value));handle.flush();os.fsync(handle.fileno())


def _new_stage(destination):
    destination = Path(destination).absolute()
    _no_links(destination, Path(destination.anchor))
    if destination.exists(): fail('目标已存在，请指定新的空目录路径')
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = destination.with_name('.' + destination.name + '.pending-' + uuid4().hex)
    stage.mkdir()
    return destination, stage


def create_offline_backup(root, destination, *, offline=False, browser_image_references=None):
    if not offline: fail('必须先停止服务和 Worker，并显式指定离线模式')
    root = Path(root).resolve()
    local = root / '.local'
    _no_links(local / 'operations-policy.json', root)
    if not (local / 'workflow-state.json').is_file() or not (local / 'operations-policy.json').is_file():
        fail('缺少业务状态或运营策略，不能创建完整恢复包')
    if not OperationsPolicyStore(local / 'operations-policy.json').get()['emergency_stop']:
        fail('备份前必须保持全局停止')
    before = _source_signature(root)
    if Path(destination).absolute().is_relative_to(local):
        fail('备份目标需位于源工作区的 .local 目录之外')
    destination, stage = _new_stage(destination)
    pending_images = dict(browser_image_references or {})
    entries = []
    for source in _sources(root):
        name = source.relative_to(local).as_posix()
        target = stage / 'data' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name in DATABASES:
            _check_database(source, name)
            deadline = time.monotonic() + 10
            def progress(*_):
                if time.monotonic() > deadline: fail('数据库备份超时，请核对服务已停止')
            with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as src, closing(sqlite3.connect(target)) as dst:
                src.backup(dst, pages=128, progress=progress, sleep=.05)
            _check_database(target, name)
        else:
            value = json.loads(source.read_text(encoding='utf-8'))
            if not isinstance(value, dict): fail('业务记录不是 JSON 对象')
            if name == 'workflow-state.json':
                value = {**{key: value.get(key) for key in ('revision', 'updated_at')}, 'state':export_business(value.get('state'))['state']}
            elif name == 'operations-policy.json':
                value = OperationsPolicyStore(source).get()
            elif name == 'pilot-runs.json':
                if value.get('schema_version') != 1 or not isinstance(value.get('runs'), list):
                    fail('试点计划格式无效')
                value = redact({'schema_version': 1, 'runs': value['runs']})
            else:
                projection = pending_images.pop(name, None)
                value = redact({key: item for key, item in value.items() if key in JOB_FIELDS})
                if projection is not None:
                    job_id, account, hashes = projection
                    if (value.get('job_id') != job_id or value.get('account_key') != account
                            or value.get('target') != 'publish'):
                        fail('浏览器配图指纹与恢复回执身份不一致')
                    try:
                        value[BACKUP_IMAGE_HASHES] = checked_image_hashes(hashes)
                    except ValueError as exc:
                        fail(str(exc))
            _write_json(target, value)
        entries.append({'path': name, 'bytes': target.stat().st_size, 'sha256': _hash(target)})
    if pending_images: fail('浏览器配图缺少对应的恢复回执')
    if before != _source_signature(root): fail('备份期间源数据发生变化，结果未提交，请停止所有写入后重试')
    manifest = {'kind':'workflow-offline-recovery','format_version':1,'created_at':datetime.now(timezone.utc).isoformat(),
                'files':entries,'missing_optional':sorted(FIXED - {row['path'] for row in entries}), 'excluded':EXCLUDED}
    _write_json(stage / 'manifest.json', manifest)
    stage.rename(destination)
    return manifest


def restore_offline_backup(backup, destination):
    backup = Path(backup).absolute()
    _no_links(backup, Path(backup.anchor))
    manifest_path = backup / 'manifest.json'
    _no_links(manifest_path, backup)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if not isinstance(manifest, dict) or manifest.get('kind') != 'workflow-offline-recovery' or type(manifest.get('format_version')) is not int or manifest['format_version'] != 1:
        fail('恢复包类型或版本不受支持')
    if set(manifest) != {'kind','format_version','created_at','files','missing_optional','excluded'} or not isinstance(manifest['created_at'],str) or manifest['excluded'] != EXCLUDED or not isinstance(manifest['missing_optional'],list) or any(not isinstance(name,str) or name not in FIXED for name in manifest['missing_optional']):
        fail('恢复清单字段不符合业务备份契约')
    entries = manifest.get('files')
    if not isinstance(entries, list) or not 2 <= len(entries) <= 10000:
        fail('恢复清单文件数量无效')
    names = [row.get('path') for row in entries if isinstance(row, dict)]
    if len(names) != len(entries) or any(not _allowed(name) for name in names) or len({name.casefold() for name in names}) != len(names) or not {'workflow-state.json','operations-policy.json'} <= set(names):
        fail('恢复清单包含非法、重复或缺失的路径')
    for row in entries:
        if set(row) != {'path','bytes','sha256'} or not isinstance(row.get('sha256'),str) or not re.fullmatch('[0-9a-f]{64}',row['sha256']):
            fail('恢复文件清单字段无效')
        source = backup / 'data' / row['path']
        _no_links(source, backup)
        if not source.is_file() or type(row.get('bytes')) is not int or source.stat().st_size != row['bytes'] or _hash(source) != row.get('sha256'):
            fail('恢复文件校验失败')
        if row['path'] in DATABASES: _check_database(source, row['path'])
    destination, stage = _new_stage(destination)
    for row in entries:
        target = stage / '.local' / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(backup / 'data' / row['path'], target)
        if _hash(target) != row['sha256']: fail('复制期间恢复文件发生变化')
    policy = OperationsPolicyStore(stage / '.local/operations-policy.json')
    stopped = policy.get()
    stopped.update(emergency_stop=True, emergency_stop_reason='离线恢复完成，需核对历史投递与登录后显式恢复', allow_browser_submit=False, allow_browser_reply=False)
    stopped['automation_controls']['continuous_publish_enabled'] = False
    for account in (stopped.get('reply_controls') or {}).get('accounts', {}).values(): account['enabled'] = False
    policy.replace(stopped, actor_id='offline-restore')
    state_path = stage / '.local/workflow-state.json'
    record = json.loads(state_path.read_text(encoding='utf-8'))
    state = export_business(record.get('state'))['state']
    for account in state['accounts']:
        account.update(status='pending', health='离线恢复后需重新登录核对')
    state['settings']['runMode'] = 'manual_export'
    state['settings'].pop('operationsPolicy', None)
    record.update(state=state, revision=uuid4().hex, updated_at=datetime.now(timezone.utc).isoformat())
    state_path.write_bytes(canonical(record))
    _write_json(stage / '.local/restore-review.json', {'restored_at':datetime.now(timezone.utc).isoformat(),
        'backup_created_at':manifest.get('created_at'), 'requires_review':True,'excluded':EXCLUDED,
        'note':'未恢复媒体文件、服务配置、用户或浏览器登录；未知投递和回复事实保持原样，不要重发。'})
    stage.rename(destination)
    return {'file_count':len(entries),'emergency_stop':True,'requires_review':True,'excluded':EXCLUDED}
