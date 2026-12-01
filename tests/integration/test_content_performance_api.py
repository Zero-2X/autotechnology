import json
from base64 import b64encode
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZipFile
from fastapi.testclient import TestClient
from adapters.platform_browser.reservations import BrowserPublishReservations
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


def test_effect_metrics_use_verified_receipts_before_console_sync(tmp_path, monkeypatch):
    state_path = tmp_path / 'state.json'
    ledger_path = tmp_path / 'browser-publish-reservations.sqlite3'
    state = {'accounts': [{'id': identity, 'platform': 'X'} for identity in ('a', 'b', 'c')], 'contents': [
        {'id': 'new', 'title': 'Synthetic verified receipt', 'deliveries': {
            'X': {'status': 'verified', 'accountId': 'a', 'externalId': 'old-summary-post'}}},
        {'id': 'pending', 'deliveries': {'X': {'status': 'verified', 'accountId': 'b', 'externalId': 'unconfirmed'}}},
        {'id': 'legacy', 'deliveries': {'X': {'status': 'verified', 'accountId': 'c', 'externalId': 'legacy-post'}}},
        {'id': 'orphan', 'deliveries': {'X': {'status': 'verified', 'accountId': 'c', 'externalId': 'orphan-post', 'jobId': 'missing-job'}}},
    ]}
    state_path.write_text(json.dumps({'state': state}), encoding='utf-8')
    store = BrowserPublishReservations(ledger_path)

    def reserve(content, account, job):
        key = (content, 'X', account)
        claimed, record = store.reserve(key)
        assert claimed
        store.attach_job(key, job, record['attempt_id'])

    reserve('new', 'a', 'x-current')
    reserve('new', 'b', 'x-other-account')
    reserve('pending', 'b', 'x-pending')
    first = store.confirm_published('x-current', external_id='real-post', note='Synthetic confirmation', actor_id='operator')
    store.confirm_published('x-other-account', external_id='other-post', note='Synthetic second account', actor_id='operator')
    store.record_status('x-pending', {'status': 'submitted_unknown', 'requires_requery': True, 'external_id': 'unconfirmed'})
    state_bytes, ledger_bytes = state_path.read_bytes(), ledger_path.read_bytes()

    def forbidden(*args, **kwargs):
        raise AssertionError('effects queries must not probe or start a browser')

    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', state_path)
    monkeypatch.setattr('apps.api.main.read_browser_launch_status', forbidden)
    monkeypatch.setattr('apps.api.main.launch_platform_session', forbidden)
    client = TestClient(create_app())
    endpoint = '/internal/content/performance'
    response = client.get(endpoint)
    assert response.status_code == 200, response.text
    targets = {(item['content_id'], item['account_id'], item['post_id']): item
               for item in response.json()['data']['targets']}
    assert set(targets) == {('new', 'a', 'real-post'), ('new', 'b', 'other-post'), ('legacy', 'c', 'legacy-post')}
    expected = {'source': 'browser_receipt', 'job_id': 'x-current', 'confirmed_at': first['confirmation']['confirmed_at']}
    assert targets['new', 'a', 'real-post']['publication_evidence'] == expected

    command = {'content_id': 'new', 'platform': 'X', 'account_id': 'a', 'observed_at': '2026-11-10T00:00:00Z', 'metrics': {'views': 12}}
    assert client.post(endpoint, json={**command, 'post_id': 'old-summary-post'}).status_code == 400
    assert client.post(endpoint, json={**command, 'content_id': 'pending', 'account_id': 'b', 'post_id': 'unconfirmed'}).status_code == 400
    recorded = client.post(endpoint, json={**command, 'post_id': 'real-post'})
    assert recorded.status_code == 200 and recorded.json()['data']['publication_evidence'] == expected
    csv_text = 'content_id,platform,account_id,post_id,observed_at,views\nnew,X,b,other-post,2026-11-10T00:00:00Z,0\n'
    imported = client.post(endpoint + ':import', json={'csv_text': csv_text, 'evidence_note': 'Synthetic creator export'})
    assert imported.status_code == 200 and imported.json()['data']['inserted'] == 1
    observations = client.get(endpoint).json()['data']['observations']
    assert {row['publication_evidence']['job_id'] for row in observations} == {'x-current', 'x-other-account'}
    assert (state_path.read_bytes(), ledger_path.read_bytes()) == (state_bytes, ledger_bytes)


def test_effect_import_does_not_fall_back_when_receipt_store_is_corrupt(tmp_path, monkeypatch):
    path = tmp_path / 'state.json'
    path.write_text(json.dumps({'state': {'accounts': [{'id': 'a', 'platform': 'X'}],
        'contents': [{'id': 'c', 'deliveries': {'X': {'status': 'verified', 'accountId': 'a', 'externalId': 'p'}}}]}}), encoding='utf-8')
    path.with_name('browser-publish-reservations.sqlite3').write_bytes(b'synthetic corrupt ledger')
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', path)
    client = TestClient(create_app())
    endpoint = '/internal/content/performance'
    assert client.get(endpoint).status_code == 503
    result = client.post(endpoint, json={'content_id': 'c', 'platform': 'X', 'account_id': 'a', 'post_id': 'p',
                                        'metrics': {'views': 1}, 'observed_at': '2026-11-10T00:00:00Z'})
    assert result.status_code == 503 and result.json()['detail']['code'] == 'PERFORMANCE_TARGETS_UNAVAILABLE'
    csv_text = 'content_id,platform,account_id,post_id,observed_at,views\nc,X,a,p,2026-11-10T00:00:00Z,1\n'
    imported = client.post(endpoint + ':import', json={'csv_text': csv_text, 'evidence_note': 'Synthetic creator export'})
    assert imported.status_code == 503
    assert not path.with_name('content-performance.sqlite3').exists()


def test_douyin_xlsx_requires_verified_work_and_converts_ratio_values(tmp_path, monkeypatch):
    sheet_ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rel_ns = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    headers = '作品名称 发布时间 体裁 审核状态 播放量 完播率 5s完播率 封面点击率 2s跳出率 平均播放时长 点赞量 分享量 评论量 收藏量 主页访问量 粉丝增量'.split()
    values = ['Fixture report text', '2026-10-14 08:22:13', '视频', '公开', '547', '0.074010', '-', '-',
              '0.625978', '-', '12', '0', '14', '3', '-', '-']
    source = BytesIO()
    with ZipFile(source, 'w') as workbook:
        workbook.writestr('xl/workbook.xml', f'<workbook xmlns="{sheet_ns}" xmlns:r="{rel_ns}"><sheets><sheet r:id="rId1"/></sheets></workbook>')
        workbook.writestr('xl/_rels/workbook.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        strings = ''.join(f'<si><t>{escape(value)}</t></si>' for value in headers + values)
        workbook.writestr('xl/sharedStrings.xml', f'<sst xmlns="{sheet_ns}">{strings}</sst>')
        rows = []
        for line in (1, 2):
            cells = ''.join(f'<c r="{chr(65 + i)}{line}" t="s"><v>{(line - 1) * len(headers) + i}</v></c>' for i in range(len(headers)))
            rows.append(f'<row r="{line}">{cells}</row>')
        workbook.writestr('xl/worksheets/sheet1.xml', f'<worksheet xmlns="{sheet_ns}"><sheetData>{"".join(rows)}</sheetData></worksheet>')

    state_path = tmp_path / 'state.json'
    state_path.write_text(json.dumps({'state': {'accounts': [{'id': 'a', 'platform': '抖音'}],
        'contents': [{'id': 'c', 'title': 'Fixture'}]}}), encoding='utf-8')
    ledger = BrowserPublishReservations(tmp_path / 'browser-publish-reservations.sqlite3')
    key = ('c', '抖音', 'a')
    _, claim = ledger.reserve(key)
    ledger.attach_job(key, 'original-job', claim['attempt_id'])
    ledger.record_status('original-job', {'status': 'publish_submitted', 'requires_requery': True})
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', state_path)
    client = TestClient(create_app())
    path = '/internal/content/performance:import'
    encoded = b64encode(source.getvalue()).decode('ascii')
    preview = client.post(path, json={'xlsx_base64': encoded, 'preview': True})
    assert preview.json()['data']['rows'] == [{'line': 2, 'title': 'Fixture report text', 'published_at': '2026-10-14 08:22:13'}]
    command = {'xlsx_base64': encoded, 'line': 2, 'observed_at': '2026-11-10T09:00:00+08:00', 'evidence_note': 'Source report',
               'content_id': 'c', 'account_id': 'a', 'post_id': '000123456789012345678'}
    assert client.post(path, json=command).status_code == 400
    assert not state_path.with_name('content-performance.sqlite3').exists()

    ledger.confirm_published('original-job', external_id=command['post_id'], note='Fixture verification', actor_id='operator')
    assert client.post(path, json={**command, 'account_id': 'other'}).status_code == 400
    assert client.post(path, json={**command, 'xlsx_base64': 'invalid!'}).status_code == 400
    assert client.post(path, json={**command, 'line': 1}).status_code == 400
    saved_state = state_path.read_text(encoding='utf-8')
    state_path.write_text(saved_state.replace('Fixture', 'Another work'), encoding='utf-8')
    assert client.post(path, json=command).status_code == 400
    state_path.write_text(saved_state, encoding='utf-8')
    assert client.post(path, json=command).json()['data']['inserted'] == 1
    assert client.post(path, json=command).json()['data']['replayed'] == 1
    row, = client.get('/internal/content/performance').json()['data']['observations']
    assert row['source'] == 'operator_douyin_xlsx'
    assert row['publication_evidence']['job_id'] == 'original-job'
    assert row['metrics'] == {'views': 547, 'likes': 12, 'comments': 14, 'saves': 3, 'shares': 0,
                              'completion_pct': 7.401, 'bounce_2s_pct': 62.5978}
    assert row['import_evidence']['exported_publish_time'] == values[1]
