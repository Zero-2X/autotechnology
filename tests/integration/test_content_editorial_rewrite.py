from fastapi.testclient import TestClient
from apps.api.main import create_app


def test_generation_repairs_a_source_claim_once_and_preserves_evidence(monkeypatch):
    calls=[]
    def model(**kwargs):
        calls.append(kwargs['purpose'])
        body='官方没有提供实测数据。' if len(calls)==1 else '本账号未做独立实测。可以拿一个模糊工单，看看输出是否符合预设选项。'
        return {'canonical':{'title':'Jev','body':'一个输入与失败边界的例子。'*20},'variants':[{'platform':'小红书','title':'Jev','body':body,'hashtags':[],'cta':''}], 'request_id':str(len(calls))}
    monkeypatch.setattr('apps.api.main.generate_structured',model)
    response=TestClient(create_app()).post('/internal/content/studio:generate',json={'topic':'Jev','platforms':['小红书'],'source_text':'Jev输出类型受约束。','rights_basis':'quotation'})
    assert response.status_code==200
    data=response.json()['data'];review=data['generation']['editorial_review']
    assert calls==['content_studio','content_studio_editorial_rewrite']
    assert review['before_issues'] and not review['after_issues'] and review['request_id']=='2'
    assert '本账号' in data['variants'][0]['body']


def test_unresolved_revision_remains_visible_instead_of_scoring_as_strong(monkeypatch):
    calls=[]
    def model(**kwargs):
        calls.append(kwargs['purpose'])
        return {'canonical':{'title':'Jev','body':'一个输入与失败边界的例子。'*20},'variants':[{'platform':'小红书','title':'Jev','body':'官方没有提供实测数据。','hashtags':[],'cta':''}]}
    monkeypatch.setattr('apps.api.main.generate_structured',model)
    data=TestClient(create_app()).post('/internal/content/studio:generate',json={'topic':'Jev','platforms':['小红书'],'source_text':'Jev输出类型受约束。'}).json()['data']
    assert len(calls)==2 and data['quality']['editorial_issues']
    assert 'editorial_issues_pending' in data['quality']['risk_flags'] and data['quality']['editorial_score']<=64
