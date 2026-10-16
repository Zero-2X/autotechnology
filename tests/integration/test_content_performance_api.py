import json
from fastapi.testclient import TestClient
from apps.api.main import create_app


def test_local_metrics_bind_to_saved_delivery_and_keep_manual_provenance(tmp_path,monkeypatch):
    path=tmp_path/'state.json'
    path.write_text(json.dumps({'state':{'accounts':[{'id':'a','platform':'抖音','name':'Owner'}],
        'contents':[{'id':'c','title':'Jev','deliveries':{'抖音':{'status':'verified','accountId':'a','externalId':'p'}}}]}}),encoding='utf-8')
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',path)
    client=TestClient(create_app())
    payload={'content_id':'c','account_id':'other','platform':'抖音','post_id':'p','observed_at':'2026-10-15T00:00:00+08:00','metrics':{'views':326},'source':'official_visible_ui'}
    assert client.post('/internal/content/performance',json=payload).status_code==400
    payload['account_id']='a'
    response=client.post('/internal/content/performance',json=payload)
    assert response.status_code==200 and response.json()['data']['source']=='manual_platform_record'
    data=client.get('/internal/content/performance').json()['data']
    assert len(data['targets'])==1 and data['observations'][0]['metrics']=={'views':326}


def test_quality_recheck_reads_saved_text_after_editing(tmp_path,monkeypatch):
    path=tmp_path/'state.json'
    state={'state':{'contents':[{'id':'c','title':'Jev','body':'输入、失败样本与实验边界。'*20,
        'generation':{'source':'model'},'sourceRecord':{'rights_status':'verified_basis','excerpt':'Jev按预设结构输出。'},
        'variants':[{'platform':'抖音','body':'官方没有提供实测数据。'}]}]},'revision':'test'}
    path.write_text(json.dumps(state),encoding='utf-8');monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',path)
    client=TestClient(create_app());result=client.post('/internal/content/studio:quality-check',json={'content_id':'c'}).json()['data']
    assert result['quality']['editorial_issues'] and result['revision']=='test'
    state['state']['contents'][0]['variants'][0]['body']='输出按预设选项返回，仍需用实际输入和失败样本检查业务边界。'
    path.write_text(json.dumps(state),encoding='utf-8')
    assert not client.post('/internal/content/studio:quality-check',json={'content_id':'c'}).json()['data']['quality']['editorial_issues']
