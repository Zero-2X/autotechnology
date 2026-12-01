"""Observed account safety states; no risk scoring or platform credential access."""
from datetime import datetime
import json
import sqlite3
from pathlib import Path

HEALTH_STATUSES = {'unknown','healthy','login_required','verification_required','restricted','paused'}
BLOCKED_HEALTH = {'login_required','verification_required','restricted','paused'}


class OperationBlocked(ValueError):
    pass


def observe_browser_health(root,account_key,status,reason):
    from .policy import OperationsPolicyStore
    path=Path(root)/'.local/operations-policy.json'
    if path.exists():
        OperationsPolicyStore(path).observe_health(account_key,status,reason=reason)


async def platform_risk_notice(page):
    """Read visible platform text, excluding editable and user-content regions."""
    try:
        text=await page.evaluate("""()=>[...document.body.querySelectorAll('*')].filter(n=>!n.children.length&&n.getClientRects().length&&!n.closest('textarea,input,[contenteditable="true"],[role="textbox"],[class*="comment-item"],[class*="post-content"],[class*="note-content"],[class*="video-desc"],[data-post-body]')).map(n=>n.innerText||'').join(' ')""")
    except Exception:
        return False
    return any(marker in str(text) for marker in ('检测到自动发布','操作太频繁','账号已被封禁','账号被限制','账号存在异常','检测到自动化操作'))


def ensure_browser_action(root, account_key, action, *, content_id='', development_direct=False, minimum_revision=0):
    from .policy import OperationsPolicyStore, OperationsPolicyError
    root=Path(root)
    try:
        if type(minimum_revision) is not int or minimum_revision<0:
            raise ValueError('任务中的规则版本无效')
        path=root/'.local/workflow-state.json'
        saved=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'state':{}}
        if not isinstance(saved,dict) or not isinstance(saved.get('state'),dict):
            raise ValueError('原内容状态格式无效')
        state=saved['state']
        if any(not isinstance(state.get(key,[]),list) for key in ('accounts','contents')):
            raise ValueError('原账号或内容列表格式无效')
        if minimum_revision>0 and content_id and (not isinstance(state,dict) or not any(isinstance(row,dict) and str(row.get('id'))==content_id for row in state.get('contents',[]))):
            raise ValueError('原内容状态已丢失，不能继续提交')
        queue_path=root/'.local/content-publish-queue.sqlite3'
        if queue_path.exists():
            from .content_queue import ContentQueue
            state=ContentQueue(queue_path).overlay(state)
        store=OperationsPolicyStore(root/'.local/operations-policy.json')
        if minimum_revision==0 and action in {'prepare_publish','scan'} and not store.path.exists():
            try:
                store.replace(store.get(),actor_id='local-launch')
            except OperationsPolicyError as exc:
                if exc.code!='POLICY_CONFLICT': raise
        result=store.guard(action=action,account_key=account_key,state=state,
            content_id=content_id,development_direct_publish=development_direct,minimum_revision=minimum_revision)
    except (OSError,ValueError,sqlite3.Error) as exc:
        raise OperationBlocked('运营规则或内容状态不可用，自动动作已停止') from exc
    if not result['allowed']:
        raise OperationBlocked('；'.join(result['reasons']))
    return result


def clean_health(value=None):
    value = {} if value is None else value
    if not isinstance(value, dict) or value.get('status','unknown') not in HEALTH_STATUSES or value.get('source','unknown') not in {'unknown','browser','operator'}:
        raise ValueError('账号观察状态无效')
    reason, observed, actor = value.get('reason',''),value.get('observed_at'),value.get('actor_id')
    if not isinstance(reason,str) or len(reason)>512 or actor is not None and (not isinstance(actor,str) or len(actor)>200):
        raise ValueError('账号状态原因或操作者无效')
    if observed is not None:
        if not isinstance(observed,str) or len(observed)>64:
            raise ValueError('账号观察时间无效')
        datetime.fromisoformat(observed.replace('Z','+00:00'))
    return {'status':value.get('status','unknown'),'reason':reason.strip(),'source':value.get('source','unknown'),'observed_at':observed,'actor_id':actor}


def health_report(policy, state):
    registered = {str(row['id']):row for row in state.get('accounts',[]) if isinstance(row,dict) and row.get('id')}
    records=[]
    for key in sorted(set(registered)|set(policy['accounts'])):
        account=registered.get(key,{})
        control=policy['accounts'].get(key,{})
        health=clean_health(control.get('health'))
        enabled=control.get('enabled',True)
        blocked=policy['emergency_stop'] or not enabled or health['status'] in BLOCKED_HEALTH or account.get('platform') in policy.get('manual_only_platforms',[])
        records.append({'account_id':key,'name':str(account.get('name') or key),'platform':account.get('platform'),
                        'enabled':enabled,'health':health,'actions_blocked':blocked,
                        'reply_enabled':bool((policy.get('reply_controls') or {}).get('accounts',{}).get(key,{}).get('enabled',False)),
                        'revision':policy['revision']})
    return {'revision':policy['revision'],'emergency_stop':policy['emergency_stop'],'emergency_stop_reason':policy['emergency_stop_reason'],
            'records':records,'events':policy.get('safety_events',[])}
