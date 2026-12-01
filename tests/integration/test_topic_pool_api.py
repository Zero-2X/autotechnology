from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from apps.api.main import create_app
from modules.iam.infrastructure.console_auth import ConsoleAuthStore
from modules.operations import OperationsPolicyStore


def material(**changes):
    return {'title':'Synthetic source','author':'Synthetic Author','language':'en-US','topics':['AI'],
        'source_url':'https://example.org/source','excerpt':'Synthetic engineering source material.',
        'method':'manual','collection_basis':'owned','collection_note':'合成材料，仅供隔离测试。',
        'terms_excerpt':'Synthetic permission terms for the isolated fixture.',**changes}


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE','production')
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    path=tmp_path/'.local/workflow-state.json';path.parent.mkdir()
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',path)
    policy=OperationsPolicyStore(tmp_path/'.local/policy.json');policy.update_stop(paused=True)
    auth=ConsoleAuthStore(tmp_path/'.local/auth.sqlite3');password='synthetic topic password'
    for role in ('owner','editor','reviewer','viewer'):
        auth.create_user(role,password,[role])
    app=create_app(operations_policy_store=policy,console_auth_store=auth)
    clients=[]
    def client(role):
        value=TestClient(app);clients.append(value)
        data=value.post('/internal/auth/login',json={'username':role,'password':password}).json()['data']
        value.headers.update({'X-CSRF-Token':data['csrf_token'],'Idempotency-Key':str(uuid4()),'X-Actor-Id':str(uuid4()),'X-Org-Id':str(uuid4())})
        return value
    yield app,client
    for value in clients:value.close()
    if app.state.content_source_library is not None:app.state.content_source_library.close()


def post(client,path,payload):
    return client.post(path,json=payload,headers={'Idempotency-Key':str(uuid4())})


def test_editor_curates_both_directions_and_archives_without_deleting_sources(setup):
    app, client = setup
    editor, viewer = client('editor'), client('viewer')
    zh = post(editor, '/internal/content/sources', material(title='合成向量缓存', language='zh-CN',source_url='https://example.org/zh-cache'))
    en = post(editor, '/internal/content/sources', material(title='Synthetic cache invalidation', language='en-US',source_url='https://example.org/en-cache'))
    assert zh.status_code == en.status_code == 200
    zh_snapshot, en_snapshot = zh.json()['data']['snapshot']['id'], en.json()['data']['snapshot']['id']

    family_response = post(editor, '/internal/topic-pool/families', {
        'canonical_topic': '向量缓存可靠性', 'notes': '按工程问题人工归类。',
    })
    assert family_response.status_code == 200, family_response.text
    family = family_response.json()['data']
    assert family['org_id'] == app.state.content_source_library.org_id

    zh_candidate = post(editor, f"/internal/topic-pool/families/{family['id']}/candidates", {
        'snapshot_id': zh_snapshot, 'source_region': 'CN', 'target_locale': 'en-US',
        'editorial_angle': '解释向量缓存淘汰策略的工程取舍。',
    })
    en_candidate = post(editor, f"/internal/topic-pool/families/{family['id']}/candidates", {
        'snapshot_id': en_snapshot, 'source_region': 'US', 'target_locale': 'zh-CN',
        'editorial_angle': '从故障恢复角度重新梳理缓存失效。',
    })
    assert zh_candidate.status_code == en_candidate.status_code == 200
    assert zh_candidate.json()['data']['direction'] == 'zh_to_en'
    assert en_candidate.json()['data']['direction'] == 'en_to_zh'
    assert zh_candidate.json()['data']['source']['rights_status'] == 'unknown'

    listed = viewer.get('/internal/topic-pool/families?direction=zh_to_en').json()['data']
    assert listed['total'] == 1 and listed['items'][0]['bidirectional'] is True
    assert len(app.state.content_source_library.list()['items']) == 2
    assert post(viewer, '/internal/topic-pool/families', {'canonical_topic': 'viewer write'}).status_code == 403

    archived = post(editor, f"/internal/topic-pool/candidates/{zh_candidate.json()['data']['id']}:archive", {
        'reason': '合成测试归档。', 'expected_revision': 1,
    })
    assert archived.status_code == 200, archived.text
    after = editor.get('/internal/topic-pool/families').json()['data']['items'][0]
    assert after['bidirectional'] is False
    assert next(item for item in after['candidates'] if item['id'] == archived.json()['data']['id'])['status'] == 'archived'
    assert len(app.state.content_source_library.list()['items']) == 2


def test_topic_pool_rejects_wrong_target_and_ignores_client_tenant_headers(setup):
    app, client = setup
    editor = client('editor')
    source = post(editor, '/internal/content/sources', material(language='zh-CN')).json()['data']
    family = post(editor, '/internal/topic-pool/families', {'canonical_topic': '合成主题'}).json()['data']
    response = post(editor, f"/internal/topic-pool/families/{family['id']}/candidates", {
        'snapshot_id': source['snapshot']['id'], 'source_region': 'CN', 'target_locale': 'zh-CN',
        'editorial_angle': '目标方向不正确。',
    })
    assert response.status_code == 400
    assert response.json()['detail']['code'] == 'TOPIC_DIRECTION_INVALID'
    assert app.state.content_source_library.list()['total'] == 1
    assert editor.get('/internal/topic-pool/families').json()['data']['items'][0]['org_id'] == app.state.content_source_library.org_id
