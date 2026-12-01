"""Resolve saved support knowledge by stable account ID for preview and send."""
from hashlib import sha256
import json
from packages.contracts.workspace_identity import LOCAL_ORG_ID
from modules.support.knowledge_evidence import load_bound_core

TONES = frozenset({'concise','friendly','professional'})
MAX_THREAD_HISTORY_MESSAGES = 10
MAX_THREAD_HISTORY_MESSAGE_CHARS = 2_000
MAX_THREAD_HISTORY_CHARS = 8_000


class SupportThreadContextError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def resolve_support_context(state, account_id):
    if not isinstance(account_id,str) or not account_id:
        raise ValueError('请选择客服知识所属账号')
    accounts=[a for a in state.get('accounts',[]) if isinstance(a,dict) and a.get('id')==account_id]
    if len(accounts)!=1 or accounts[0].get('status')=='demo':raise ValueError('找不到唯一的客服账号，请刷新账号列表')
    account=accounts[0]
    settings=state.get('settings',{})
    knowledge=str((settings.get('supportKnowledge') or {}).get(account_id) or '').strip()[:6000]
    tone=(settings.get('supportTone') or {}).get(account_id,'concise')
    if tone not in TONES:tone='concise'
    return {
        'account_id':account_id,'knowledge':knowledge,
        'knowledge_hash':sha256(knowledge.encode('utf-8')).hexdigest(),'tone':tone,
        'locale':str(account.get('locale') or '').strip(),
        'region':str(account.get('region') or account.get('market') or '').strip(),
        'product_version':str(account.get('product_version') or account.get('productVersion') or '').strip(),
    }


def _account_id_for_thread(state, thread):
    accounts = [row for row in state.get('accounts', []) if isinstance(row, dict)]

    def resolve(value, *, allow_name=False):
        if not isinstance(value, str) or not value.strip():
            return None
        candidate = value.strip()
        exact = [row for row in accounts if row.get('id') == candidate]
        if exact:
            return exact[0] if len(exact)==1 and exact[0].get('status')!='demo' else None
        if not allow_name:return None
        named = [row for row in accounts if row.get('name') == candidate and row.get('status')!='demo']
        if len(named)!=1:return None
        return resolve(named[0].get('id'))

    aliases=[value for value in (thread.get('accountId'),thread.get('account_id')) if value is not None and value!='']
    if any(not isinstance(value,str) or not value.strip() for value in aliases):
        raise SupportThreadContextError('SUPPORT_THREAD_ACCOUNT_UNBOUND','客服会话账号标识无效')
    aliases=[value.strip() for value in aliases if value.strip()]
    if len(set(aliases))>1:
        raise SupportThreadContextError('SUPPORT_THREAD_ACCOUNT_MISMATCH','客服会话包含冲突的账号标识')
    explicit = aliases[0] if aliases else None
    legacy = thread.get('account')
    account = resolve(explicit) if explicit else resolve(legacy,allow_name=True)
    if not account:
        raise SupportThreadContextError('SUPPORT_THREAD_ACCOUNT_UNBOUND', '客服会话未绑定到唯一的平台账号')
    if explicit and legacy:
        legacy_account = resolve(legacy,allow_name=True)
        if legacy_account and legacy_account.get('id') != account.get('id'):
            raise SupportThreadContextError('SUPPORT_THREAD_ACCOUNT_MISMATCH', '客服会话包含冲突的账号标识')
    if not isinstance(account.get('platform'),str) or not account['platform'].strip():
        raise SupportThreadContextError('SUPPORT_THREAD_ACCOUNT_UNBOUND','客服账号未记录有效平台')
    platform = str(thread.get('platform') or '').strip()
    if platform and platform != str(account.get('platform') or '').strip():
        raise SupportThreadContextError('SUPPORT_THREAD_ACCOUNT_MISMATCH', '客服会话的平台与账号不匹配')
    return account


def resolve_support_thread_context(state, thread_id, *, expected_account_id=None):
    """Load a bounded, account-verified conversation from authoritative console state."""
    if not isinstance(state, dict) or not isinstance(thread_id, str) or not thread_id.strip():
        raise SupportThreadContextError('SUPPORT_THREAD_CONTEXT_INVALID', '客服会话标识无效')
    threads = state.get('inbox')
    if not isinstance(threads, list):
        raise SupportThreadContextError('SUPPORT_THREAD_NOT_FOUND', '后台找不到该客服会话')
    matches = [row for row in threads if isinstance(row, dict) and row.get('id') == thread_id.strip()]
    if len(matches) != 1:
        code = 'SUPPORT_THREAD_NOT_FOUND' if not matches else 'SUPPORT_THREAD_ID_AMBIGUOUS'
        raise SupportThreadContextError(code, '后台找不到唯一的客服会话')
    thread = matches[0]
    account = _account_id_for_thread(state, thread)
    account_id = str(account.get('id') or '')
    if expected_account_id and str(expected_account_id) != account_id:
        raise SupportThreadContextError('SUPPORT_THREAD_ACCOUNT_MISMATCH', '请求账号与客服会话所属账号不一致')
    try:
        resolve_support_context(state, account_id)
    except ValueError as exc:
        raise SupportThreadContextError('SUPPORT_THREAD_ACCOUNT_UNAVAILABLE', '客服会话所属账号当前不可用') from exc

    latest = thread.get('message')
    status = str(thread.get('status') or 'open')
    if not isinstance(latest,str) or not latest.strip() or len(latest) > 2_000:
        raise SupportThreadContextError('SUPPORT_THREAD_CONTEXT_INVALID', '客服会话当前消息无效')
    latest=latest.strip()
    if status in {'escalated', 'human_owned'}:
        raise SupportThreadContextError('SUPPORT_THREAD_HANDOFF_REQUIRED', '该客服会话已转人工；请由人工处理后再导入新会话')
    if status in {'done', 'sent_unverified', 'verified', 'reply_submitted'}:
        raise SupportThreadContextError('SUPPORT_THREAD_ALREADY_HANDLED', '该客服消息已处理；请导入新消息后再生成回复')

    raw_messages = thread.get('messages')
    if raw_messages is None:
        normalized = [{'role': 'user', 'content': latest, 'id': thread.get('external_id') or thread.get('id')}]
    else:
        if not isinstance(raw_messages, list) or len(raw_messages) > 500:
            raise SupportThreadContextError('SUPPORT_THREAD_CONTEXT_INVALID', '客服会话历史格式无效')
        normalized = []
        for item in raw_messages:
            if not isinstance(item, dict) or item.get('role') not in {'user', 'assistant'}:
                raise SupportThreadContextError('SUPPORT_THREAD_CONTEXT_INVALID', '客服会话历史角色无效')
            if item['role'] == 'assistant' and item.get('source') != 'operator_confirmed_send':
                continue
            content = item.get('content', item.get('text'))
            if not isinstance(content, str) or not content.strip() or len(content) > MAX_THREAD_HISTORY_MESSAGE_CHARS:
                raise SupportThreadContextError('SUPPORT_THREAD_CONTEXT_INVALID', '客服会话历史消息无效')
            normalized.append({
                'role': item['role'], 'content': content.strip(),
                'id': str(item.get('external_message_id') or item.get('id') or '')[:200] or None,
                'created_at': str(item.get('created_at') or item.get('at') or '')[:64] or None,
                'external_message_id':str(item.get('external_message_id') or item.get('external_id') or '').strip(),
            })
        if not normalized or normalized[-1]['role'] != 'user' or normalized[-1]['content'] != latest:
            raise SupportThreadContextError('SUPPORT_THREAD_CONTEXT_INVALID', '当前消息必须是该会话最近一条客户消息')
    external_id=str(thread.get('external_id') or thread.get('externalId') or '').strip()
    if external_id and normalized[-1].get('external_message_id') and external_id!=normalized[-1]['external_message_id']:
        raise SupportThreadContextError('SUPPORT_THREAD_CONTEXT_INVALID','当前平台消息标识与会话最近消息不一致')

    history = []
    total = 0
    for item in reversed(normalized[:-1][-MAX_THREAD_HISTORY_MESSAGES:]):
        size = len(item['content'])
        if total + size > MAX_THREAD_HISTORY_CHARS:
            break
        history.append(item)
        total += size
    history.reverse()
    identity={'thread_id':thread_id.strip(),'account_id':account_id,'platform':account.get('platform'),
        'message':latest,'external_id':external_id,'status':status,'risk':thread.get('risk','unknown'),
        'intent':thread.get('intent','question'),'history':history}
    return {
        'thread_id': thread_id.strip(), 'account_id': account_id, 'platform': str(account.get('platform') or ''),
        'message': latest, 'history': history, 'history_count': len(history),
        'message_id':external_id,'context_hash':sha256(json.dumps(identity,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest(),
    }


def support_context_matches(result, state, account_id, *, knowledge_core_service=None, org_id=None):
    context=result.get('context')
    if not isinstance(context,dict) or not context:
        return result.get('source')=='local-template'  # Local praise uses no product knowledge.
    try:current=resolve_support_context(state,account_id)
    except ValueError:return False
    if not all(context.get(key)==current[key] for key in ('account_id','knowledge_hash','tone')):
        return False
    if any(key in context and context.get(key)!=current[key] for key in ('locale','region','product_version')):
        return False
    core_id=context.get('knowledge_core_id')
    if not core_id:
        return True
    if knowledge_core_service is None:
        return False
    try:
        snapshot=load_bound_core(state,account_id,knowledge_core_service,org_id=str(org_id or LOCAL_ORG_ID))
    except Exception:
        return False
    if snapshot is None:
        return False
    version=snapshot['version']
    return (snapshot['core']['id']==core_id
            and version['id']==context.get('knowledge_core_version_id')
            and version['content_hash']==context.get('knowledge_core_content_hash'))
