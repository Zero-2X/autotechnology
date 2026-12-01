from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from itertools import count
import sqlite3
from threading import Event
from uuid import uuid4

import pytest

from apps.workspace_services import create_source_library as ContentSourceLibrary
from modules.content_studio.source_library import SourceLibraryError
from modules.provenance.source import SourceService,SourceError
from modules.provenance.rights import RightsError
from modules.knowledge import KnowledgeService
from modules.media.workspace_references import WorkspaceMediaReferences
from packages.local_state.media_coordination import media_reference_guard

ACTOR=str(uuid4());REVIEWER=str(uuid4())

def command(**changes):
    return {'title':'合成工程说明','author':'Synthetic Author','language':'en-US','topics':['AI','工程'],
        'source_url':'https://example.org/technical-note','excerpt':'A synthetic source excerpt with measurable engineering limits.',
        'method':'manual','collection_basis':'owned','collection_note':'合成材料用于隔离测试，声明为自有。',
        'terms_url':'https://example.org/terms','terms_excerpt':'Synthetic permission covers the declared use only.',**changes}


@pytest.fixture
def library(tmp_path):
    value=ContentSourceLibrary(tmp_path/'source-library.sqlite3')
    yield value
    value.close()


def capture(library,**changes):return library.capture(command(**changes),actor_id=ACTOR,idempotency_key=str(uuid4()))


def usable(library,entry):
    for action in ('quarantine','mark_usable'):
        entry=library.transition(entry['snapshot']['id'],action=action,expected_revision=entry['revision'],reason='合成核对材料与采集依据',actor_id=REVIEWER,idempotency_key=str(uuid4()))
    return entry


def grant(library,entry,**changes):
    return library.declare_rights(entry['snapshot']['id'],{'rights_holder':'Synthetic Author',
        'license_ref':'https://example.org/license','permitted_regions':['GLOBAL'],'permitted_locales':['en-US','zh-CN'],
        'permitted_media':['text'],'permitted_use':'derivative',**changes},actor_id=ACTOR,idempotency_key=str(uuid4()))


def verified(library,entry,**changes):
    entry=grant(library,entry,**changes);version=entry['rights_versions'][-1]
    return library.change_rights(entry['snapshot']['id'],version['id'],action='verify',reason='合成核对许可及条款范围',expected_version=version['version_no'],actor_id=REVIEWER,idempotency_key=str(uuid4()))


def test_source_library_initialization_waits_for_workspace_scan(tmp_path):
    local = tmp_path / '.local'
    path = local / 'source-library.sqlite3'
    started = Event()

    def initialize():
        started.set()
        library = ContentSourceLibrary(path)
        library.close()

    with ThreadPoolExecutor(max_workers=1) as pool:
        with media_reference_guard(local):
            future = pool.submit(initialize)
            assert started.wait(5)
            with pytest.raises(FutureTimeout):
                future.result(timeout=.3)
            assert not path.exists()
        future.result(timeout=10)
    assert path.is_file()


def test_public_fetch_allows_reference_scan_but_snapshot_commit_waits(tmp_path):
    local = tmp_path / '.local'
    fetch_entered, finish_fetch = Event(), Event()

    def fetch(_):
        fetch_entered.set()
        assert finish_fetch.wait(5)
        return {'excerpt': 'Synthetic fetched excerpt', 'content_hash': 'a' * 64, 'fetched_at': '2026-11-02T00:00:00Z'}

    library = ContentSourceLibrary(local / 'source-library.sqlite3', fetcher=fetch)
    scanner = WorkspaceMediaReferences(tmp_path)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(capture, library, method='public_preview', excerpt='')
            assert fetch_entered.wait(5)
            with media_reference_guard(local):
                before = scanner.collect()
                finish_fetch.set()
                with pytest.raises(FutureTimeout):
                    future.result(timeout=.3)
                assert scanner.collect() == before
            snapshot = future.result(timeout=10)['snapshot']
        assert snapshot['storage_object_ref'] in scanner.collect().object_refs
    finally:
        library.close()


def test_shared_rights_and_knowledge_writes_wait_for_reference_scan(tmp_path):
    local = tmp_path / '.local'
    library = ContentSourceLibrary(local / 'source-library.sqlite3')
    scanner = WorkspaceMediaReferences(tmp_path)
    evidence_ref = 'private://media/fixture/evidence'
    try:
        entry = capture(library)
        knowledge = KnowledgeService(connection=library.connection, transaction_lock=library.lock)
        rights_started, knowledge_started = Event(), Event()

        def write_rights():
            rights_started.set()
            return grant(library, entry, evidence_object_refs=[evidence_ref])

        def write_knowledge():
            knowledge_started.set()
            return knowledge.create_entity(org_id=library.org_id, actor_id=ACTOR, trace_id='fixture',
                                           idempotency_key='entity', canonical_name='Synthetic evidence subject')

        with ThreadPoolExecutor(max_workers=2) as pool:
            with media_reference_guard(local):
                before = scanner.collect()
                rights = pool.submit(write_rights)
                entity = pool.submit(write_knowledge)
                assert rights_started.wait(5) and knowledge_started.wait(5)
                for write in (rights, entity):
                    with pytest.raises(FutureTimeout):
                        write.result(timeout=.3)
                assert scanner.collect() == before
            rights.result(timeout=10)
            entity_id = entity.result(timeout=10)['entity']['id']
        after = scanner.collect()
        assert evidence_ref in after.object_refs and entity_id in after.identifiers
    finally:
        library.close()


def test_capture_persists_actual_material_and_new_snapshot_with_canonical_events(library):
    entry=capture(library);snapshot=entry['snapshot'];source_id=entry['source']['id']
    assert entry['revision']==0 and entry['material_available'] and entry['material']['captured_by']==ACTOR
    assert entry['excerpt_hash']==sha256(command()['excerpt'].encode()).hexdigest()
    verified_hash=library.sources.verify_snapshot(org_id=library.org_id,snapshot_id=snapshot['id'],content=entry['material'],actor_id=REVIEWER,trace_id='test',idempotency_key='hash-check')
    assert verified_hash['verified']
    later=library.capture(command(excerpt='A changed excerpt.'),source_id=source_id,actor_id=ACTOR,idempotency_key='new-snapshot')
    assert later['snapshot']['id']!=snapshot['id'] and len(library.snapshots(source_id))==2
    assert library.get(snapshot['id'])['material']['excerpt']==command()['excerpt']
    events=library.sources.events(org_id=library.org_id)
    assert len(events)==2 and {event['payload']['command'] for event in events}=={'ingest','create_snapshot'}
    reopened=ContentSourceLibrary(library.path)
    try:assert reopened.get(snapshot['id'])['material']==entry['material']
    finally:reopened.close()


def test_material_failure_rolls_back_metadata_snapshot_command_and_event(library,monkeypatch):
    original=library.sources._snapshot_writer
    def broken(*args):original(*args);raise OSError('synthetic storage failure')
    monkeypatch.setattr(library.sources,'_snapshot_writer',broken)
    with pytest.raises(OSError):capture(library)
    assert library.list()['total']==0
    for table in ('studio_source_materials','source_snapshots','source_commands','source_events'):
        assert library.connection.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]==0


def test_public_capture_retries_reuse_original_fetch_and_reject_changed_request(tmp_path):
    calls=[]
    def fetch(url):
        calls.append(url);return {'excerpt':'Fetched synthetic excerpt','content_hash':'a'*64,'fetched_at':'2026-11-02T00:00:00Z'}
    library=ContentSourceLibrary(tmp_path/'sources.db',fetcher=fetch)
    try:
        payload=command(method='public_preview',excerpt='')
        first=library.capture(payload,actor_id=ACTOR,idempotency_key='same')
        second=library.capture(payload,actor_id=ACTOR,idempotency_key='same')
        assert first==second and len(calls)==1
        assert first['material']['response_hash']=='a'*64 and first['snapshot']['content_hash']!='a'*64
        with pytest.raises(SourceLibraryError,match='幂等键'):library.capture({**payload,'title':'changed'},actor_id=ACTOR,idempotency_key='same')
        assert len(calls)==1
    finally:library.close()


@pytest.mark.parametrize('changes',[{'source_url':'https://user:secret@example.org/'},{'terms_url':'https://example.org/?token=secret'},
    {'method':'public_preview','excerpt':'','collection_basis':'unknown'},{'method':[]},{'collection_basis':[]},{'topics':'invalid'},{'org_id':str(uuid4())}])
def test_invalid_capture_never_fetches_or_writes(library,changes):
    def fetch(*args):raise AssertionError('unexpected fetch')
    library.fetcher=fetch
    with pytest.raises(SourceLibraryError):capture(library,**changes)
    assert library.list()['total']==0


def test_state_revision_and_unknown_basis_cannot_be_promoted(library):
    entry=capture(library,collection_basis='unknown')
    entry=library.transition(entry['snapshot']['id'],action='quarantine',expected_revision=0,reason='待核对',actor_id=REVIEWER,idempotency_key='quarantine')
    with pytest.raises(SourceLibraryError):library.transition(entry['snapshot']['id'],action='mark_usable',expected_revision=entry['revision'],reason='不应放行',actor_id=REVIEWER,idempotency_key='usable')
    with pytest.raises(SourceError) as error:library.transition(entry['snapshot']['id'],action='block',expected_revision=0,reason='旧版本不能覆盖',actor_id=REVIEWER,idempotency_key='stale')
    assert error.value.code=='VERSION_CONFLICT' and library.get(entry['snapshot']['id'])['snapshot']['status']=='quarantined'


def test_material_immutability_hash_validation_and_tenant_scope(library):
    entry=usable(library,capture(library));snapshot=entry['snapshot']['id']
    with pytest.raises(sqlite3.IntegrityError):library.connection.execute("UPDATE studio_source_materials SET material_json='{}' WHERE snapshot_id=?",(snapshot,))
    library.connection.rollback()
    other=ContentSourceLibrary(library.path,org_id=uuid4())
    try:
        assert other.list()['total']==0
        with pytest.raises(SourceError):other.get(snapshot)
    finally:other.close()
    library.connection.execute('DROP TRIGGER studio_source_materials_no_update')
    library.connection.execute("UPDATE studio_source_materials SET material_json='{}' WHERE snapshot_id=?",(snapshot,));library.connection.commit()
    with pytest.raises(SourceLibraryError,match='校验'):library.resolve(snapshot,{'language':'en-US','platforms':['X']},actor_id=ACTOR)


def test_rights_verification_requires_usable_snapshot_terms_and_evidence(library):
    entry=grant(library,capture(library));version=entry['rights_versions'][-1]
    def verify():return library.change_rights(entry['snapshot']['id'],version['id'],action='verify',reason='合成核对记录',expected_version=1,actor_id=REVIEWER,idempotency_key='verify')
    with pytest.raises(RightsError) as error:verify()
    assert error.value.code=='SOURCE_SNAPSHOT_NOT_USABLE'
    usable(library,entry);confirmed=verify()
    assert confirmed['effective_rights']['verified_by']==REVIEWER
    assert confirmed['material']['collection_basis']=='owned' and confirmed['effective_rights']['status']=='verified'


@pytest.mark.parametrize('missing',['terms','evidence'])
def test_rights_without_actual_terms_or_evidence_remain_pending(library,missing):
    entry=usable(library,capture(library,terms_excerpt='' if missing=='terms' else command()['terms_excerpt']))
    entry=grant(library,entry,license_ref=None if missing=='evidence' else 'https://example.org/license')
    version=entry['rights_versions'][-1]
    with pytest.raises(RightsError) as error:
        library.change_rights(entry['snapshot']['id'],version['id'],action='verify',reason='合成缺项，不能放行',
            expected_version=version['version_no'],actor_id=REVIEWER,idempotency_key='missing-'+missing)
    assert error.value.code=='RIGHTS_EVIDENCE_REQUIRED'
    saved=library.get(entry['snapshot']['id'])
    assert saved['effective_rights'] is None and saved['rights_versions'][-1]['status']=='pending'


def test_generation_uses_stored_material_and_preserves_pending_or_insufficient_scope(library):
    entry=usable(library,capture(library));snapshot=entry['snapshot']['id']
    payload={'language':'zh-CN','platforms':['X'],'source_text':'forged','source_url':'https://forged.invalid','rights_basis':'verified'}
    resolved,source=library.resolve(snapshot,payload,actor_id=ACTOR)
    assert resolved['source_text']==command()['excerpt'] and resolved['source_url']==command()['source_url'] and not resolved['rights_basis']
    assert source['rights_status']=='review_required'
    verified(library,entry)
    assert library.resolve(snapshot,payload,actor_id=ACTOR)[1]['rights_status']=='verified_basis'
    assert library.resolve(snapshot,{**payload,'platforms':['YouTube']},actor_id=ACTOR)[1]['rights_status']=='review_required'
    _,source=library.resolve(snapshot,{**payload,'language':'fr-FR'},actor_id=ACTOR)
    assert source['library']['checks'][0]['requested_scope']['locale']=='zh-CN'


def test_rights_use_actual_variant_language_and_media_pairs(library):
    entry=verified(library,usable(library,capture(library)),permitted_locales=['fr-FR'])
    snapshot=entry['snapshot']['id']
    _,source=library.resolve(snapshot,{'language':'fr-FR','platforms':['X']},actor_id=ACTOR)
    assert source['rights_status']=='review_required' and 'LOCALE_NOT_PERMITTED' in source['library']['reason_codes']
    entry=verified(library,entry,permitted_locales=['zh-CN','en-US'],permitted_media=['text','video'])
    _,source=library.resolve(snapshot,{'language':'zh-CN + en-US','platforms':['小红书','YouTube']},actor_id=ACTOR)
    scopes={(c['requested_scope']['locale'],c['requested_scope']['media']) for c in source['library']['checks']}
    assert source['rights_status']=='verified_basis' and scopes=={('zh-CN','text'),('en-US','text'),('en-US','video')}


def test_list_filters_and_pagination_use_current_snapshot_and_tenant(library):
    first=capture(library,title='Alpha latency',author='Synthetic Ada',topics=['RAG'])
    second=capture(library,title='Beta reliability',language='zh-CN',source_url='https://example.org/beta')
    usable(library,second)
    assert library.list(q='ALPHA')['items'][0]['snapshot']['id']==first['snapshot']['id']
    assert library.list(q='ada')['total']==1 and library.list(q='RAG')['total']==1
    assert library.list(language='zh-CN',status='usable')['items'][0]['snapshot']['id']==second['snapshot']['id']
    assert library.list(language='en-US',status='usable')['total']==0
    pages=[library.list(limit=1,offset=n) for n in range(3)]
    assert all(p['total']==2 for p in pages) and not pages[2]['items']
    assert {p['items'][0]['source']['id'] for p in pages[:2]}=={first['source']['id'],second['source']['id']}
    updated=library.capture(command(title='Gamma revision',author='Synthetic Grace',topics=['Vectors']),source_id=first['source']['id'],actor_id=ACTOR,idempotency_key='revision')
    assert library.list(q='Alpha')['total']==0 and library.list(q='Vectors')['items'][0]['snapshot']['id']==updated['snapshot']['id']
    for fields in ({'limit':0},{'offset':-1},{'status':'not-a-state'},{'q':'x'*201}):
        with pytest.raises(SourceLibraryError):library.list(**fields)


def test_future_migration_version_is_rejected_without_rewriting_database(tmp_path):
    path=tmp_path/'future.sqlite3'
    with sqlite3.connect(path) as db:db.execute('PRAGMA user_version=999');db.execute('CREATE TABLE future_fact(value TEXT)')
    before=path.read_bytes()
    with pytest.raises(SourceLibraryError,match='版本'):ContentSourceLibrary(path)
    assert path.read_bytes()==before


def test_existing_v1_source_library_migrates_to_v2_without_rebuilding_source_facts(tmp_path):
    path=tmp_path/'legacy-v1.sqlite3'
    legacy=SourceService(path)
    record=legacy.ingest(org_id='00000000-0000-4000-8000-000000000001',actor_id=ACTOR,trace_id='legacy-v1',
        idempotency_key='legacy-v1',source_type='manual',content='Legacy metadata-only snapshot')
    legacy.close()
    with sqlite3.connect(path) as db:
        migration=(__import__('pathlib').Path(__file__).resolve().parents[3]/'modules/content_studio/source_materials_v1.sql').read_text(encoding='utf-8')
        db.executescript(migration+'\nPRAGMA user_version=1;')
    migrated=ContentSourceLibrary(path)
    try:
        assert migrated.connection.execute('PRAGMA user_version').fetchone()[0]==3
        assert migrated.connection.execute('SELECT COUNT(*) FROM sqlite_master WHERE type=\'table\' AND name LIKE \'studio_topic_%\'').fetchone()[0]==4
        assert migrated.sources.get_snapshot(org_id=migrated.org_id,snapshot_id=record['snapshot']['id'])['id']==record['snapshot']['id']
        assert migrated.connection.execute('SELECT COUNT(*) FROM source_snapshots').fetchone()[0]==1
        assert migrated.connection.execute('SELECT COUNT(*) FROM studio_source_subscriptions').fetchone()[0]==0
        assert migrated.connection.execute('SELECT COUNT(*) FROM studio_collection_events').fetchone()[0]==0
    finally:migrated.close()


def test_revoked_and_snapshot_mismatched_rights_are_not_reused(library):
    entry=verified(library,usable(library,capture(library)))
    new=library.capture(command(excerpt='new material'),source_id=entry['source']['id'],actor_id=ACTOR,idempotency_key='new')
    new=usable(library,new)
    assert library.resolve(new['snapshot']['id'],{'language':'en-US','platforms':['X']},actor_id=ACTOR)[1]['rights_status']=='review_required'
    version=entry['effective_rights']
    library.change_rights(entry['snapshot']['id'],version['id'],action='revoke',reason='合成撤销依据',expected_version=1,actor_id=REVIEWER,idempotency_key='revoke')
    with pytest.raises(SourceLibraryError,match='失效'):library.resolve(new['snapshot']['id'],{'language':'en-US','platforms':['X']},actor_id=ACTOR)
    replacement=grant(library,new)
    with pytest.raises(SourceLibraryError,match='失效'):library.resolve(new['snapshot']['id'],{'language':'en-US','platforms':['X']},actor_id=ACTOR)
    version=replacement['rights_versions'][-1]
    library.change_rights(new['snapshot']['id'],version['id'],action='verify',reason='合成重新核对新许可版本',expected_version=version['version_no'],actor_id=REVIEWER,idempotency_key='verify-replacement')
    assert library.resolve(new['snapshot']['id'],{'language':'en-US','platforms':['X']},actor_id=ACTOR)[1]['rights_status']=='verified_basis'


def test_authorization_is_rechecked_after_time_passes_even_for_new_snapshot(library,monkeypatch):
    import modules.provenance.guard as guard_module
    end=datetime.now(timezone.utc)+timedelta(hours=1)
    entry=verified(library,usable(library,capture(library)),valid_to=end.isoformat())
    source_id=entry['source']['id']
    new=usable(library,library.capture(command(excerpt='new'),source_id=source_id,actor_id=ACTOR,idempotency_key='new'))
    original=guard_module._utc
    ticks=count()
    monkeypatch.setattr(guard_module,'_utc',lambda value,name,**kwargs:(end+timedelta(hours=1,microseconds=next(ticks))).isoformat() if value is None else original(value,name,**kwargs))
    for snapshot in (entry['snapshot']['id'],new['snapshot']['id']):
        with pytest.raises(SourceLibraryError,match='失效'):library.resolve(snapshot,{'language':'en-US','platforms':['X']},actor_id=ACTOR)


def test_two_connections_reuse_same_idempotent_capture(library):
    other=ContentSourceLibrary(library.path)
    try:
        def write(store):return store.capture(command(),actor_id=ACTOR,idempotency_key='concurrent')['snapshot']['id']
        with ThreadPoolExecutor(max_workers=2) as pool:ids=list(pool.map(write,[library,other]))
        assert len(set(ids))==1 and library.list()['total']==1
        assert len(library.sources.events(org_id=library.org_id))==1
    finally:other.close()


def test_new_snapshot_failure_preserves_previous_material_pointer_and_events(library,monkeypatch):
    original=capture(library);writer=library.sources._snapshot_writer
    def broken(*args):writer(*args);raise OSError('synthetic new snapshot failure')
    monkeypatch.setattr(library.sources,'_snapshot_writer',broken)
    with pytest.raises(OSError):library.capture(command(excerpt='not committed'),source_id=original['source']['id'],actor_id=ACTOR,idempotency_key='broken-new')
    assert library.list()['items'][0]['snapshot']['id']==original['snapshot']['id']
    assert len(library.snapshots(original['source']['id']))==1 and len(library.sources.events(org_id=library.org_id))==1


def test_legacy_metadata_only_source_is_visible_but_never_sendable(tmp_path):
    path=tmp_path/'legacy.db';legacy=SourceService(path)
    record=legacy.ingest(org_id='00000000-0000-4000-8000-000000000001',actor_id=ACTOR,trace_id='legacy',idempotency_key='legacy',source_type='manual',content='not actually stored')
    legacy.close();library=ContentSourceLibrary(path)
    try:
        assert library.list()['total']==1 and not library.list()['items'][0]['material_available']
        with pytest.raises(SourceLibraryError):library.resolve(record['snapshot']['id'],{},actor_id=ACTOR)
    finally:library.close()


def test_generation_resume_rechecks_source_and_retains_completed_batches(library,tmp_path):
    from modules.content_studio.jobs import GenerationJobs
    entry=usable(library,capture(library));snapshot=entry['snapshot']['id'];calls=[]
    def generate(command):
        _,source=library.resolve(command['library_snapshot_id'],command,actor_id=ACTOR)
        calls.append(command['platforms'])
        if len(calls)==2:raise ValueError('synthetic second batch failure')
        return {'source':source,'variants':[{'platform':p} for p in command['platforms']]}
    jobs=GenerationJobs(tmp_path/'jobs.sqlite3',generate)
    job=jobs.create({'topic':'Engineering','library_snapshot_id':snapshot,'source_text':'forged','platforms':['X','LinkedIn','YouTube']},'account','engineering')
    jobs._thread.join(10);assert not jobs._thread.is_alive()
    failed=jobs.get(job['id']);assert failed['status']=='failed' and len(failed['results'])==1
    library.transition(snapshot,action='block',expected_revision=entry['revision'],reason='合成材料已停止使用',actor_id=REVIEWER,idempotency_key='block-for-resume')
    jobs.resume(job['id']);jobs._thread.join(10);assert not jobs._thread.is_alive()
    retained=jobs.get(job['id'])
    assert retained['status']=='failed' and len(retained['results'])==1 and len(calls)==2
    assert retained['command']['library_snapshot_id']==snapshot
    assert retained['results'][0]['source']['excerpt']==command()['excerpt']
