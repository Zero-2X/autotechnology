"""Validate human support transitions inside the existing console revision lock."""
from copy import deepcopy
from datetime import datetime,timezone
import re

from .context import _account_id_for_thread,SupportThreadContextError


HUMAN={'escalated','human_owned'}
PENDING={'sent_unverified','reply_submitted'}
FINISHED={'done','verified'}
PROTECTED=HUMAN|PENDING|FINISHED
META={'humanReviewReason':'human_review_reason','humanReviewAt':'human_review_at','humanHandoff':'human_handoff',
      'sendVerification':'send_verification','sendSubmittedAt':'send_submitted_at','repliedAt':'replied_at',
      'sendJobId':'send_job_id','sendOutcomeUnknown':'send_outcome_unknown','manualSendConfirmation':'manual_send_confirmation'}


class SupportStateError(ValueError):
    code='SUPPORT_STATE_TRANSITION_INVALID'


def _reject(message):raise SupportStateError(message)


def _rows(value):
    if value is None:return {}
    if not isinstance(value,list):_reject('客服会话列表无效')
    result={}
    for row in value:
        if not isinstance(row,dict) or not isinstance(row.get('id'),str) or not row['id'].strip() or len(row['id'])>200 or row['id'] in result:
            _reject('客服会话必须有唯一且稳定的内部 ID')
        result[row['id']]=row
    return result


def _identity(state,row):
    try:
        account=_account_id_for_thread(state,row);return account['id'],account['platform']
    except SupportThreadContextError:
        return f"unbound:{row.get('accountId')!r}:{row.get('account_id')!r}:{row.get('account')!r}",str(row.get('platform') or '')


def _message_id(row):return str(row.get('external_id') or row.get('externalId') or '')


def _events(row):
    items=row.get('messages')
    if items is None:
        return [{'role':'user','content':row.get('message',''),'external_message_id':_message_id(row),'source':row.get('source','legacy_import')}]
    if not isinstance(items,list) or any(not isinstance(item,dict) for item in items):_reject('客服历史消息格式无效')
    return [deepcopy(item) for item in items if item.get('role')!='assistant' or item.get('source')=='operator_confirmed_send']


def _event_key(item):return item.get('role'),item.get('content',item.get('text')),str(item.get('external_message_id') or item.get('external_id') or ''),item.get('source') if item.get('role')=='assistant' else None


def _person(value,note):
    if not isinstance(value,str) or not value.strip() or len(value)>80:_reject('请填写不超过 80 字的处理人')
    if not isinstance(note,str) or not 5<=len(note.strip())<=500:_reject('处理说明需为 5–500 字')
    return value.strip(),note.strip()


def _verification(row,old,expected,actor,stamp):
    value=row.get('sendVerification')
    if not isinstance(value,dict) or value.get('result')!=expected or value.get('message_id')!=_message_id(old):_reject('回查结果或消息标识无效')
    owner,note=_person(value.get('verified_by'),value.get('note'))
    return {'result':expected,'verified_at':stamp,'verified_by':owner,'note':note,'message_id':_message_id(old),'recorded_by':actor,'reply':old.get('reply','')}


def _handoff(row,old,actor,stamp):
    value=row.get('humanHandoff')
    if not isinstance(value,dict):_reject('接管记录缺失')
    owner,note=_person(value.get('owner'),value.get('note'))
    return {'owner':owner,'note':note,'accepted_by':owner,'accepted_at':stamp,'recorded_by':actor,
            'reason':old.get('humanReviewReason') or value.get('reason') or 'requires_human'}


def _archive(row,old,actor,stamp,review=None):
    if not isinstance(old.get('resolutionHistory',[]),list):_reject('历史处理记录格式无效')
    record={'status':old.get('status'),'archived_at':stamp,'recorded_by':actor,'message_id':_message_id(old),
            'message':old.get('message',''),'reply':old.get('reply',''),**{name:deepcopy(old[key]) for key,name in META.items() if key in old}}
    if review:record['reopen_review']=review
    row['resolutionHistory']=[record,*deepcopy(old.get('resolutionHistory') or [])][:50]
    for key in META:row.pop(key,None)


def normalize_support_transition(before,after,*,actor_id,now=None):
    """Human reports remain reports; they never release a browser attempt claim."""
    before=before or {};result=deepcopy(after)
    if before.get('inbox')==result.get('inbox'):return result
    previous,proposed=_rows(before.get('inbox')),_rows(result.get('inbox'))
    stamp=(now or datetime.now(timezone.utc)).isoformat()
    known={};protected_messages=set()
    for row in previous.values():
        owner=_identity(before,row)
        ids={_message_id(row),*(str(item.get('external_message_id') or item.get('external_id') or '') for item in _events(row) if item.get('role')=='user')}-{''}
        known.setdefault(owner,set()).update(ids)
        if row.get('status') in PROTECTED:
            protected_messages.update((*owner,identifier) for identifier in ids)
            if row['id'] not in proposed:_reject('不能通过整份状态保存删除待接管、待核实或已处理会话')
    for identifier,row in proposed.items():
        old=previous.get(identifier)
        if old==row:continue
        owner=_identity(result,row);status=row.get('status','open')
        if not old:
            if (*owner,_message_id(row)) in protected_messages:_reject('已处理平台消息不能复制成新会话重新开放')
            if status=='escalated':row.update(replyAuthorizationId='',humanReviewReason=row.get('humanReviewReason') or 'requires_human',humanReviewAt=stamp)
            continue
        prior=old.get('status','open')
        if prior not in PROTECTED and status not in PROTECTED:continue
        if any(row.get(key) is not None and not isinstance(row[key],dict) for key in ('humanHandoff','sendVerification','manualSendConfirmation')):_reject('接管或核实记录必须是对象')
        if row.get('resolutionHistory') is not None and (not isinstance(row['resolutionHistory'],list) or any(not isinstance(item,dict) for item in row['resolutionHistory'])):_reject('历史处理记录格式无效')
        if owner!=_identity(before,old) or any(row.get(key)!=old.get(key) for key in ('channel','external_thread_id')):_reject('受保护会话不能更换账号、平台、渠道或会话标识')
        old_events,new_events=_events(old),_events(row)
        if len(new_events)<len(old_events) or [_event_key(item) for item in new_events[:len(old_events)]]!=[_event_key(item) for item in old_events]:_reject('既有客服历史不可删除或改写')
        additions=new_events[len(old_events):];row['messages']=[*old_events,*additions]
        new_message=row.get('message')!=old.get('message') or _message_id(row)!=_message_id(old) or any(item.get('role')=='user' for item in additions)
        if new_message:
            if prior in PENDING:_reject('请先核实上一条发送结果，再追加新消息')
            fresh=_message_id(row)
            if not re.fullmatch(r'[A-Za-z0-9._:-]{1,200}',fresh) or fresh in known.get(owner,set()) or len(additions)!=1 or additions[0].get('role')!='user' or additions[0].get('content')!=row.get('message') or str(additions[0].get('external_message_id') or '')!=fresh:_reject('新轮次必须追加一条新的稳定平台消息，并保留既有历史')
            review=None
            requested=(row.get('resolutionHistory') or [{}])[0].get('reopen_review')
            if prior in HUMAN and (status!=prior or requested):
                if not isinstance(requested,dict):_reject('人工队列需记录明确复核人和原因后，才能为新消息重新开放')
                person,note=_person(requested.get('owner'),requested.get('note'));review={'owner':person,'note':note,'at':stamp,'recorded_by':actor_id}
            keep_human=prior in HUMAN and review is None
            if status not in ({prior} if keep_human else {'open','escalated'}):_reject('新轮次状态无效')
            _archive(row,old,actor_id,stamp,review)
            if keep_human:
                for key in ('humanReviewReason','humanReviewAt','humanHandoff'):
                    if key in old:row[key]=deepcopy(old[key])
            elif status=='escalated':row.update(humanReviewReason='high_risk' if row.get('risk')=='high' else 'requires_human',humanReviewAt=stamp)
            row.update(reply='',replyAuthorizationId='');continue
        # No new customer message: a status transition cannot invent conversation history.
        if prior in PENDING:
            if row.get('reply')!=old.get('reply') or any(row.get(key)!=old.get(key) for key in ('sendJobId','sendOutcomeUnknown','sendSubmittedAt')):_reject('待核实回复正文与原发送记录不能改写')
            if status=='verified':
                verified=_verification(row,old,'sent',actor_id,stamp)
                if len(additions)!=1 or additions[0].get('role')!='assistant' or additions[0].get('source')!='operator_confirmed_send' or additions[0].get('content')!=old.get('reply') or not old.get('reply'):_reject('核实已发送只能追加一次原发送正文')
                row['sendVerification']=verified;row['messages'][-1].update(at=stamp,recorded_by=actor_id,verification_result='sent',external_message_id='')
                row.update(repliedAt=stamp,replyAuthorizationId='')
            elif status=='human_owned':
                verified=_verification(row,old,'not_sent',actor_id,stamp)
                if additions:_reject('核实未发送不能写入已发送历史')
                row['sendVerification']=verified;row['humanHandoff']={'owner':verified['verified_by'],'note':verified['note'],'reason':'send_not_confirmed',
                    'accepted_by':verified['verified_by'],'accepted_at':stamp,'recorded_by':actor_id};row['replyAuthorizationId']=''
                row.update(humanReviewReason='send_not_confirmed',humanReviewAt=stamp)
            elif status in PENDING:
                if additions or row.get('sendVerification')!=old.get('sendVerification'):_reject('未知结果保持待核实，不能填写其他回查结果')
            else:_reject('待核实会话只能登记已发送或未发送')
        elif status in PENDING and prior not in PROTECTED:
            if additions or row.get('reply')!=old.get('reply') or not row.get('reply'):_reject('待核实记录必须保留原回复正文')
            if not isinstance(row.get('sendOutcomeUnknown',False),bool):_reject('发送未知状态格式无效')
            if row.get('sendSubmittedAt'):
                try:
                    parsed=datetime.fromisoformat(row['sendSubmittedAt'].replace('Z','+00:00'))
                    if parsed.tzinfo is None:raise ValueError('timezone missing')
                except (ValueError,TypeError,AttributeError):_reject('发送提交时间无效')
            else:row['sendSubmittedAt']=stamp
        elif prior=='escalated' and status=='human_owned':
            if additions:_reject('接管不能添加已发送历史')
            row['humanHandoff']=_handoff(row,old,actor_id,stamp);row['replyAuthorizationId']=''
        elif prior=='human_owned' and status=='human_owned' and row.get('humanHandoff')!=old.get('humanHandoff') and not (isinstance(old.get('humanHandoff'),dict) and old['humanHandoff'].get('owner') and len(str(old['humanHandoff'].get('note') or '').strip())>=5):
            if additions:_reject('补全接管记录不能添加已发送历史')
            row['humanHandoff']=_handoff(row,old,actor_id,stamp);row['replyAuthorizationId']=''
        elif status in FINISHED and prior not in FINISHED:
            if status!='done':_reject('手动发送使用人工确认流程，不能冒充平台回查')
            if len(additions)!=1 or additions[0].get('role')!='assistant' or additions[0].get('source')!='operator_confirmed_send' or additions[0].get('content')!=row.get('reply') or not row.get('reply'):_reject('人工发送确认必须且只能追加一条已确认回复')
            if prior=='escalated':_reject('请先完成接管再人工确认发送')
            row['messages'][-1].update(at=stamp,recorded_by=actor_id,external_message_id='');row.update(repliedAt=stamp,replyAuthorizationId='')
            owner=actor_id
            if prior=='human_owned':
                handoff=_handoff(row,old,actor_id,stamp);row['humanHandoff']=deepcopy(old.get('humanHandoff') or handoff)
                owner=handoff['owner']
                if old.get('sendVerification'):row['sendVerification']=deepcopy(old['sendVerification'])
            row['manualSendConfirmation']={'confirmed_at':stamp,'confirmed_by':owner,'recorded_by':actor_id,'message_id':_message_id(old),'reply':row['reply'],'source':'operator_confirmed_send'}
        elif status=='escalated' and prior not in PROTECTED:
            if additions:_reject('转人工不应新增已发送历史')
            row.update(humanReviewReason=row.get('humanReviewReason') or 'requires_human',humanReviewAt=stamp,replyAuthorizationId='')
        elif status!=prior:_reject('不能通过普通状态保存重新开放人工或已处理会话')
        else:
            if additions:_reject('已处理会话不能重复追加确认历史')
            for key in META:
                if key in old:
                    # Server timestamps/actor fields win over an optimistic client's old copy.
                    if key in {'humanHandoff','sendVerification'}:
                        fields=('owner','note','reason') if key=='humanHandoff' else ('result','verified_by','note','message_id')
                        if any((row.get(key) or {}).get(field)!=(old[key] or {}).get(field) for field in fields):_reject('不能改写已记录的接管或核实结论')
                    row[key]=deepcopy(old[key])
            if prior in FINISHED and row.get('reply')!=old.get('reply'):_reject('已完结回复正文不可改写')
        if old.get('resolutionHistory') is not None:row['resolutionHistory']=deepcopy(old['resolutionHistory'])
        if status in HUMAN|FINISHED:row['replyAuthorizationId']=''
    return result
