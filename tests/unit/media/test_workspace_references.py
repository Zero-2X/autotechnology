import base64
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3

import pytest

from modules.media.workspace_references import WorkspaceMediaReferences,MediaReferenceError


def state(root,value):
    local=root/'.local';local.mkdir(exist_ok=True)
    path=local/'workflow-state.json';path.write_text(json.dumps({'state':value}),encoding='utf-8')
    return path


def generation_db(root):
    path=root/'.local/content-generation.sqlite3';path.parent.mkdir(exist_ok=True)
    db=sqlite3.connect(path)
    try:
        with db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('CREATE TABLE jobs(id TEXT PRIMARY KEY,command TEXT,state TEXT)')
            db.execute('CREATE TABLE batches(job_id TEXT PRIMARY KEY,result TEXT)')
            db.execute('INSERT INTO jobs VALUES(?,?,?)',('job',json.dumps({'artifact_refs':{'input':'private://media/tenant/a/input'}}),'queued'))
    finally:db.close()
    return path


def test_empty_workspace_snapshot_is_stable_but_bound_to_workspace(tmp_path):
    root=tmp_path/'one';root.mkdir();scanner=WorkspaceMediaReferences(root)
    first=scanner.collect();assert first==scanner.collect()
    assert not first.object_refs and not first.paths
    other=tmp_path/'two';other.mkdir()
    assert first.fingerprint!=WorkspaceMediaReferences(other).collect().fingerprint
    assert not (root/'.local').exists()


def test_invalid_explicit_media_id_fails_closed(tmp_path):
    state(tmp_path,{'contents':[{'id':'draft','media_object_id':{'unexpected':'value'}}]})
    with pytest.raises(MediaReferenceError):WorkspaceMediaReferences(tmp_path).collect()


def test_current_drafts_history_jobs_and_sidecars_are_included(tmp_path):
    image=b'synthetic-image';uri='data:image/png;base64,'+base64.b64encode(image).decode()
    local=tmp_path/'.local';local.mkdir()
    path=state(tmp_path,{'contents':[{'id':'draft','variants':[{'video':{'video_path':'.local/generated-media/video.mp4'}}],
        'mediaAssets':[{'data_uri':uri,'media_object_id':'media-object'}]}]})
    db_path=generation_db(tmp_path)
    with closing(sqlite3.connect(db_path)) as db, db:db.execute('INSERT INTO batches VALUES(?,?)',('job',json.dumps({'result_refs':['private://media/tenant/a/output']})))
    history=local/'draft-revisions.sqlite3'
    with sqlite3.connect(history) as db:
        db.execute('CREATE TABLE local_draft_revisions(draft_id TEXT PRIMARY KEY,snapshot_json TEXT)')
        db.execute('INSERT INTO local_draft_revisions VALUES(?,?)',('old',json.dumps({'video_path':'.local/generated-media/old.mp4','mediaAssets':[{'data_uri':{'sha256':sha256(uri.encode()).hexdigest(),'bytes':len(uri)}}]})))
    media=local/'generated-media';media.mkdir()
    (media/'version.json').write_text(json.dumps({'parent_version_id':'old-version','recording_id':'recording-abcd','audio_id':'narration-abc'}),encoding='utf-8')
    before={p:p.read_bytes() for p in (path,db_path,history)}
    snapshot=WorkspaceMediaReferences(tmp_path).collect()
    assert snapshot.object_refs==frozenset({'private://media/tenant/a/input','private://media/tenant/a/output'})
    assert sha256(image).hexdigest() in snapshot.hashes and sha256(uri.encode()).hexdigest() in snapshot.hashes
    assert str(media/'old.mp4') in snapshot.paths and str(media/'video.mp4') in snapshot.paths
    assert {'draft','media-object','old-version','recording-abcd','narration-abc'}<=snapshot.identifiers
    assert before=={p:p.read_bytes() for p in before}


def test_existing_application_stores_are_scanned_without_running_workers(tmp_path):
    from adapters.platform_browser.reservations import BrowserPublishReservations
    from modules.operations.content_queue import ContentQueue
    from modules.content_studio.jobs import GenerationJobs
    from modules.content_studio.draft_revisions import DraftRevisionStore
    from apps.workspace_services import create_source_library as ContentSourceLibrary
    actor='00000000-0000-4000-8000-000000000002'
    current={'id':'draft','status':'ready','variants':[{'platform':'X','body':'Synthetic fixture','media_object_id':'media-current'}]}
    previous={'contents':[{'id':'draft','variants':[{'platform':'X','body':'Old fixture','video_path':'.local/generated-media/previous.mp4'}]}]}
    proposed={'contents':[current]};state(tmp_path,proposed);local=tmp_path/'.local'
    revisions=DraftRevisionStore(local/'draft-revisions.sqlite3')
    with revisions.transition(previous,proposed,actor_id=actor):pass
    queue=ContentQueue(local/'content-publish-queue.sqlite3');identity=queue.add(current,'X','account')
    assert queue.claim(identity,'account')
    queue.apply_browser_result(identity,{'job_id':'synthetic-job','status':'submitted_unknown','requires_requery':True})
    reservations=BrowserPublishReservations(local/'browser-publish-reservations.sqlite3')
    reservations.reserve(('draft','X','account'));reservations.attach_job(('draft','X','account'),'synthetic-job')
    reservations.record_status('synthetic-job',{'status':'submitted_unknown','requires_requery':True})
    for name in ('content-generation.sqlite3','recording-renders.sqlite3'):
        GenerationJobs(local/name,lambda command:None)  # constructor only
        with sqlite3.connect(local/name) as db:
            db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)',('job','signature','account','fixture',json.dumps({'platforms':['X'],'artifact_refs':{'input':'private://fixture/tenant/media/input'}}),'queued','now','now',None,None))
            db.execute('INSERT INTO batches VALUES(?,?,?,?)',('job',0,'["X"]',json.dumps({'media_object_id':'media-generated'})))
    def no_network(*args,**kwargs):raise AssertionError('reference fixtures must not fetch')
    library=ContentSourceLibrary(local/'source-library.sqlite3',fetcher=no_network)
    try:
        library.capture({'title':'Synthetic source','author':'Fixture author','language':'en-US','topics':['AI'],
            'source_url':'https://example.org/synthetic','excerpt':'Synthetic owned material for a storage reference test.',
            'method':'manual','collection_basis':'owned','collection_note':'Synthetic owned material, no network request.'},actor_id=actor,idempotency_key='capture')
    finally:library.close()
    snapshot=WorkspaceMediaReferences(tmp_path).collect()
    assert {'media-current','media-generated'}<=snapshot.identifiers
    assert 'private://fixture/tenant/media/input' in snapshot.object_refs
    assert str(local/'generated-media/previous.mp4') in snapshot.paths


@pytest.mark.parametrize('value',['not JSON','{"state":null}','{"other":{}}','{"state":{"x":NaN}}'])
def test_damaged_or_incomplete_state_never_means_unused(tmp_path,value):
    local=tmp_path/'.local';local.mkdir();(local/'workflow-state.json').write_text(value,encoding='utf-8')
    with pytest.raises(MediaReferenceError):WorkspaceMediaReferences(tmp_path).collect()


def test_missing_table_and_invalid_declared_json_block_reference_decision(tmp_path):
    path=generation_db(tmp_path)
    with sqlite3.connect(path) as db:db.execute("UPDATE jobs SET command='broken JSON'")
    with pytest.raises(MediaReferenceError):WorkspaceMediaReferences(tmp_path).collect()
    with sqlite3.connect(path) as db:db.execute('DROP TABLE batches')
    with pytest.raises(MediaReferenceError):WorkspaceMediaReferences(tmp_path).collect()


def test_unrelated_credentials_and_unknown_tables_are_not_read(tmp_path):
    local=tmp_path/'.local';local.mkdir()
    (local/'console-auth.sqlite3').write_bytes(b'not a database and must not be opened')
    (local/'private.env').write_text('do not read',encoding='utf-8')
    path=generation_db(tmp_path)
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE unknown_credentials(password TEXT)')
        db.execute('INSERT INTO unknown_credentials VALUES(?)',('private://not-allowed/credential',))
    result=WorkspaceMediaReferences(tmp_path).collect()
    assert result.object_refs==frozenset({'private://media/tenant/a/input'})


@pytest.mark.parametrize('limits',[{'max_bytes':1},{'max_rows':1},{'max_nodes':1}])
def test_scan_limits_fail_closed(tmp_path,limits):
    state(tmp_path,{'contents':[{'id':'draft'}]});path=generation_db(tmp_path)
    with sqlite3.connect(path) as db:db.execute('INSERT INTO jobs VALUES(?,?,?)',('job2','{}','queued'))
    with pytest.raises(MediaReferenceError):WorkspaceMediaReferences(tmp_path,**limits).collect()


def test_wal_commit_during_collection_is_detected(tmp_path,monkeypatch):
    path=generation_db(tmp_path);scanner=WorkspaceMediaReferences(tmp_path);files=scanner._files;calls=[0]
    def mutate():
        result=files();calls[0]+=1
        if calls[0]==2:
            with sqlite3.connect(path) as db:db.execute('INSERT INTO jobs VALUES(?,?,?)',('late',json.dumps({'media_object_id':'late-media'}),'queued'))
        return result
    monkeypatch.setattr(scanner,'_files',mutate)
    with pytest.raises(MediaReferenceError,match='变化'):scanner.collect()


def test_new_database_during_collection_is_detected(tmp_path,monkeypatch):
    scanner=WorkspaceMediaReferences(tmp_path);files=scanner._files;calls=[0]
    def mutate():
        result=files();calls[0]+=1
        if calls[0]==2:generation_db(tmp_path)
        return result
    monkeypatch.setattr(scanner,'_files',mutate)
    with pytest.raises(MediaReferenceError,match='变化'):scanner.collect()


def test_new_state_and_changed_sidecar_during_scan_are_rejected(tmp_path,monkeypatch):
    local=tmp_path/'.local';media=local/'generated-media';media.mkdir(parents=True)
    path=media/'video.json';path.write_text('{}',encoding='utf-8')
    scanner=WorkspaceMediaReferences(tmp_path);files=scanner._files;calls=[0]
    def mutate():
        result=files();calls[0]+=1
        if calls[0]==2:
            state(tmp_path,{'contents':[{'media_object_id':'late-object'}]})
            path.write_text('{"media_object_id":"late-object"}',encoding='utf-8')
        return result
    monkeypatch.setattr(scanner,'_files',mutate)
    with pytest.raises(MediaReferenceError,match='变化'):scanner.collect()


def test_invalid_inline_image_and_reference_node_limits_fail_closed(tmp_path):
    state(tmp_path,{'contents':[{'mediaAssets':[{'data_uri':'data:image/png;base64,not valid!'}]}]})
    with pytest.raises(MediaReferenceError):WorkspaceMediaReferences(tmp_path).collect()


def test_source_schema_participates_in_snapshot_fingerprint(tmp_path):
    path=generation_db(tmp_path);scanner=WorkspaceMediaReferences(tmp_path);first=scanner.collect()
    with sqlite3.connect(path) as db:db.execute('ALTER TABLE jobs ADD COLUMN video_path TEXT')
    assert scanner.collect().fingerprint!=first.fingerprint


def test_untrusted_media_path_is_normalized_without_resolving_or_opening_share(tmp_path,monkeypatch):
    value=r'\\untrusted-server\share\video.mp4' if os.name=='nt' else '/untrusted-share/video.mp4'
    state(tmp_path,{'contents':[{'video_path':value}]})
    # A filesystem resolver would be capable of touching UNC/network paths.
    original=Path.resolve
    def resolve(path,*args,**kwargs):
        assert str(path)!=str(Path(value))
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'resolve',resolve)
    snapshot=WorkspaceMediaReferences(tmp_path).collect()
    assert os.path.abspath(os.path.normpath(value)) in snapshot.paths


def test_source_outside_workspace_is_rejected(tmp_path):
    with pytest.raises(MediaReferenceError):WorkspaceMediaReferences(tmp_path,state_path=tmp_path.parent/'other.json')


def test_linked_sqlite_companion_is_rejected_without_reading_target(tmp_path):
    path=generation_db(tmp_path)
    outside=tmp_path/'outside';outside.write_bytes(b'not a WAL; must not be read')
    companion=path.with_name(path.name+'-wal')
    # Close fixture connections first, then substitute only a temp-owned path.
    companion.unlink(missing_ok=True);os.link(outside,companion)
    with pytest.raises(MediaReferenceError):WorkspaceMediaReferences(tmp_path).collect()
    assert outside.read_bytes()==b'not a WAL; must not be read'
