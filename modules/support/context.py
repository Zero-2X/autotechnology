"""Resolve saved support knowledge by stable account ID for preview and send."""
from hashlib import sha256

TONES = frozenset({'concise','friendly','professional'})


def resolve_support_context(state, account_id):
    if not isinstance(account_id,str) or not account_id:
        raise ValueError('请选择客服知识所属账号')
    account=next((a for a in state.get('accounts',[]) if a.get('id')==account_id and a.get('status')!='demo'),None)
    if not account:raise ValueError('找不到这个客服账号，请刷新账号列表')
    settings=state.get('settings',{})
    knowledge=str((settings.get('supportKnowledge') or {}).get(account_id) or '').strip()[:6000]
    tone=(settings.get('supportTone') or {}).get(account_id,'concise')
    if tone not in TONES:tone='concise'
    return {'account_id':account_id,'knowledge':knowledge,'knowledge_hash':sha256(knowledge.encode('utf-8')).hexdigest(),'tone':tone}


def support_context_matches(result, state, account_id):
    context=result.get('context')
    if not isinstance(context,dict) or not context:
        return result.get('source')=='local-template'  # Local praise uses no product knowledge.
    try:current=resolve_support_context(state,account_id)
    except ValueError:return False
    return all(context.get(key)==current[key] for key in ('account_id','knowledge_hash','tone'))
