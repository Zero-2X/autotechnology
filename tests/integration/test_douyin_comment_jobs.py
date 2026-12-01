import importlib.util
from pathlib import Path
import asyncio
import json
from uuid import uuid4
import pytest

from modules.support.context import resolve_support_context
from apps.workspace_services import create_source_library as ContentSourceLibrary
from modules.knowledge import KnowledgeCoreService, KnowledgeService
from modules.operations import LOCAL_ORG_ID
from test_support_knowledge_evidence import _verified_core


def load_worker():
    path=Path(__file__).resolve().parents[2]/'scripts/douyin-comment-worker.py'
    spec=importlib.util.spec_from_file_location('support_knowledge_worker_fixture',path)
    worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
    return worker


@pytest.fixture
def worker_knowledge(tmp_path,monkeypatch):
    worker=load_worker();monkeypatch.setattr(worker,'ROOT',tmp_path)
    library=ContentSourceLibrary(tmp_path/'.local/source-library.sqlite3')
    knowledge=KnowledgeService(connection=library.connection);core=KnowledgeCoreService(connection=library.connection)
    core_id,version_id,digest,evidence_id=_verified_core(library.sources,library.rights,knowledge,core)
    state={'accounts':[{'id':'account-a','name':'Synthetic','platform':'抖音','locale':'zh-CN'}],
        'settings':{'supportKnowledgeCore':{'account-a':{'core_id':core_id,'version_id':version_id,'content_hash':digest}}},
        'contents':[{'id':'post','title':'Synthetic post','deliveries':{'抖音':{'status':'verified','accountId':'account-a','externalId':'7696312218916310308'}}}]}
    state_path=tmp_path/'.local/workflow-state.json';state_path.write_text(json.dumps({'state':state}),encoding='utf-8')
    model=lambda **kwargs:{'reply':'Jev 的输出按预先定义的类型约束返回。','requires_human':False,'evidence_refs':[evidence_id]}
    monkeypatch.setattr(worker,'generate_structured',model)
    yield worker,library,knowledge,core,state,state_path,evidence_id,model
    library.close()


def test_api_and_worker_share_durable_source_library_without_http_identity(worker_knowledge,monkeypatch,tmp_path):
    import apps.api.main as api
    from fastapi.testclient import TestClient
    worker,library,knowledge,core,state,state_path,evidence_id,model=worker_knowledge
    monkeypatch.setattr(api,'PROJECT_ROOT',tmp_path);monkeypatch.setattr(api,'CONSOLE_STATE_PATH',state_path)
    monkeypatch.setattr(api,'generate_structured',model)
    monkeypatch.setattr('urllib.request.urlopen',lambda *_args,**_kwargs:pytest.fail('worker borrowed HTTP identity'))
    app=api.create_app();client=TestClient(app)
    listed=client.get('/internal/support/knowledge-cores').json()['data']
    assert listed[0]['version_id']==state['settings']['supportKnowledgeCore']['account-a']['version_id']
    assert app.state.knowledge_service.connection is app.state.content_source_library.connection
    assert app.state.knowledge_core_service.connection is app.state.content_source_library.connection
    reply=client.post('/internal/support/replies:generate',json={'account_id':'account-a','message':'Jev 的输出受什么约束？'}).json()['data']
    local=worker.generate_reply({'account_id':'account-a'},state,{'text':'Jev 的输出受什么约束？'})
    assert reply['context']['knowledge_core_version_id']==local['context']['knowledge_core_version_id']
    assert reply['evidence_refs']==local['evidence_refs']==[evidence_id]
    knowledge.revoke_evidence(org_id=LOCAL_ORG_ID,evidence_id=evidence_id,actor_id=uuid4(),trace_id='shared',idempotency_key='shared-revoke',expected_version=1,reason='Evidence withdrawn')
    assert client.get('/internal/support/knowledge-cores').json()['data']==[]
    refused=worker.generate_reply({'account_id':'account-a'},state,{'text':'Jev 的输出受什么约束？'})
    assert refused['requires_human'] and refused['reply'] is None
    app.state.content_source_library.close()


@pytest.mark.parametrize('change',['unchanged','evidence_revoked','core_refreshed','binding_changed','platform_changed','storage_unavailable','no_binding'])
def test_worker_revalidates_after_preparation_immediately_before_click(worker_knowledge,monkeypatch,tmp_path,change):
    worker,library,knowledge,core,state,state_path,evidence_id,model=worker_knowledge
    store=worker.store_for(tmp_path);store.start_job('synthetic-job','account-a')
    policy={'timezone':'Asia/Shanghai','reply_controls':{'daily_reply':10,'min_reply_interval_seconds':0,'accounts':{'account-a':{'enabled':True,'content_ids':['post']}}}}
    targets=worker.targets_for(state,policy,'account-a')[1]
    command={'job_id':'synthetic-job','account_id':'account-a','targets':targets}
    comment={'id':'comment-1','video_id':targets[0]['video_id'],'author':'Synthetic visitor','text':'Jev 的输出受什么约束？','reply_count':0,'parent_id':'0'}
    clicks=[]
    async def noop(*_args,**_kwargs):pass
    async def no_risk(*_args,**_kwargs):return False
    class Locator:
        @property
        def first(self):return self
        def filter(self,**_kwargs):return self
        def locator(self,*_args,**_kwargs):return self
        async def wait_for(self,**_kwargs):pass
        async def count(self):return 1
        async def click(self):pass
    class Page:
        goto=noop;wait_for_load_state=noop;reload=noop;close=noop
        def locator(self,*_args,**_kwargs):return Locator()
    class NewPage:
        async def __aenter__(self):return self
        async def __aexit__(self,*_args):pass
        @property
        def value(self):
            async def value():return Page()
            return value()
    class Context:
        async def new_page(self):return Page()
        def expect_page(self):return NewPage()
        close=noop
    class Runtime:
        async def __aenter__(self):return self
        async def __aexit__(self,*_args):pass
        @property
        def chromium(self):return self
        async def launch_persistent_context(self,*_args,**_kwargs):return Context()
    class Send:
        async def click(self):clicks.append('send')
    class Operator:
        def __init__(self,*_args):pass
        def attach(self,_page):pass
        async def roots(self,_page):return [comment]
        def validate_page(self,_page):pass
        async def prepare_reply(self,*_args):return Send()
        async def verify_reply(self,*_args):return {'id':'synthetic-reply'}
    class Policy:
        def __init__(self,*_args):pass
        def get(self):return policy
        def guard(self,**_kwargs):return {'allowed':True}
    async def diagnostic(_page,_out,*,stage):
        if stage!='reply-prepared':return
        if change=='evidence_revoked':knowledge.revoke_evidence(org_id=LOCAL_ORG_ID,evidence_id=evidence_id,actor_id=uuid4(),trace_id='worker',idempotency_key='worker-revoke',expected_version=1,reason='Revoked during preparation')
        elif change=='core_refreshed':core.refresh_core(org_id=LOCAL_ORG_ID,core_id=state['settings']['supportKnowledgeCore']['account-a']['core_id'],actor_id=uuid4(),trace_id='worker',idempotency_key='worker-refresh',expected_version=2)
        elif change=='binding_changed':state['settings']['supportKnowledgeCore'].clear()
        elif change=='platform_changed':state['accounts'][0]['platform']='X'
        elif change=='storage_unavailable':monkeypatch.setattr(worker,'ContentSourceLibrary',lambda *_args:(_ for _ in ()).throw(OSError('synthetic storage failure')))
        state_path.write_text(json.dumps({'state':state}),encoding='utf-8')
    if change=='no_binding':
        state['settings']['supportKnowledgeCore'].clear();state['settings']['supportKnowledge']={'account-a':'Operator-only text about output constraints.'}
        state_path.write_text(json.dumps({'state':state}),encoding='utf-8')
    monkeypatch.setattr(worker,'async_playwright',Runtime);monkeypatch.setattr(worker,'OperationsPolicyStore',Policy)
    monkeypatch.setattr(worker,'ensure_browser_action',lambda *_args,**_kwargs:None)
    monkeypatch.setattr(worker,'claim_session_dir',lambda *_args:tmp_path/'synthetic-session')
    monkeypatch.setattr(worker,'platform_risk_notice',no_risk);monkeypatch.setattr(worker,'DouyinCommentOperator',Operator)
    monkeypatch.setattr(worker.runner,'_installed_chromium',lambda:None)
    monkeypatch.setattr(worker.runner,'_wait_for_login',lambda *_args,**_kwargs:asyncio.sleep(0,result=True))
    monkeypatch.setattr(worker.runner,'_click_first',noop);monkeypatch.setattr(worker.runner,'_write_page_diagnostics',diagnostic)
    asyncio.run(worker.execute(command))
    assert store.comments('account-a'),store.jobs()
    receipt=store.comments('account-a')[0]
    assert clicks==(['send'] if change=='unchanged' else []),store.jobs()
    assert receipt['status']==('verified' if change=='unchanged' else 'escalated' if change=='no_binding' else 'deferred'),(receipt,store.jobs())
    if change not in {'unchanged','no_binding'}:
        assert store.claim('account-a','comment-1','Manual later draft',daily_limit=10,interval=0,timezone_name='Asia/Shanghai')[0]


def test_authenticated_runtime_worker_generates_locally_without_http_session(monkeypatch):
    path = Path(__file__).resolve().parents[2] / 'scripts/douyin-comment-worker.py'
    spec = importlib.util.spec_from_file_location('comment_auth_fixture', path)
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    monkeypatch.setenv('WORKFLOW_MODE', 'production')
    def forbidden(*args, **kwargs): raise AssertionError('worker must not borrow a console HTTP identity')
    monkeypatch.setattr('urllib.request.urlopen', forbidden)
    state = {'accounts': [{'id': 'acct', 'platform': '抖音'}], 'settings': {'supportKnowledge': {'acct': '输出类型约束不保证业务判断正确。'}}}
    calls = []
    monkeypatch.setattr(worker, 'generate_reply_draft', lambda command, **kw: calls.append((command, kw)) or {'reply': '需要按实际任务验证。', 'requires_human': False})
    result = worker.generate_reply({'account_id': 'acct', 'api_base': 'http://unused.invalid'}, state, {'text': '它会判断错误吗？'})
    assert result['reply'] == '需要按实际任务验证。'
    assert calls[0][0]['account_id'] == 'acct'
    assert calls[0][1]['state'] is state
    monkeypatch.setattr(worker, 'generate_reply_draft', lambda *a, **kw: (_ for _ in ()).throw(ValueError('fixture failure')))
    fallback = worker.generate_reply({'account_id': 'acct'}, state, {'text': '它会判断错误吗？'})
    assert fallback['context']['knowledge_hash'] == resolve_support_context(state, 'acct')['knowledge_hash']
