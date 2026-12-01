from copy import deepcopy
from datetime import datetime,timezone

import pytest

from modules.support.handoff import normalize_support_transition,SupportStateError


NOW=datetime(2026,11,3,10,0,tzinfo=timezone.utc)


def state(status='sent_unverified'):
    return {'accounts':[{'id':'a','platform':'小红书'}],'inbox':[{'id':'t','accountId':'a','account':'a','platform':'小红书',
        'external_id':'m1','external_thread_id':'conversation','channel':'私信','message':'Original question','risk':'low','status':status,
        'reply':'Dispatched reply','replyAuthorizationId':'old-auth','sendOutcomeUnknown':True,'sendJobId':'job-1','sendSubmittedAt':'2026-11-03T09:00:00+00:00',
        'messages':[{'role':'user','content':'Original question','external_message_id':'m1'}]}]}


def transition(before,after):return normalize_support_transition(before,after,actor_id='real-actor',now=NOW)


def resolution(row,result='sent',owner='Operator',note='Checked official page'):
    row['sendVerification']={'result':result,'verified_by':owner,'note':note,'message_id':'m1','verified_at':'1900-01-01T00:00:00Z'}
    row['replyAuthorizationId']='';row['status']='verified' if result=='sent' else 'human_owned'
    if result=='sent':row['messages'].append({'role':'assistant','content':row['reply'],'source':'operator_confirmed_send','verification_result':'sent'})
    else:row['humanHandoff']={'owner':owner,'note':note,'reason':'send_not_confirmed'}


@pytest.mark.parametrize('change',['edit_reply','reopen','delete','clone','risk_reopen','append_message'])
def test_pending_send_cannot_be_rewritten_or_reopened_by_snapshot(change):
    before=state();after=deepcopy(before);row=after['inbox'][0]
    if change=='edit_reply':row['reply']='Edited after dispatch'
    elif change=='reopen':row['status']='open'
    elif change=='delete':after['inbox']=[]
    elif change=='clone':after['inbox'].append({**deepcopy(row),'id':'clone','status':'open'})
    elif change=='risk_reopen':row.update(risk='low',status='open',sendVerification={'result':'unknown'})
    else:row.update(message='New question',external_id='m2');row['messages'].append({'role':'user','content':'New question','external_message_id':'m2'})
    with pytest.raises(SupportStateError):transition(before,after)


@pytest.mark.parametrize('result',['sent','not_sent'])
def test_valid_verification_records_actual_actor_and_server_time_without_changing_original(result):
    before=state();after=deepcopy(before);resolution(after['inbox'][0],result)
    row=transition(before,after)['inbox'][0]
    assert row['sendVerification']['recorded_by']=='real-actor'
    assert row['sendVerification']['verified_at']==NOW.isoformat()
    assert row['sendJobId']=='job-1' and row['reply']=='Dispatched reply' and not row['replyAuthorizationId']
    assert len(row['messages'])==(2 if result=='sent' else 1)
    assert before['inbox'][0]['status']=='sent_unverified'


@pytest.mark.parametrize('change',['owner','note','result','message_id','assistant_text','duplicate_assistant'])
def test_invalid_verification_does_not_persist(change):
    before=state();after=deepcopy(before);row=after['inbox'][0];resolution(row)
    if change=='owner':row['sendVerification']['verified_by']=' '
    elif change=='note':row['sendVerification']['note']='tiny'
    elif change=='result':row['sendVerification']['result']='unknown'
    elif change=='message_id':row['sendVerification']['message_id']='other'
    elif change=='assistant_text':row['messages'][-1]['content']='Changed confirmation'
    else:row['messages'].append(deepcopy(row['messages'][-1]))
    with pytest.raises(SupportStateError):transition(before,after)


def test_takeover_needs_owner_reason_and_cannot_be_undone_through_risk_change():
    before=state('escalated');before['inbox'][0].update(humanReviewReason='knowledge_required',humanReviewAt='2026-11-03T09:00:00Z')
    after=deepcopy(before);row=after['inbox'][0];row.update(status='human_owned',humanHandoff={'owner':'Operator','note':'Checked and taking over'})
    saved=transition(before,after);handoff=saved['inbox'][0]['humanHandoff']
    assert handoff['reason']=='knowledge_required' and handoff['recorded_by']=='real-actor' and handoff['accepted_at']==NOW.isoformat()
    assert saved['inbox'][0]['replyAuthorizationId']==''
    reopened=deepcopy(saved);reopened['inbox'][0].update(status='open',risk='low')
    with pytest.raises(SupportStateError):transition(saved,reopened)


def append(row,message='New question',external_id='m2'):
    row.update(message=message,external_id=external_id,reply='',replyAuthorizationId='')
    row['messages'].append({'role':'user','content':message,'external_message_id':external_id,'source':'manual_import'})


def test_new_message_archives_full_previous_delivery_and_clears_stale_fields():
    before=state();verified=deepcopy(before);resolution(verified['inbox'][0]);before=transition(before,verified)
    after=deepcopy(before);row=after['inbox'][0];append(row);row['status']='open'
    saved=transition(before,after)['inbox'][0];record=saved['resolutionHistory'][0]
    assert record['message_id']=='m1' and record['reply']=='Dispatched reply' and record['send_job_id']=='job-1' and record['send_outcome_unknown'] is True
    assert record['send_verification']['result']=='sent'
    assert not any(key in saved for key in ['sendVerification','sendJobId','sendOutcomeUnknown','sendSubmittedAt','humanHandoff'])
    assert saved['messages'][:2]==before['inbox'][0]['messages']


def test_human_queue_new_message_stays_human_unless_new_round_has_explicit_review():
    before=state('human_owned');before['inbox'][0]['humanHandoff']={'owner':'Operator','note':'Existing handling note','reason':'complaint'}
    after=deepcopy(before);append(after['inbox'][0])
    kept=transition(before,after)['inbox'][0];assert kept['status']=='human_owned' and kept['humanHandoff']['owner']=='Operator'
    assert 'sendOutcomeUnknown' not in kept and kept['resolutionHistory'][0]['message_id']=='m1'
    after['inbox'][0]['status']='open'
    with pytest.raises(SupportStateError):transition(before,after)
    after['inbox'][0]['resolutionHistory']=[{'reopen_review':{'owner':'Operator','note':'Reviewed new message; safe to restart'}}]
    opened=transition(before,after)['inbox'][0]
    assert opened['status']=='open' and 'humanHandoff' not in opened
    assert opened['resolutionHistory'][0]['reopen_review']['recorded_by']=='real-actor'


def test_same_message_id_cannot_be_renamed_into_new_round_and_history_is_immutable():
    before=state('done');after=deepcopy(before);append(after['inbox'][0],external_id='m1');after['inbox'][0]['status']='open'
    with pytest.raises(SupportStateError):transition(before,after)


def test_unconfirmed_dispatch_can_be_saved_then_cancelled_without_modifying_state():
    before=state('open');after=deepcopy(before);after['inbox'][0]['status']='sent_unverified'
    saved=transition(before,after);assert saved['inbox'][0]['reply']=='Dispatched reply'
    assert transition(saved,saved)==saved


def test_manual_send_after_not_sent_preserves_automatic_verification_and_uses_done():
    before=state();after=deepcopy(before);resolution(after['inbox'][0],'not_sent');owned=transition(before,after)
    after=deepcopy(owned);row=after['inbox'][0];row.update(status='done',reply='Actual manual reply',replyAuthorizationId='')
    row['messages'].append({'role':'assistant','content':'Actual manual reply','source':'operator_confirmed_send'})
    saved=transition(owned,after)['inbox'][0]
    assert saved['sendVerification']['result']=='not_sent' and saved['sendVerification']['reply']=='Dispatched reply'
    assert saved['manualSendConfirmation']['reply']=='Actual manual reply' and saved['manualSendConfirmation']['recorded_by']=='real-actor'


def test_conflicting_stable_alias_cannot_change_protected_identity():
    before=state('escalated');after=deepcopy(before);after['inbox'][0]['account_id']='other'
    with pytest.raises(SupportStateError):transition(before,after)


def test_archive_keeps_newest_fifty_records_and_rejects_malformed_history():
    before=state('done');before['inbox'][0]['resolutionHistory']=[{'status':'done','message_id':str(i)} for i in range(50)]
    after=deepcopy(before);append(after['inbox'][0]);after['inbox'][0]['status']='open'
    history=transition(before,after)['inbox'][0]['resolutionHistory'];assert len(history)==50 and history[0]['message_id']=='m1' and history[-1]['message_id']=='48'
    after['inbox'][0]['resolutionHistory']={'bad':'history'}
    with pytest.raises(SupportStateError):transition(before,after)
    after=deepcopy(before);after['inbox'][0]['messages'][0]['content']='Rewritten past question'
    with pytest.raises(SupportStateError):transition(before,after)
