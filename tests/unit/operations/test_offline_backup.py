import json
from pathlib import Path
import sqlite3
import jsonschema
import subprocess
import sys

import pytest

from adapters.platform_browser.reservations import BrowserPublishReservations
from modules.operations import OperationsPolicyStore
from modules.operations.content_queue import ContentQueue
from modules.operations.offline_backup import create_offline_backup, restore_offline_backup
from modules.operations.business_backup import BusinessBackupError
from modules.support.browser_reply_store import BrowserReplyStore
from modules.content_studio.draft_revisions import DraftRevisionStore
from modules.content_studio.impact_tracking import ContentImpactTracker
from modules.content_studio.costs import ContentCostStore, measure_studio_call


@pytest.fixture
def workspace(tmp_path):
    root=tmp_path/'source';local=root/'.local';local.mkdir(parents=True)
    policy=OperationsPolicyStore(local/'operations-policy.json');policy.update_stop(paused=True,reason='合成离线演练')
    content={'id':'content','status':'ready','approval':{'reviewer_id':'synthetic-reviewer'},'variants':[{'platform':'X'}]}
    state={'tasks':[], 'accounts':[{'id':'acct','platform':'X','status':'connected'}], 'contents':[content], 'inbox':[], 'settings':{'runMode':'manual_export','apiKey':'synthetic-secret'}}
    (local/'workflow-state.json').write_text(json.dumps({'state':state,'revision':'old-revision'}),encoding='utf-8')
    queue=ContentQueue(local/'content-publish-queue.sqlite3');jid=queue.add(content,'X','acct');queue.claim(jid,'acct');queue.update(jid,'outcome_unknown')
    store=BrowserPublishReservations(local/'browser-publish-reservations.sqlite3');store.reserve(('content','X','acct'));store.attach_job(('content','X','acct'),'job-1');store.record_status('job-1',{'status':'submitted_unknown','requires_requery':True})
    impact_content={'id':'c12-draft','title':'Synthetic impact draft','status':'review','sourceRecord':{'library':{'snapshot_id':'snapshot-offline'}}}
    revisions=DraftRevisionStore(local/'draft-revisions.sqlite3')
    with revisions.transition(None,{'contents':[impact_content]},actor_id='offline-fixture'):
        pass
    class Library:
        def get(self,snapshot_id):
            return {'source':{'id':'source-offline'},'snapshot':{'id':snapshot_id,'source_id':'source-offline','content_hash':'a'*64,'status':'revoked'},'material':{'title':'Synthetic offline source'}}
    class Briefs:
        def get(self,**kwargs): raise LookupError('not used in fixture')
    class Contributions:
        def list_for_draft(self,**kwargs): return []
    tracker=ContentImpactTracker(local/'content-impact-tracking.sqlite3',source_library=Library(),topic_brief_service=Briefs(),
        contribution_service=Contributions(),revision_store=revisions,org_id='offline-fixture',
        read_state=lambda:{'contents':[impact_content]},read_browser_reservations=lambda:[],read_publish_receipts=lambda:[])
    tracker.create_case(source_snapshot_id='snapshot-offline',issue_type='withdrawal',reason='Synthetic rights withdrawal',
        actor_id='offline-fixture',idempotency_key='offline-c12-case-001')
    replies=BrowserReplyStore(local/'support-browser/replies.sqlite3')
    replies.ingest('acct','content',{'id':'comment','video_id':'video','author':'fixture','text':'fixture'})
    replies.claim('acct','comment','reply',daily_limit=5,interval=0,timezone_name='UTC');replies.update('acct','comment','outcome_unknown')
    status=local/'platform-browser-jobs/X/job-1/status.json';status.parent.mkdir(parents=True)
    status.write_text(json.dumps({'job_id':'job-1','platform':'X','account_key':'acct','status':'submitted_unknown','requires_requery':True,'runner_pid':999,'url':'https://invalid/?token=synthetic-secret'}))
    for relative in ('console-auth.sqlite3','browser-accounts/acct/Cookies','platform-browser-accounts/acct/Local State','.env'):
        path=local/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('SYNTHETIC-DO-NOT-READ')
    return root


def test_sqlite_wal_roundtrip_preserves_unknown_facts_and_restores_stopped(workspace,tmp_path,monkeypatch):
    original_open=Path.open
    def guarded(path,*args,**kwargs):
        if path.name in {'Cookies','Local State','console-auth.sqlite3','.env'}:raise AssertionError('credential file read')
        return original_open(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',guarded)
    keeper=sqlite3.connect(workspace/'.local/content-publish-queue.sqlite3')
    try:
        keeper.execute('PRAGMA journal_mode=WAL');keeper.execute('PRAGMA wal_autocheckpoint=0')
        keeper.execute("UPDATE queue SET reason='committed-in-wal'");keeper.commit()
        backup=tmp_path/'backup';manifest=create_offline_backup(workspace,backup,offline=True)
        schema=json.loads((Path(__file__).resolve().parents[3]/'packages/contracts/jsonschema/workflow-business-backup.schema.json').read_text())
        jsonschema.validate(manifest,{'$defs':schema['$defs'],'$ref':'#/$defs/offline_manifest'})
        assert all('auth' not in row['path'] and 'Cookies' not in row['path'] for row in manifest['files'])
        restored=tmp_path/'restored';result=restore_offline_backup(backup,restored)
    finally:keeper.close()
    assert result['requires_review'] and result['emergency_stop']
    local=restored/'.local';policy=OperationsPolicyStore(local/'operations-policy.json').get()
    assert policy['emergency_stop'] and not policy['allow_browser_submit'] and not policy['allow_browser_reply']
    assert not policy['automation_controls']['continuous_publish_enabled']
    record=json.loads((local/'workflow-state.json').read_text(encoding='utf-8'))
    assert record['state']['contents'][0]['approval']['reviewer_id']=='synthetic-reviewer'
    assert record['state']['accounts'][0]['status']=='pending' and 'apiKey' not in record['state']['settings']
    assert record['revision']!='old-revision'
    queue=ContentQueue(local/'content-publish-queue.sqlite3').rows()
    assert queue[0]['status']=='outcome_unknown' and queue[0]['reason']=='committed-in-wal'
    assert not BrowserPublishReservations(local/'browser-publish-reservations.sqlite3').reserve(('content','X','acct'))[0]
    assert not BrowserReplyStore(local/'support-browser/replies.sqlite3').claim('acct','comment','again',daily_limit=5,interval=0,timezone_name='UTC')[0]
    status=json.loads((local/'platform-browser-jobs/X/job-1/status.json').read_text())
    assert status['requires_requery'] and 'url' not in status and 'runner_pid' not in status
    revisions=DraftRevisionStore(local/'draft-revisions.sqlite3').list_revisions('c12-draft')
    assert len(revisions)==1 and revisions[0]['snapshot']['sourceRecord']['library']['snapshot_id']=='snapshot-offline'
    with sqlite3.connect(local/'content-impact-tracking.sqlite3') as connection:
        assert connection.execute('SELECT COUNT(*) FROM impact_cases').fetchone()[0]==1
        assert connection.execute('SELECT COUNT(*) FROM impact_scans').fetchone()[0]==1
    assert not (local/'console-auth.sqlite3').exists() and not (local/'browser-accounts').exists()


def test_content_costs_restore_manual_and_model_evidence(workspace, tmp_path):
    name = 'content-costs.sqlite3'
    costs = ContentCostStore(workspace / '.local' / name)
    costs.add('content', {'id': '00000000-0000-4000-a000-000000000001', 'category': 'labor', 'currency': 'CNY',
                          'amount_minor': 2501, 'labor_minutes': 25, 'note': 'Fixture time log'}, actor_id='test')
    with costs.measure_job('generation-job', 0):
        measure_studio_call(lambda **_: {'reported_usage': {'input_tokens': 8, 'output_tokens': 3}},
                            lambda: True, purpose='content_studio')
    expected = costs.summary('content', ['generation-job'])
    backup, restored = tmp_path / 'backup', tmp_path / 'restored'
    manifest = create_offline_backup(workspace, backup, offline=True)
    assert any(row['path'].endswith(name) for row in manifest['files'])
    restore_offline_backup(backup, restored)
    assert ContentCostStore(restored / '.local' / name).summary('content', ['generation-job']) == expected


def test_offline_flag_stop_and_new_destination_required(workspace,tmp_path):
    with pytest.raises(BusinessBackupError):create_offline_backup(workspace,tmp_path/'backup')
    existing=tmp_path/'existing';existing.mkdir();(existing/'keep').write_text('keep')
    with pytest.raises(BusinessBackupError):create_offline_backup(workspace,existing,offline=True)
    assert (existing/'keep').read_text()=='keep'
    OperationsPolicyStore(workspace/'.local/operations-policy.json').update_stop(paused=False)
    with pytest.raises(BusinessBackupError):create_offline_backup(workspace,tmp_path/'backup',offline=True)


@pytest.mark.parametrize('path',['../escape','console-auth.sqlite3','browser-accounts/acct/Cookies','CON','C:/escape','platform-browser-jobs/./X/job/status.json'])
def test_restore_rejects_nonallowlisted_paths_before_creating_destination(workspace,tmp_path,path):
    backup=tmp_path/'backup';create_offline_backup(workspace,backup,offline=True)
    manifest=backup/'manifest.json';value=json.loads(manifest.read_text());value['files'][0]['path']=path;manifest.write_text(json.dumps(value))
    with pytest.raises(BusinessBackupError):restore_offline_backup(backup,tmp_path/'restored')
    assert not (tmp_path/'restored').exists()


def test_tampering_and_write_failure_do_not_replace_existing_data(workspace,tmp_path,monkeypatch):
    backup=tmp_path/'backup';create_offline_backup(workspace,backup,offline=True)
    import modules.operations.offline_backup as module
    def fail(*args):raise OSError('synthetic write failure')
    monkeypatch.setattr(module.shutil,'copyfile',fail)
    with pytest.raises(OSError):restore_offline_backup(backup,tmp_path/'restored')
    assert not (tmp_path/'restored').exists()
    (backup/'data/workflow-state.json').write_text('{}')
    with pytest.raises(BusinessBackupError,match='校验'):restore_offline_backup(backup,tmp_path/'restored')
    assert json.loads((workspace/'.local/workflow-state.json').read_text())['revision']=='old-revision'


def test_source_change_during_backup_rejects_snapshot(workspace,tmp_path,monkeypatch):
    import modules.operations.offline_backup as module
    original=module._write_json
    def write(path,value):
        original(path,value)
        if path.name=='workflow-state.json':
            source=workspace/'.local/workflow-state.json';record=json.loads(source.read_text());record['revision']='changed-during-copy';source.write_text(json.dumps(record))
    monkeypatch.setattr(module,'_write_json',write)
    with pytest.raises(BusinessBackupError,match='变化'):create_offline_backup(workspace,tmp_path/'backup',offline=True)
    assert not (tmp_path/'backup').exists()


def test_linked_business_path_is_rejected(workspace,tmp_path,monkeypatch):
    path=workspace/'.local/platform-browser-jobs/X/job-1/job.json'
    try:path.symlink_to(workspace/'.local/console-auth.sqlite3')
    except OSError:
        # Windows without symlink privileges: exercise the OS-reported link gate.
        path.write_text('synthetic linked business file')
        original=Path.is_symlink
        monkeypatch.setattr(Path,'is_symlink',lambda candidate:candidate==path or original(candidate))
    with pytest.raises(BusinessBackupError,match='链接'):create_offline_backup(workspace,tmp_path/'backup',offline=True)


def test_restore_rejects_case_aliases_and_existing_target(workspace,tmp_path):
    backup=tmp_path/'backup';create_offline_backup(workspace,backup,offline=True)
    existing=tmp_path/'existing';existing.mkdir();(existing/'keep').write_text('keep')
    with pytest.raises(BusinessBackupError,match='已存在'):restore_offline_backup(backup,existing)
    assert (existing/'keep').read_text()=='keep'
    path=backup/'manifest.json';manifest=json.loads(path.read_text())
    row=next(row for row in manifest['files'] if row['path'].startswith('platform-browser-jobs/'))
    manifest['files'].append({**row,'path':row['path'].replace('/X/','/x/')})
    path.write_text(json.dumps(manifest))
    with pytest.raises(BusinessBackupError,match='重复'):restore_offline_backup(backup,tmp_path/'restored')
    assert not (tmp_path/'restored').exists()


def test_unregistered_database_tables_are_rejected(workspace,tmp_path):
    with sqlite3.connect(workspace/'.local/publish-receipts.sqlite3') as db:
        db.execute('CREATE TABLE synthetic_users(password_hash TEXT)')
    with pytest.raises(BusinessBackupError,match='结构'):create_offline_backup(workspace,tmp_path/'backup',offline=True)
    assert not (tmp_path/'backup').exists()


def test_cli_requires_offline_and_roundtrips_to_new_directory(workspace,tmp_path):
    root=Path(__file__).resolve().parents[3];script=root/'scripts/workflow-backup.py'
    command=[sys.executable,str(script),'create','--root',str(workspace),'--destination',str(tmp_path/'backup')]
    denied=subprocess.run(command,capture_output=True,timeout=30)
    assert denied.returncode==1 and b'SYNTHETIC-DO-NOT-READ' not in denied.stderr
    created=subprocess.run([*command,'--offline'],capture_output=True,timeout=30)
    assert created.returncode==0,created.stderr
    restored=subprocess.run([sys.executable,str(script),'restore','--backup',str(tmp_path/'backup'),'--destination',str(tmp_path/'restored')],capture_output=True,timeout=30)
    assert restored.returncode==0,restored.stderr
    assert json.loads(restored.stdout)['requires_review']


def test_source_library_material_and_provenance_survive_offline_restore(workspace,tmp_path):
    from apps.workspace_services import create_source_library as ContentSourceLibrary
    from modules.content_studio.source_library import SourceLibraryError
    from modules.content_studio.source_collection import SourceCollectionService
    from uuid import uuid4
    library=ContentSourceLibrary(workspace/'.local/source-library.sqlite3');actor=str(uuid4());reviewer=str(uuid4())
    entry=library.capture({'title':'合成来源','language':'zh-CN','excerpt':'合成实际材料',
        'collection_basis':'owned','collection_note':'隔离恢复演练声明','terms_excerpt':'合成许可仅适用声明范围'},actor_id=actor,idempotency_key='source')
    snapshot=entry['snapshot']['id']
    for action in ('quarantine','mark_usable'):
        entry=library.transition(snapshot,action=action,expected_revision=entry['revision'],reason='合成材料核对',actor_id=reviewer,idempotency_key=action)
    entry=library.declare_rights(snapshot,{'rights_holder':'合成作者','license_ref':'https://example.org/license',
        'permitted_regions':['GLOBAL'],'permitted_locales':['zh-CN'],'permitted_media':['text'],'permitted_use':'derivative'},actor_id=actor,idempotency_key='rights')
    version=entry['rights_versions'][-1]
    library.change_rights(snapshot,version['id'],action='verify',reason='合成核验记录',expected_version=1,actor_id=reviewer,idempotency_key='verify')
    assert library.resolve(snapshot,{'platforms':['X']},actor_id=actor)[1]['rights_status']=='verified_basis'
    entry=library.change_rights(snapshot,version['id'],action='hold_complaint',reason='合成暂停用于验证恢复后边界',expected_version=1,actor_id=reviewer,idempotency_key='hold')
    feed=b'<rss version="2.0"><channel><item><title>Synthetic collection item</title><guid>fixture-1</guid><link>https://example.org/article</link><description>Offline synthetic source excerpt for a collection backup round trip.</description></item></channel></rss>'
    collection=SourceCollectionService(library,fetcher=lambda *args:{'status':200,'headers':{'ETag':'"fixture-v1"'},'body':feed,'content_type':'application/rss+xml'})
    subscription=collection.create_subscription({'url':'https://example.org/feed.xml','type':'rss_atom','language':'en-US',
        'collection_basis':'public_reference','collection_note':'合成备份演练声明','interval_seconds':86400},actor_id=actor,idempotency_key='collection-create')
    subscription=collection.transition(subscription['subscription_id'],action='enable',expected_revision=1,reason='合成审核启用',actor_id=reviewer,idempotency_key='collection-enable')
    run=collection.run_subscription(subscription['subscription_id'],actor_id=actor,idempotency_key='collection-run',force=True)
    assert run['new']==1 and collection.get_run(run['run_id'])['decisions'][0]['snapshot_id']
    events=library.sources.events(org_id=library.org_id);rights_events=library.rights.events(org_id=library.org_id)
    guard_count=library.connection.execute('SELECT COUNT(*) FROM rights_guard_decisions').fetchone()[0]
    library.close()
    backup=tmp_path/'source-backup';manifest=create_offline_backup(workspace,backup,offline=True)
    assert any(row['path']=='source-library.sqlite3' for row in manifest['files'])
    destination=tmp_path/'restored-source';restore_offline_backup(backup,destination)
    restored=ContentSourceLibrary(destination/'.local/source-library.sqlite3')
    try:
        saved=restored.get(snapshot)
        assert saved==entry and saved['rights_record']['status']=='complaint_hold'
        assert restored.sources.events(org_id=restored.org_id)==events and restored.rights.events(org_id=restored.org_id)==rights_events
        assert restored.connection.execute('SELECT COUNT(*) FROM rights_guard_decisions').fetchone()[0]==guard_count
        assert restored.connection.execute('PRAGMA user_version').fetchone()[0]==3
        subscriptions=restored.connection.execute('SELECT COUNT(*) FROM studio_source_subscriptions').fetchone()[0]
        runs=restored.connection.execute('SELECT COUNT(*) FROM studio_collection_runs').fetchone()[0]
        decisions=restored.connection.execute('SELECT COUNT(*) FROM studio_collection_decisions').fetchone()[0]
        assert (subscriptions,runs,decisions)==(1,1,1)
        assert SourceCollectionService(restored).list_subscriptions()['items'][0]['status']=='enabled'
        with pytest.raises(SourceLibraryError,match='失效'):restored.resolve(snapshot,{'platforms':['X']},actor_id=actor)
        with pytest.raises(sqlite3.IntegrityError):restored.connection.execute('DELETE FROM studio_source_materials WHERE snapshot_id=?',(snapshot,))
        restored.connection.rollback()
    finally:restored.close()


def test_topic_grounding_knowledge_records_survive_offline_restore(workspace,tmp_path):
    from uuid import uuid4
    from apps.workspace_services import create_source_library as ContentSourceLibrary
    from modules.knowledge import KnowledgeService

    library=ContentSourceLibrary(workspace/'.local/source-library.sqlite3')
    actor,reviewer=str(uuid4()),str(uuid4());org_id=library.org_id
    excerpt='The synthetic system keeps an auditable source locator.'
    entry=library.capture({'title':'Synthetic grounding record','author':'Fixture author','language':'en-US',
        'excerpt':excerpt,'method':'manual',
        'collection_basis':'owned','collection_note':'Synthetic offline recovery test.',
        'terms_excerpt':'Synthetic permission for derivative text.'},actor_id=actor,idempotency_key='c05-source')
    for action in ('quarantine','mark_usable'):
        entry=library.transition(entry['snapshot']['id'],action=action,expected_revision=entry['revision'],
            reason='Synthetic offline recovery fixture',actor_id=reviewer,idempotency_key='c05-'+action)
    entry=library.declare_rights(entry['snapshot']['id'],{'rights_holder':'Fixture author',
        'license_ref':'https://example.org/fixture-license','permitted_regions':['US'],
        'permitted_locales':['en-US'],'permitted_media':['text'],'permitted_use':'derivative'},
        actor_id=actor,idempotency_key='c05-rights')
    rights=entry['rights_versions'][-1]
    library.change_rights(entry['snapshot']['id'],rights['id'],action='verify',reason='Synthetic rights review',
        expected_version=rights['version_no'],actor_id=reviewer,idempotency_key='c05-verify-rights')

    knowledge=KnowledgeService(connection=library.connection)
    claim=knowledge.create_claim(org_id=org_id,actor_id=actor,trace_id='c05-backup',
        idempotency_key='c05-claim',entity_ids=[],statement='The synthetic system keeps an auditable source locator.',
        applicable_regions=['US'],applicable_locales=['en-US'])['claim']
    evidence=knowledge.create_evidence(org_id=org_id,actor_id=actor,trace_id='c05-backup',
        idempotency_key='c05-evidence',source_snapshot_id=entry['snapshot']['id'],claim_id=claim['id'],
        rights_record_version_id=rights['id'],quote='auditable source locator',
        locator=f"excerpt:chars:{excerpt.index('auditable source locator')}-{excerpt.index('auditable source locator')+len('auditable source locator')}",
        applicable_regions=['US'],applicable_locales=['en-US'])['evidence']
    evidence=knowledge.validate_evidence(org_id=org_id,evidence_id=evidence['id'],actor_id=reviewer,
        trace_id='c05-backup',idempotency_key='c05-evidence-valid',expected_version=0,
        reason='Synthetic exact quote and scope review')['evidence']
    claim=knowledge.transition_claim(org_id=org_id,claim_id=claim['id'],actor_id=reviewer,
        trace_id='c05-backup',idempotency_key='c05-claim-verified',action='verify',expected_version=0,
        reason='Synthetic evidence linked')['claim']
    saved_events=knowledge.events(org_id=org_id)
    assert claim['status']=='verified' and evidence['status']=='valid' and saved_events
    library.close()

    backup=tmp_path/'grounding-backup';create_offline_backup(workspace,backup,offline=True)
    destination=tmp_path/'grounding-restored';restore_offline_backup(backup,destination)
    restored=ContentSourceLibrary(destination/'.local/source-library.sqlite3')
    try:
        knowledge=KnowledgeService(connection=restored.connection)
        assert knowledge.get_claim(org_id=org_id,claim_id=claim['id'])==claim
        assert knowledge.get_evidence(org_id=org_id,evidence_id=evidence['id'])==evidence
        assert knowledge.events(org_id=org_id)==saved_events
        assert knowledge.evidence_for_claim(org_id=org_id,claim_id=claim['id'])[0]['id']==evidence['id']
        assert restored.get(entry['snapshot']['id'])['material']['excerpt']=='The synthetic system keeps an auditable source locator.'
    finally:restored.close()


def test_terminology_and_approved_memory_survive_offline_restore(workspace,tmp_path):
    from uuid import uuid4
    from modules.production import TerminologyService

    org_id, actor = str(uuid4()), str(uuid4())
    connection = sqlite3.connect(workspace/'.local/terminology.sqlite3', check_same_thread=False)
    service = TerminologyService(connection=connection)
    glossary = service.create_glossary(
        org_id=org_id, actor_id=actor, trace_id='c06-backup', idempotency_key='c06-glossary',
        locale='en-US', entries=[{'source':'检索增强生成','target':'retrieval-augmented generation'}],
        locked_product_names=['Acme Pro'],
    )
    memory = service.add_memory(
        org_id=org_id, actor_id=actor, trace_id='c06-backup', idempotency_key='c06-memory',
        locale='en-US', source_text='Acme Pro supports retrieval.',
        target_text='Acme Pro supports retrieval.',
    )
    connection.close()

    backup=tmp_path/'terminology-backup';manifest=create_offline_backup(workspace,backup,offline=True)
    assert any(row['path']=='terminology.sqlite3' for row in manifest['files'])
    destination=tmp_path/'terminology-restored';restore_offline_backup(backup,destination)
    restored_connection=sqlite3.connect(destination/'.local/terminology.sqlite3',check_same_thread=False)
    try:
        restored=TerminologyService(connection=restored_connection)
        assert restored.latest_glossary(org_id=org_id,locale='en-US')==glossary
        assert restored.suggestions(org_id=org_id,locale='en-US',source_text='Acme Pro supports retrieval.')==[memory]
        assert restored_connection.execute('SELECT COUNT(*) FROM production_terminology_commands').fetchone()[0]==2
    finally:
        restored_connection.close()


def test_topic_intelligence_database_is_allowlisted_and_restores_score_history(workspace,tmp_path):
    from modules.topic import TopicOpportunityService,TopicSignalImportService

    database=workspace/'.local/topic-intelligence.sqlite3'
    signals=TopicSignalImportService(database);opportunities=TopicOpportunityService(signals,database)
    org_id,actor_id='00000000-0000-4000-8000-000000000001','00000000-0000-4000-8000-000000000071'
    signal=signals.import_json(org_id=org_id,actor_id=actor_id,trace_id='backup-topic',
        idempotency_key='backup-topic-signal',rows=[{'source_type':'manual','source_ref':'c03:fixture',
            'captured_at':'2026-11-03T00:00:00Z','locale':'en-US','region':'US','title':'Synthetic systems topic',
            'summary':'A human-entered editorial angle.','usage_rights_status':'verified',
            'terms_snapshot_ref':'a'*64,'license_ref':None,'permitted_use':'editorial','confidence':0.5}])['results'][0]['signal_id']
    scored=opportunities.score(org_id=org_id,actor_id=actor_id,trace_id='backup-topic',
        idempotency_key='backup-topic-score',signal_ids=[signal],canonical_topic='Synthetic systems topic',
        scores={'demand':80,'relevance':70,'evidence_availability':60,'differentiation':50,
            'timeliness':40,'cost':20,'risk':10},expires_at='2099-01-01T00:00:00Z')
    opportunities.close();signals.close()

    backup=tmp_path/'topic-backup';manifest=create_offline_backup(workspace,backup,offline=True)
    assert any(row['path']=='topic-intelligence.sqlite3' for row in manifest['files'])
    destination=tmp_path/'topic-restored';restore_offline_backup(backup,destination)
    restored_db=destination/'.local/topic-intelligence.sqlite3'
    with sqlite3.connect(restored_db) as connection:
        tables={row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    assert tables=={'topic_signals','topic_signal_imports','topic_signal_events','topic_scoring_versions',
        'topic_opportunities','topic_score_snapshots','topic_score_snapshot_verifications',
        'topic_opportunity_commands','topic_opportunity_events','topic_opportunity_state_events'}
    restored_signals=TopicSignalImportService(restored_db);restored=TopicOpportunityService(restored_signals,restored_db)
    try:
        assert restored.get(org_id=org_id,opportunity_id=scored['opportunity']['id'])==scored['opportunity']
        assert restored.recompute_snapshot(org_id=org_id,snapshot_id=scored['snapshot']['id'])==scored['snapshot']
        assert len(restored.scored_events(org_id=org_id))==1
    finally:
        restored.close();restored_signals.close()
