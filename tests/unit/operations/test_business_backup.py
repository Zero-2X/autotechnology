from copy import deepcopy
import json
from pathlib import Path

import jsonschema
import pytest

from modules.operations.business_backup import export_business, read_business, merge_drafts, BusinessBackupError


def state():
    return {'tasks':[], 'accounts':[], 'contents':[{'id':'draft','status':'draft','body':'技术内容'}], 'inbox':[], 'settings':{'runMode':'manual_export'}}


def test_export_excludes_nested_credentials_and_authenticated_urls():
    value=state()
    value['settings'].update(apiBase='https://user:synthetic@invalid',apiKey='synthetic-api-secret',writingStyle='简洁')
    value['contents'][0].update(credentials={'password':'synthetic-password'},metadata={'authToken':'synthetic-token','headers':{'Cookie':'synthetic-cookie'},'public':'https://example.org/article'},
        source='https://user:synthetic@invalid/article https://invalid/path#access_token=synthetic-fragment https://invalid/?X-Amz-Signature=synthetic-sig')
    value['browser_sessions']={'cookie':'synthetic-profile'}
    result=export_business(value)
    serialized=json.dumps(result)
    assert 'synthetic-' not in serialized
    assert result['state']['contents'][0]['metadata']=={'public':'https://example.org/article'}
    assert result['state']['settings']['writingStyle']=='简洁'
    assert read_business(result)==result['state']
    schema=json.loads((Path(__file__).resolve().parents[3]/'packages/contracts/jsonschema/workflow-business-backup.schema.json').read_text())
    jsonschema.validate(result,schema)


def test_v2_checks_integrity_and_rejects_unknown_versions():
    result=export_business(state());result['state']['contents'][0]['body']='损坏'
    with pytest.raises(BusinessBackupError,match='校验'):read_business(result)
    for version in (3,True,'2'):
        with pytest.raises(BusinessBackupError):read_business({'format_version':version,'state':state()})


def test_legacy_draft_import_merges_without_erasing_existing_facts():
    existing=state();existing['contents'][0].update(status='published',platformPostId='existing-post')
    incoming=state();incoming['contents'][0].update(id='new',status='ready',approval={'facts_checked':True})
    incoming['accounts']=[{'id':'new-account','status':'connected'}]
    incoming['settings'].update(apiBase='https://invalid',runMode='browser_automation',writingStyle='新偏好')
    result=merge_drafts(existing,read_business({'format_version':1,'state':incoming}))
    assert result['contents'][0]==existing['contents'][0]
    assert result['contents'][1]['status']=='review' and 'approval' not in result['contents'][1]
    assert result['accounts'][0]['status']=='pending'
    assert result['settings']['runMode']=='manual_export' and 'apiBase' not in result['settings']
    assert existing['contents'][0]['platformPostId']=='existing-post'


def test_import_cannot_turn_published_history_into_sendable_drafts_or_replace_approval():
    incoming=state();incoming['contents'][0]['deliveries']={'X':{'status':'outcome_unknown'}}
    with pytest.raises(BusinessBackupError,match='离线'):merge_drafts(state(),incoming)
    existing=state();existing['contents'][0]['approval']={'reviewer_id':'server-user'}
    before=deepcopy(existing)
    with pytest.raises(BusinessBackupError,match='审批'):merge_drafts(existing,state())
    assert before==existing


@pytest.mark.parametrize('change',[lambda value:value.update(contents=None),lambda value:value['contents'].append({'id':'draft'}),lambda value:value['contents'][0].update(id=''),lambda value:value.update(settings=[]),lambda value:value['contents'][0].update(score=float('nan'))])
def test_invalid_state_is_rejected(change):
    value=state();change(value)
    with pytest.raises(BusinessBackupError):export_business(value)
