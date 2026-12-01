"""The saved conversation/evidence gate shared by API dispatch and pre-click workers."""
from datetime import datetime,timezone
from collections.abc import Mapping
import json
from pathlib import Path

from packages.contracts.workspace_identity import LOCAL_ORG_ID
from .context import resolve_support_thread_context,support_context_matches
from .ports.authorization import EvidenceContextFactory


class BrowserReplyAuthorizationError(ValueError):
    def __init__(self,code,message):
        super().__init__(message);self.code=code


def validate_reply_authorization(state,account_id,command,store,core_service,*,claimed=False,now=None):
    if (not isinstance(state,Mapping) or not isinstance(command,dict) or command.get('account_id')!=account_id
            or not isinstance(command.get('reply_authorization_id'),str) or not command['reply_authorization_id']):
        raise BrowserReplyAuthorizationError('XHS_REPLY_CONTEXT_REQUIRED','自动回复必须绑定后台会话、账号和服务端证据授权')
    context=resolve_support_thread_context(state,command.get('thread_id'),expected_account_id=account_id)
    thread=next(row for row in state['inbox'] if row.get('id')==context['thread_id'])
    message=command.get('message');reply=command.get('reply')
    if (context['platform']!='小红书' or thread.get('risk')!='low' or context['message_id']!=command.get('message_id')
            or not isinstance(message,str) or message.strip()!=context['message'] or not isinstance(reply,str) or not reply.strip()
            or reply!=thread.get('reply') or thread.get('replyAuthorizationId')!=command['reply_authorization_id']):
        raise BrowserReplyAuthorizationError('XHS_REPLY_CONTEXT_MISMATCH','账号、平台消息、风险、原文或已保存回复与当前会话不一致')
    authorization=store.get_authorization(command['reply_authorization_id'])
    if (not authorization or not authorization.get('evidence') or authorization['account_id']!=account_id
            or authorization['thread_id']!=context['thread_id'] or authorization['message_id']!=context['message_id']
            or authorization['reply_hash']!=store._reply_hash(reply)):
        raise BrowserReplyAuthorizationError('XHS_REPLY_EVIDENCE_REQUIRED','找不到当前会话的有效证据回复授权；请重新生成或人工发送')
    current=now or datetime.now(timezone.utc)
    if current.tzinfo is None:current=current.replace(tzinfo=timezone.utc)
    if authorization['status']!=('claimed' if claimed else 'issued') or datetime.fromisoformat(authorization['expires_at'])<=current:
        raise BrowserReplyAuthorizationError('XHS_REPLY_AUTHORIZATION_UNAVAILABLE','回复授权已占用或过期，请核实原任务结果')
    saved_context=authorization.get('context') or {}
    if saved_context.get('conversation_context_hash')!=context['context_hash']:
        raise BrowserReplyAuthorizationError('XHS_REPLY_CONTEXT_CHANGED','生成回复后会话已变化，请重新生成或人工发送')
    try:
        valid=support_context_matches({'context':saved_context},state,account_id,knowledge_core_service=core_service,org_id=str(LOCAL_ORG_ID))
    except Exception:
        valid=False
    if not valid:
        raise BrowserReplyAuthorizationError('XHS_REPLY_EVIDENCE_STALE','账号知识核或证据已变化/失效，请重新生成或人工发送')
    return {**command,'thread_id':context['thread_id'],'message':context['message'],'risk':'low','send':True}


def validate_saved_reply(root,account_id,command,*,open_evidence: EvidenceContextFactory | None=None):
    """Reopen persisted state and facts after all asynchronous page preparation."""
    from .automatic_reply_store import AutomaticReplyStore
    directory=Path(root)/'.local'
    state=json.loads((directory/'workflow-state.json').read_text(encoding='utf-8'))['state']
    if not (directory/'source-library.sqlite3').is_file():
        raise BrowserReplyAuthorizationError('XHS_REPLY_EVIDENCE_STALE','证据存储不可用，自动回复已停止')
    if open_evidence is None:
        raise BrowserReplyAuthorizationError('XHS_REPLY_EVIDENCE_STALE','证据读取组件未配置，自动回复已停止')
    with open_evidence(directory/'source-library.sqlite3') as core_service:
        return validate_reply_authorization(state,account_id,command,AutomaticReplyStore(directory/'automatic-reply-authorizations.sqlite3'),
            core_service,claimed=True)
