from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4
import pytest

from fastapi.testclient import TestClient

import apps.api.main as api
from modules.knowledge import KnowledgeCoreService, KnowledgeError, KnowledgeService
import modules.knowledge.core_service as core_module
from modules.operations import LOCAL_ORG_ID
from modules.provenance import RightsService, SourceService


def _verified_core(source, rights_service, knowledge, core_service, *, claim_options=None, evidence_options=None, rights_options=None):
    org_id, actor_id = LOCAL_ORG_ID, uuid4()
    captured = source.ingest(
        org_id=org_id, actor_id=actor_id, trace_id="support-core", idempotency_key="support-source",
        source_type="url", canonical_url="https://support.example/knowledge",
        content="Jev 的输出按预先定义的类型约束返回。",
    )
    snapshot_id = captured["snapshot"]["id"]
    source.transition_snapshot(org_id=org_id, snapshot_id=snapshot_id, actor_id=actor_id,
        trace_id="support-core", idempotency_key="support-source-quarantine", action="quarantine", expected_version=0)
    source.transition_snapshot(org_id=org_id, snapshot_id=snapshot_id, actor_id=actor_id,
        trace_id="support-core", idempotency_key="support-source-usable", action="mark_usable", expected_version=1)
    rights = rights_service.create_version(
        org_id=org_id, rights_record_id=uuid4(), actor_id=actor_id, trace_id="support-core",
        idempotency_key="support-rights", source_snapshot_ids=[snapshot_id], license_ref="license:support",
        rights_holder="Support test", permitted_regions=["CN"], permitted_locales=["zh-CN"],
        permitted_media=["text"], permitted_use="derivative", terms_snapshot_hash="f" * 64,
        policy_rule_version="test-v1", **{'valid_to':(datetime.now(timezone.utc) + timedelta(days=1)).isoformat().replace("+00:00", "Z"),**(rights_options or {})},
    )
    rights = rights_service.verify_version(
        org_id=org_id, rights_record_id=rights["rights_record"]["id"], version_id=rights["version"]["id"],
        actor_id=actor_id, trace_id="support-core", idempotency_key="support-rights-verify",
        expected_version=1, verification_reason="fixture reviewed",
    )
    entity = knowledge.create_entity(org_id=org_id, actor_id=actor_id, trace_id="support-core",
        idempotency_key="support-entity", canonical_name="Jev")
    claim = knowledge.create_claim(org_id=org_id, actor_id=actor_id, trace_id="support-core",
        idempotency_key="support-claim", entity_ids=[entity["entity"]["id"]],
        statement="Jev 的输出按预先定义的类型约束返回。", fact_type="product_behavior",
        **{'applicable_locales':["zh-CN"],**(claim_options or {})})
    evidence = knowledge.create_evidence(org_id=org_id, actor_id=actor_id, trace_id="support-core",
        idempotency_key="support-evidence", source_snapshot_id=snapshot_id, claim_id=claim["claim"]["id"],
        rights_record_version_id=rights["version"]["id"], quote="输出按预先定义的类型约束返回。", locator="paragraph:1",**(evidence_options or {}))
    knowledge.validate_evidence(org_id=org_id, evidence_id=evidence["evidence"]["id"], actor_id=actor_id,
        trace_id="support-core", idempotency_key="support-evidence-validate", expected_version=0)
    knowledge.verify_claim(org_id=org_id, claim_id=claim["claim"]["id"], actor_id=actor_id,
        trace_id="support-core", idempotency_key="support-claim-verify", expected_version=0)
    created = core_service.create_core(org_id=org_id, actor_id=actor_id, trace_id="support-core",
        idempotency_key="support-core-create", entity_ids=[entity["entity"]["id"]],
        claim_ids=[claim["claim"]["id"]], evidence_ids=[evidence["evidence"]["id"]])
    validated = core_service.validate_core(org_id=org_id, core_id=created["core"]["id"], actor_id=actor_id,
        trace_id="support-core", idempotency_key="support-core-validate", expected_version=1)
    return created["core"]["id"], validated["version"]["id"], validated["version"]["content_hash"], evidence["evidence"]["id"]


def test_support_reply_uses_bound_verified_claims_and_validates_model_evidence_refs(tmp_path, monkeypatch):
    source = SourceService(tmp_path / "support.db")
    rights = RightsService(connection=source._connection)
    knowledge = KnowledgeService(connection=source._connection)
    core_service = KnowledgeCoreService(connection=source._connection)
    core_id, version_id, content_hash, evidence_id = _verified_core(source, rights, knowledge, core_service)
    state_path = tmp_path / "console-state.json"
    state_path.write_text(json.dumps({"state": {
        "accounts": [{"id": "account-a", "platform": "抖音", "name": "Support", "locale": "zh-CN"}],
        "settings": {
            "supportKnowledge": {"account-a": "问：Jev 的输出受什么约束？\n答：这段文本不能进入已验证模型上下文。"},
            "supportKnowledgeCore": {"account-a": {"core_id": core_id, "version_id": version_id, "content_hash": content_hash}},
        },
    }}), encoding="utf-8")
    monkeypatch.setattr(api, "CONSOLE_STATE_PATH", state_path)
    captured = {}

    def generate(**kwargs):
        captured.update(kwargs)
        return {"reply": "Jev 的输出按预先定义的类型约束返回。", "requires_human": False,
                "evidence_refs": [evidence_id]}

    monkeypatch.setattr(api, "generate_structured", generate)
    try:
        client = TestClient(api.create_app(provenance_service=source, rights_service=rights,
            knowledge_service=knowledge, knowledge_core_service=core_service))
        options = client.get("/internal/support/knowledge-cores").json()["data"]
        assert options[0]["core_id"] == core_id and options[0]["version_id"] == version_id
        result = client.post("/internal/support/replies:generate", json={
            "account_id": "account-a", "message": "Jev 的输出受什么约束？",
        }).json()["data"]
        assert result["reply"].startswith("Jev 的输出")
        assert result["requires_human"] is False
        assert result["evidence_refs"] == [evidence_id]
        assert result["knowledge_core_version_id"] == version_id
        assert result["context"]["knowledge_core_content_hash"] == content_hash
        prompt = captured["messages"][1]["content"]
        assert "verified_core_snapshot" in prompt
        assert "这段文本不能进入已验证模型上下文" not in prompt

        wrong_locale_state = json.loads(state_path.read_text(encoding="utf-8"))
        wrong_locale_state["state"]["accounts"][0]["locale"] = "en-US"
        state_path.write_text(json.dumps(wrong_locale_state), encoding="utf-8")
        monkeypatch.setattr(api, "generate_structured", lambda **_: (_ for _ in ()).throw(AssertionError("out-of-scope claim reached model")))
        out_of_scope = client.post("/internal/support/replies:generate", json={
            "account_id": "account-a", "message": "Jev 的输出受什么约束？",
        }).json()["data"]
        assert out_of_scope["reply"] is None and out_of_scope["requires_human"] is True
        assert out_of_scope["human_review_reason"] == "no_relevant_verified_claim"

        state_for_match = json.loads(state_path.read_text(encoding="utf-8"))
        state_for_match["state"]["accounts"][0]["locale"] = "zh-CN"
        state_path.write_text(json.dumps(state_for_match), encoding="utf-8")
        monkeypatch.setattr(api, "generate_structured", lambda **_: {
            "reply": "Jev 的输出按预先定义的类型约束返回。", "requires_human": False,
            "evidence_refs": ["not-an-input-evidence-id"],
        })
        invalid_citation = client.post("/internal/support/replies:generate", json={
            "account_id": "account-a", "message": "Jev 的输出受什么约束？",
        }).json()["data"]
        assert invalid_citation["reply"] is None and invalid_citation["requires_human"] is True
        assert invalid_citation["source"] == "evidence-validation"

        monkeypatch.setattr(api, "generate_structured", lambda **_: (_ for _ in ()).throw(AssertionError("revoked evidence reached model")))
        knowledge.revoke_evidence(org_id=LOCAL_ORG_ID, evidence_id=evidence_id, actor_id=uuid4(), trace_id="support-core",
            idempotency_key="support-evidence-revoke", expected_version=1, reason="test revoked")
        stale = client.post("/internal/support/replies:generate", json={
            "account_id": "account-a", "message": "Jev 的输出受什么约束？",
        }).json()["data"]
        assert stale["reply"] is None and stale["requires_human"] is True
        assert stale["human_review_reason"] == "KNOWLEDGE_EVIDENCE_INSUFFICIENT"
    finally:
        source.close()


@pytest.fixture
def support_case(tmp_path,monkeypatch):
    opened=[]
    def make(**options):
        source=SourceService(tmp_path/'support.db');opened.append(source)
        rights=RightsService(connection=source._connection)
        knowledge=KnowledgeService(connection=source._connection)
        core=KnowledgeCoreService(connection=source._connection)
        core_id,version_id,content_hash,evidence_id=_verified_core(source,rights,knowledge,core,**options)
        binding={'core_id':core_id,'version_id':version_id,'content_hash':content_hash}
        state={'accounts':[{'id':'account-a','name':'Synthetic','platform':'抖音','locale':'zh-CN','region':'CN','product_version':'v1'}],
            'settings':{'supportKnowledgeCore':{'account-a':binding},'supportKnowledge':{'account-a':'Operator text is not verified evidence.'}}}
        path=tmp_path/'console-state.json'
        path.write_text(json.dumps({'state':state}),encoding='utf-8')
        monkeypatch.setattr(api,'CONSOLE_STATE_PATH',path)
        client=TestClient(api.create_app(provenance_service=source,rights_service=rights,knowledge_service=knowledge,knowledge_core_service=core))
        return {'source':source,'rights':rights,'knowledge':knowledge,'core':core,'binding':binding,'evidence_id':evidence_id,
            'state':state,'path':path,'client':client,'snapshot':core.get_verified_snapshot(org_id=LOCAL_ORG_ID,core_id=core_id)}
    yield make
    for source in opened:source.close()


@pytest.mark.parametrize('subject,field,boundary_hours,clock_hours',[
    ('claim','valid_to',1,2),('claim','review_due_at',1,2),('claim','valid_from',-1,-2),
    ('evidence','valid_to',1,2),('evidence','review_due_at',1,2),('evidence','valid_from',-1,-2),
    ('rights','valid_to',1,2),('rights','valid_from',-1,-2),
])
def test_expired_or_not_yet_valid_facts_are_removed_and_never_reach_model(support_case,monkeypatch,subject,field,boundary_hours,clock_hours):
    now=datetime.now(timezone.utc)
    case=support_case(**{subject+'_options':{field:(now+timedelta(hours=boundary_hours)).isoformat()}})
    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):return (now+timedelta(hours=clock_hours)).astimezone(tz) if tz else (now+timedelta(hours=clock_hours)).replace(tzinfo=None)
    monkeypatch.setattr(core_module,'datetime',Clock)
    monkeypatch.setattr(api,'generate_structured',lambda **_:pytest.fail('invalid fact reached external model'))
    with pytest.raises(KnowledgeError) as caught:
        case['core'].get_verified_snapshot(org_id=LOCAL_ORG_ID,core_id=case['binding']['core_id'])
    assert caught.value.code=='KNOWLEDGE_EVIDENCE_INSUFFICIENT'
    assert case['client'].get('/internal/support/knowledge-claims').json()['data']==[]
    assert case['client'].get('/internal/support/knowledge-cores').json()['data']==[]
    result=case['client'].post('/internal/support/replies:generate',json={'account_id':'account-a','message':'Jev 的输出受什么约束？'}).json()['data']
    assert result['reply'] is None and result['requires_human']
    assert result['human_review_reason']=='KNOWLEDGE_EVIDENCE_INSUFFICIENT'


@pytest.mark.parametrize('change,reason',[
    ('binding','SUPPORT_CORE_BINDING_INVALID'),('draft','KNOWLEDGE_CORE_NOT_VERIFIED'),
    ('new_version','KNOWLEDGE_CORE_VERSION_CHANGED'),('claim_stale','KNOWLEDGE_EVIDENCE_INSUFFICIENT'),
    ('source_blocked','KNOWLEDGE_EVIDENCE_INSUFFICIENT'),('rights_revoked','KNOWLEDGE_EVIDENCE_INSUFFICIENT'),
    ('hash_changed','KNOWLEDGE_CORE_STALE'),('foreign_core','TENANT_SCOPE_VIOLATION'),('conflict','KNOWLEDGE_CORE_NOT_VERIFIED'),
])
def test_changed_or_unusable_bindings_fail_closed_with_stable_reasons(support_case,monkeypatch,change,reason):
    case=support_case();actor=uuid4();core=case['core'];snapshot=case['snapshot'];claim=snapshot['claims'][0]
    if change=='binding':case['state']['settings']['supportKnowledgeCore']['account-a']={'core_id':case['binding']['core_id']}
    elif change in {'draft','new_version'}:
        refreshed=core.refresh_core(org_id=LOCAL_ORG_ID,core_id=case['binding']['core_id'],actor_id=actor,trace_id='change',idempotency_key='change-refresh',expected_version=2)
        if change=='new_version':core.validate_core(org_id=LOCAL_ORG_ID,core_id=case['binding']['core_id'],actor_id=actor,trace_id='change',idempotency_key='change-validate',expected_version=refreshed['version']['version_no'])
    elif change=='claim_stale':case['knowledge'].mark_claim_freshness(org_id=LOCAL_ORG_ID,claim_id=claim['id'],actor_id=actor,trace_id='change',idempotency_key='change-claim',expected_version=1,freshness_status='stale',reason='Requires review')
    elif change=='source_blocked':case['source'].transition_snapshot(org_id=LOCAL_ORG_ID,snapshot_id=claim['evidence'][0]['source_snapshot_id'],actor_id=actor,trace_id='change',idempotency_key='change-source',expected_version=2,action='block',reason='Source withdrawn')
    elif change=='rights_revoked':
        evidence=case['knowledge'].get_evidence(org_id=LOCAL_ORG_ID,evidence_id=case['evidence_id'])
        rights=json.loads(case['source']._connection.execute('SELECT payload FROM rights_record_versions WHERE id=?',(evidence['rights_record_version_id'],)).fetchone()[0])
        case['rights'].transition_version(org_id=LOCAL_ORG_ID,rights_record_id=rights['rights_record_id'],version_id=rights['id'],actor_id=actor,trace_id='change',idempotency_key='change-rights',action='revoke',expected_version=rights['version_no'],reason='Rights withdrawn')
    elif change=='hash_changed':
        row=case['knowledge'].get_claim(org_id=LOCAL_ORG_ID,claim_id=claim['id']);row['content_hash']='0'*64
        case['source']._connection.execute('UPDATE claims SET payload=? WHERE id=?',(json.dumps(row),claim['id']));case['source']._connection.commit()
    elif change=='conflict':
        first=case['knowledge'].get_claim(org_id=LOCAL_ORG_ID,claim_id=claim['id'])
        second=case['knowledge'].create_claim(org_id=LOCAL_ORG_ID,actor_id=actor,trace_id='conflict',idempotency_key='conflict-claim',entity_ids=first['entity_ids'],statement='Jev 的输出不受类型约束。',fact_type=first['fact_type'])['claim']
        conflicted=core.create_core(org_id=LOCAL_ORG_ID,actor_id=actor,trace_id='conflict',idempotency_key='conflict-core',claim_ids=[first['id'],second['id']])
        assert conflicted['conflict_set_ids']
        case['state']['settings']['supportKnowledgeCore']['account-a']={'core_id':conflicted['core']['id'],'version_id':conflicted['version']['id'],'content_hash':conflicted['version']['content_hash']}
    elif change=='foreign_core':
        with pytest.raises(KnowledgeError) as caught:core.get_verified_snapshot(org_id=uuid4(),core_id=case['binding']['core_id'])
        assert caught.value.code==reason
        return
    case['path'].write_text(json.dumps({'state':case['state']}),encoding='utf-8')
    monkeypatch.setattr(api,'generate_structured',lambda **_:pytest.fail('unusable binding reached model'))
    result=case['client'].post('/internal/support/replies:generate',json={'account_id':'account-a','message':'Jev 的输出受什么约束？'}).json()['data']
    assert result['reply'] is None and result['requires_human'] and result['human_review_reason']==reason


@pytest.mark.parametrize('field,value',[('locale','en-US'),('region','US'),('product_version','v2'),('region',''),('product_version','')])
def test_claim_scope_must_match_known_account_context(support_case,monkeypatch,field,value):
    case=support_case(claim_options={'applicable_regions':['CN'],'applicable_versions':['v1']})
    case['state']['accounts'][0][field]=value;case['path'].write_text(json.dumps({'state':case['state']}),encoding='utf-8')
    monkeypatch.setattr(api,'generate_structured',lambda **_:pytest.fail('out of scope fact reached model'))
    result=case['client'].post('/internal/support/replies:generate',json={'account_id':'account-a','message':'Jev 的输出受什么约束？'}).json()['data']
    assert result['reply'] is None and result['requires_human'] and result['human_review_reason']=='no_relevant_verified_claim'


@pytest.mark.parametrize('refs',[None,[],'not-a-list',['not-input'],[42]])
def test_model_reply_requires_nonempty_input_evidence_ids(support_case,monkeypatch,refs):
    case=support_case()
    monkeypatch.setattr(api,'generate_structured',lambda **_:{'reply':'Jev 的输出按预先定义的类型约束返回。','requires_human':False,'evidence_refs':refs})
    result=case['client'].post('/internal/support/replies:generate',json={'account_id':'account-a','message':'Jev 的输出受什么约束？'}).json()['data']
    assert result['reply'] is None and result['requires_human'] and result['source']=='evidence-validation'


def test_build_is_idempotent_and_rejects_invalid_or_expired_facts(support_case,monkeypatch):
    case=support_case();client=case['client'];claim_id=case['snapshot']['claims'][0]['id']
    command={'claim_ids':[claim_id]};headers={'Idempotency-Key':'synthetic-build'}
    built=client.post('/internal/support/knowledge-cores:build',json=command,headers=headers)
    assert built.status_code==200,built.text
    data=built.json()['data'];assert data['status']=='verified' and data['claim_count']==1
    assert client.post('/internal/support/knowledge-cores:build',json=command,headers=headers).json()['data']==data
    for invalid in [[],[claim_id]*51,'invalid']:
        assert client.post('/internal/support/knowledge-cores:build',json={'claim_ids':invalid}).status_code==400
    case['knowledge'].revoke_evidence(org_id=LOCAL_ORG_ID,evidence_id=case['evidence_id'],actor_id=uuid4(),trace_id='build',idempotency_key='build-revoke',expected_version=1,reason='Evidence withdrawn')
    failed=client.post('/internal/support/knowledge-cores:build',json=command,headers={'Idempotency-Key':'new-invalid-build'})
    assert failed.status_code==409,failed.text
    detail=failed.json()['detail']['details'];assert detail.get('requires_review') and detail.get('core_status')=='draft',failed.text
    assert client.get('/internal/support/knowledge-cores').json()['data']==[]
    replay=client.post('/internal/support/knowledge-cores:build',json=command,headers=headers)
    assert replay.status_code==409,replay.text


@pytest.mark.parametrize('role,allowed',[('reviewer',True),('operator',False),('editor',False),('viewer',False)])
def test_build_requires_server_bound_review_permission(support_case,tmp_path,monkeypatch,role,allowed):
    from modules.iam.infrastructure.console_auth import ConsoleAuthStore
    case=support_case();origin='http://127.0.0.1:18766'
    monkeypatch.setenv('WORKFLOW_MODE','production');monkeypatch.setenv('WORKFLOW_WEB_ORIGIN',origin)
    monkeypatch.setattr(api,'PROJECT_ROOT',tmp_path)
    auth=ConsoleAuthStore(tmp_path/'auth.sqlite3');auth.create_user('owner','synthetic knowledge password',['owner']);auth.create_user(role,'synthetic knowledge password',[role])
    app=api.create_app(provenance_service=case['source'],rights_service=case['rights'],knowledge_service=case['knowledge'],knowledge_core_service=case['core'],console_auth_store=auth)
    client=TestClient(app)
    login=client.post('/internal/auth/login',headers={'Origin':origin},json={'username':role,'password':'synthetic knowledge password'})
    assert login.status_code==200,login.text
    client.headers.update({'Origin':origin,'X-CSRF-Token':login.json()['data']['csrf_token']})
    assert client.get('/internal/support/knowledge-claims').status_code==200
    before=len(case['core'].list_cores(org_id=LOCAL_ORG_ID))
    response=client.post('/internal/support/knowledge-cores:build',headers={'X-Role':'owner','Idempotency-Key':'role-build-'+role},json={'claim_ids':[case['snapshot']['claims'][0]['id']]})
    assert response.status_code==(200 if allowed else 403),response.text
    assert len(case['core'].list_cores(org_id=LOCAL_ORG_ID))==before+(1 if allowed else 0)
