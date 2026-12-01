"""Account-scoped launcher and scheduler for the local Douyin comment worker."""
from __future__ import annotations
from datetime import datetime, timezone
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
from modules.operations import OperationsPolicyStore
from modules.support.browser_reply_store import BrowserReplyStore


class CommentJobError(ValueError):
    pass


def worker_error_summary(error, phase):
    """Expose actionable failure categories without authenticated URLs or raw logs."""
    message=str(error)
    network=re.search(r'net::(ERR_[A-Z_]+)',message)
    if network: code,reason=network.group(1),'平台页面连接失败'
    elif 'ProcessSingleton' in message or 'user data directory is already in use' in message:
        code,reason='BROWSER_PROFILE_BUSY','专用浏览器会话正在被其他任务使用'
    elif 'has been closed' in message:
        code,reason='BROWSER_CLOSED','浏览器或页面在检查过程中关闭'
    elif 'Timeout' in type(error).__name__ or 'Timeout' in message:
        code,reason='PAGE_TIMEOUT','等待平台页面超时'
    else: code,reason='BROWSER_CHECK_FAILED','平台页面检查未完成'
    return {'reason':reason,'error_code':code,'phase':phase}


def read_state(root):
    return json.loads((root / '.local/workflow-state.json').read_text(encoding='utf-8'))['state']


def store_for(root):
    return BrowserReplyStore(root / '.local/support-browser/replies.sqlite3')


def targets_for(state, policy, account_id):
    account = next((a for a in state.get('accounts', []) if a.get('id') == account_id and a.get('platform') == '抖音'), None)
    if not account: raise CommentJobError('找不到对应抖音账号')
    config = policy.get('reply_controls', {}).get('accounts', {}).get(account_id, {})
    selected = config.get('content_ids', [])
    if not config.get('enabled') or not selected: raise CommentJobError('请先开启该账号并选择要管理的已发布作品')
    targets = []
    for content_id in selected[:5]:
        content = next((c for c in state.get('contents', []) if c.get('id') == content_id), None)
        if not content: raise CommentJobError('作品已移除，请重新选择')
        delivery = (content.get('deliveries') or {}).get('抖音', {})
        if delivery.get('accountId') != account_id or delivery.get('status') != 'verified':
            raise CommentJobError('只能自动回复该账号已经回查成功的作品')
        video_id = str(delivery.get('externalId') or content.get('platformPostId') or '')
        if not video_id.isdigit(): raise CommentJobError('作品缺少已核实的抖音视频 ID')
        variant = next((v for v in content.get('variants', []) if v.get('platform') == '抖音'), {})
        targets.append({'content_id': content_id, 'video_id': video_id, 'title': variant.get('title') or content.get('title')})
    return account, targets


def launch_comment_job(root: Path, account_id: str, *, api_base='http://127.0.0.1:8000'):
    state = read_state(root)
    policy_store = OperationsPolicyStore(root / '.local/operations-policy.json')
    account, targets = targets_for(state, policy_store.get(), account_id)
    for target in targets:
        guard = policy_store.guard(action='reply', account_key=account_id, state=state, content_id=target['content_id'])
        if not guard['allowed']: raise CommentJobError('；'.join(guard['reasons']))
    store = store_for(root)
    job_id = 'dy-comments-' + uuid4().hex[:12]
    if not store.start_job(job_id, account_id): raise CommentJobError('该账号已有评论任务正在运行')
    directory = root / '.local/support-browser' / job_id
    directory.mkdir(parents=True, exist_ok=True)
    command = {'job_id': job_id, 'account_id': account_id, 'targets': targets, 'api_base': api_base,'operations_policy_revision':policy_store.get()['revision']}
    (directory / 'command.json').write_text(json.dumps(command, ensure_ascii=False), encoding='utf-8')
    try:
        with (directory / 'worker.log').open('a', encoding='utf-8') as log:
            process = subprocess.Popen([sys.executable, str(root / 'scripts/douyin-comment-worker.py'), '--job', str(directory / 'command.json')], cwd=root, stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        store.update_job(job_id, 'running', pid=process.pid)
    except OSError:
        store.update_job(job_id, 'failed', {'reason': 'worker_launch_failed'})
        raise
    return {'job_id': job_id, 'account_id': account_id, 'status': 'running'}


def schedule_comment_jobs(root: Path, policy_store, *, api_base='http://127.0.0.1:8000'):
    policy = policy_store.get()
    if policy.get('emergency_stop') or not policy.get('allow_browser_reply'): return
    controls = policy.get('reply_controls') or {}
    store = store_for(root)
    store.recover_interrupted_jobs()
    jobs = store.jobs()
    now = datetime.now(timezone.utc)
    for account_id, config in controls.get('accounts', {}).items():
        if not config.get('enabled') or not config.get('content_ids'): continue
        if not policy_store.guard(action='reply', account_key=account_id)['allowed']: continue
        latest = next((job for job in jobs if job['account_id'] == account_id), None)
        if latest:
            # Login, risk, or account binding failures need an operator's explicit
            # check; do not repeatedly reopen blocked sessions in the background.
            if latest['status'] in {'running', 'launching', 'login_required', 'risk_paused', 'binding_failed'}: continue
            if (now - datetime.fromisoformat(latest['started_at'])).total_seconds() < controls.get('poll_interval_seconds', 1800): continue
        try: launch_comment_job(root, account_id, api_base=api_base)
        except (CommentJobError, OSError, ValueError): continue
