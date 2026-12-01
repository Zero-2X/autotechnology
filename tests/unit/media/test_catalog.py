"""Private catalog acceptance on real temporary files; no operational workspace IO."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import base64
import json
import os
import sqlite3

import pytest

from apps.media_workspace import WorkspaceMedia
from infra.foundation.local_storage import LocalStorage
from infra.foundation.storage import StorageError
from modules.media.catalog import MediaCatalog, MediaCatalogError


PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrZkAAAAASUVORK5CYII=')
URI='data:image/png;base64,'+base64.b64encode(PNG).decode()


def catalog(root,org='tenant'):
    return MediaCatalog(root,org_id=org,storage=lambda:LocalStorage(root/'.local/objects'))


def register(store,key='fixture',**options):
    return store.register(command_key=key,kind='image',content_type='image/png',provenance={'source':'synthetic-fixture'},actor_id='fixture-editor',content=PNG,**options)


def test_empty_reads_and_invalid_holds_do_not_initialize(tmp_path):
    store=catalog(tmp_path)
    assert store.list()==[] and store.summary()=={'total_assets':0,'total_bytes':0}
    for operation in (lambda:store.get('missing'),lambda:store.hold('missing',reason='test',actor_id='x'),lambda:store.release_hold('missing',actor_id='x'),lambda:store.add_parent('missing','missing',actor_id='x')):
        with pytest.raises(MediaCatalogError,match='找不到'):operation()
    assert not (tmp_path/'.local').exists()


def test_restart_replay_and_byte_integrity(tmp_path):
    record=register(catalog(tmp_path),aliases=[('identifier','old-id')])
    store=catalog(tmp_path)
    assert store.get(record['id'])==record
    assert register(store,aliases=[('identifier','old-id')])==record
    assert store.verified_path(record['id']).read_bytes()==PNG
    assert record['content_hash']==sha256(PNG).hexdigest()
    assert store.resolve_alias('identifier','old-id')==[record['id']]
    with pytest.raises((MediaCatalogError,StorageError)):
        store.register(command_key='fixture',kind='image',content_type='image/png',provenance={'source':'synthetic-fixture'},actor_id='x',content=b'different',aliases=[('identifier','old-id')])
    assert len(store.list())==1


def test_bad_checksum_does_not_poison_retry_or_create_private_store(tmp_path):
    store=catalog(tmp_path)
    with pytest.raises(MediaCatalogError,match='校验和'):
        register(store,expected_sha256='0'*64)
    assert not (tmp_path/'.local').exists()
    record=register(store,expected_sha256=sha256(PNG).hexdigest())
    assert store.verified_path(record['id']).read_bytes()==PNG


@pytest.mark.parametrize('invalid',[False,123,'short','A'*64])
def test_invalid_checksum_is_rejected_without_io(tmp_path,invalid):
    with pytest.raises(MediaCatalogError):register(catalog(tmp_path),expected_sha256=invalid)
    assert not (tmp_path/'.local').exists()


def test_tenant_scoping_and_server_actor_holds(tmp_path):
    one=catalog(tmp_path);record=register(one);two=catalog(tmp_path,'other')
    assert two.list()==[] and two.resolve_alias('identifier','x')==[]
    with pytest.raises(MediaCatalogError):two.get(record['id'])
    one.hold(record['id'],reason='keep A',actor_id='A')
    one.hold(record['id'],reason='keep B',actor_id='B')
    after=one.release_hold(record['id'],actor_id='A')
    assert [h['actor_id'] for h in after['holds']]==['B']
    assert len(one.release_hold(record['id'],actor_id='stranger')['holds'])==1
    with sqlite3.connect(one.path) as db:
        events=db.execute('SELECT event FROM media_catalog_events').fetchall()
        assert ('retention_released',) in events
        with pytest.raises(sqlite3.IntegrityError):db.execute('DELETE FROM media_catalog_events')
        with pytest.raises(sqlite3.IntegrityError):db.execute("UPDATE media_catalog_assets SET content_hash='forged'")


def test_parent_cycles_and_cross_tenant_edges_are_rejected(tmp_path):
    store=catalog(tmp_path);a=register(store,'a');b=register(store,'b');c=register(catalog(tmp_path,'other'),'c')
    store.add_parent(b['id'],a['id'],actor_id='x')
    store.add_parent(b['id'],a['id'],actor_id='x')
    assert store.get(b['id'])['parents']==[a['id']]
    assert store.get(a['id'])['children']==[b['id']]
    from modules.media.workspace_references import WorkspaceMediaReferences
    assert 'derived_reference' in store.protections(store.get(a['id']),WorkspaceMediaReferences(tmp_path).collect())
    for child,parent in [(a['id'],b['id']),(a['id'],a['id']),(b['id'],c['id'])]:
        with pytest.raises(MediaCatalogError):store.add_parent(child,parent,actor_id='x')


def test_concurrent_identical_registration_is_single_identity(tmp_path):
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(lambda _:register(catalog(tmp_path)),range(8)))
    assert len({r['id'] for r in rows})==1
    assert len(catalog(tmp_path).list())==1


@pytest.mark.skipif(os.name!='nt',reason='Windows extended path representation')
def test_windows_locked_file_extended_prefix_is_equivalent(tmp_path,monkeypatch):
    from pathlib import Path
    original=Path.resolve
    def extended(path,*args,**kwargs):
        value=original(path,*args,**kwargs)
        return Path('\\\\?\\'+str(value)) if path.name=='media-catalog.lock' else value
    monkeypatch.setattr(Path,'resolve',extended)
    assert register(catalog(tmp_path))['content_hash']==sha256(PNG).hexdigest()


def test_verified_download_rejects_corrupt_private_bytes(tmp_path):
    store=catalog(tmp_path);record=register(store)
    path=store.verified_path(record['id']);path.write_bytes(b'corrupt')
    with pytest.raises(StorageError):store.verified_path(record['id'])


def test_read_of_empty_private_index_does_not_rebuild_it(tmp_path):
    service=WorkspaceMedia(tmp_path);row=service.register_image(URI,{},actor_id='x')
    database=tmp_path/'.local/media-objects/objects.sqlite3';database.write_bytes(b'')
    with pytest.raises(StorageError):service.catalog.verified_path(row['id'])
    assert database.read_bytes()==b''


def test_saved_draft_is_unchanged_and_declared_imagegen_not_attested(tmp_path):
    service=WorkspaceMedia(tmp_path)
    draft={'id':'draft','image':{'data_uri':URI,'source':'codex-imagegen','model_confirmed':True}}
    before=json.dumps(draft,sort_keys=True)
    result=service.capture_draft(draft,actor_id='editor')
    assert not result['errors'] and len(result['registered'])==1
    assert json.dumps(draft,sort_keys=True)==before
    record=result['registered'][0]
    assert record['provenance']['origin_verification']=='operator_declared'
    assert record['provenance']['model_confirmed'] is False
    assert record['provenance']['declared']['model_confirmed'] is True
    state=tmp_path/'.local/workflow-state.json'
    state.write_text(json.dumps({'state':{'contents':[draft]}}),encoding='utf-8')
    assert 'content_reference' in service.inventory()['items'][0]['protection_reasons']
    state.write_text('{broken',encoding='utf-8')
    result=service.inventory()
    assert result['reference_check']=='incomplete'
    assert result['items'][0]['protection_reasons']==['reference_check_incomplete']


def test_c11_uri_text_hash_and_original_media_protection(tmp_path):
    service=WorkspaceMedia(tmp_path);record=service.register_image(URI,{},actor_id='x')
    path=tmp_path/'.local/workflow-state.json'
    path.write_text(json.dumps({'state':{},'history':{'redacted':{'sha256':sha256(URI.encode()).hexdigest()}}}),encoding='utf-8')
    assert 'history_reference' in service.inventory()['items'][0]['protection_reasons']
    video=tmp_path/'.local/generated-media/studio-fixture.mp4';video.parent.mkdir(exist_ok=True)
    video.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'x'*20)
    result=service.capture_native({'version_id':'v1'},video,actor_id='renderer')
    assert result['media_registration']['status']=='registered' and video.exists()
    record=service.catalog.release_hold(result['media_object_id'],actor_id='renderer')
    assert record['holds'][0]['system']==1 and record['holds'][0]['reason']=='video_version'


def test_native_registration_failure_keeps_original_and_reports_failure(tmp_path):
    service=WorkspaceMedia(tmp_path)
    video=tmp_path/'.local/generated-media/studio-fixture.mp4';video.parent.mkdir(parents=True)
    video.write_bytes(b'bad bytes')
    record={'version_id':'v1','output_path':str(video)}
    result=service.capture_native(record,video,actor_id='renderer')
    assert result['media_registration']['status']=='failed'
    assert video.read_bytes()==b'bad bytes' and 'media_object_id' not in result
    assert not service.catalog.path.exists()


@pytest.mark.parametrize('invalid',[False,0,''])
def test_file_checksum_cannot_be_bypassed_with_false_values(tmp_path,invalid):
    path=tmp_path/'.local/generated-media/studio-fixture.mp4';path.parent.mkdir(parents=True)
    path.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'x'*20)
    service=WorkspaceMedia(tmp_path)
    result=service.capture_native({'output_sha256':invalid},path,actor_id='x')
    assert result['media_registration']['status']=='failed' and path.exists()
    assert not service.catalog.path.exists()


def test_same_inline_bytes_keep_distinct_source_declarations(tmp_path):
    service=WorkspaceMedia(tmp_path)
    result=service.capture_draft({'images':[{'data_uri':URI,'source':'operator-upload'},{'data_uri':URI,'source':'codex-imagegen'}]},actor_id='x')
    assert not result['errors'] and len(result['registered'])==2
    assert {r['provenance']['declared']['source'] for r in result['registered']}=={'operator-upload','codex-imagegen'}
    assert all(r['provenance']['origin_verification']=='operator_declared' for r in result['registered'])


def test_duplicate_media_does_not_hide_an_invalid_declared_checksum(tmp_path):
    result=WorkspaceMedia(tmp_path).capture_draft({'images':[{'data_uri':URI},{'data_uri':URI,'sha256':'0'*64}]},actor_id='x')
    assert len(result['registered'])==1 and len(result['errors'])==1
    assert result['errors'][0]['code']=='MEDIA_INTEGRITY_FAILED'


@pytest.mark.parametrize('value',['../outside.png','https://remote.invalid/x.png','\\\\remote\\file.png'])
def test_invalid_source_paths_never_import(tmp_path,value):
    service=WorkspaceMedia(tmp_path)
    with pytest.raises(MediaCatalogError):service.register_file(value,{},actor_id='x')
    assert not service.catalog.path.exists()


def test_saved_file_with_wrong_hash_reports_integrity_failure_and_does_not_commit(tmp_path):
    path=tmp_path/'.local/generated-media/video.mp4';path.parent.mkdir(parents=True)
    path.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'fixture')
    result=WorkspaceMedia(tmp_path).capture_draft({'video_path':str(path),'output_sha256':'0'*64},actor_id='fixture')
    assert not result['registered'] and result['errors'][0]['code']=='MEDIA_INTEGRITY_FAILED'
    assert path.exists() and not (tmp_path/'.local/media-catalog.sqlite3').exists()


def test_hardlink_source_is_rejected(tmp_path):
    source=tmp_path/'original';source.write_bytes(PNG)
    alias=tmp_path/'.local/generated-media/alias.png';alias.parent.mkdir(parents=True)
    os.link(source,alias)
    with pytest.raises(MediaCatalogError):WorkspaceMedia(tmp_path).register_file(alias,{},actor_id='x')
    assert source.read_bytes()==PNG


def test_inventory_totals_cover_more_than_first_page(tmp_path):
    service=WorkspaceMedia(tmp_path)
    for n in range(103):register(service.catalog,str(n))
    result=service.inventory()
    assert len(result['items'])==100 and result['total_assets']==103
    assert result['total_bytes']==103*len(PNG)
    anchor=result['next_before']
    register(service.catalog,'new-after-first-page')
    second=service.inventory(before=anchor)
    assert len(second['items'])==3 and second['next_before'] is None
    assert not ({r['id'] for r in result['items']} & {r['id'] for r in second['items']})
    assert second['total_assets']==104
    with pytest.raises(MediaCatalogError):service.inventory(before='missing')
    with pytest.raises(MediaCatalogError):catalog(tmp_path,'other').list(before=anchor)


def test_reference_preview_reports_protection_without_cleanup_authority(tmp_path):
    service=WorkspaceMedia(tmp_path)
    first=register(service.catalog,'a');second=register(service.catalog,'b')
    state=tmp_path/'.local/workflow-state.json'
    state.write_text(json.dumps({'state':{'contents':[{'media_object_id':first['id']}]}}),encoding='utf-8')
    result=service.reference_preview()
    assert result['cleanup_authorized'] is False
    assert result['protected']==1 and result['observed_unmatched']==1
    assert {r['id'] for r in result['items'] if not r['protection_reasons']}=={second['id']}
    assert service.catalog.verified_path(first['id']).read_bytes()==PNG
    assert service.catalog.verified_path(second['id']).read_bytes()==PNG


def test_reference_preview_fails_if_catalog_changes_during_scan(tmp_path):
    from modules.media.workspace_references import WorkspaceMediaReferences
    service=WorkspaceMedia(tmp_path);asset=register(service.catalog)
    scanner=WorkspaceMediaReferences(tmp_path);initial=scanner.collect()
    def concurrent_hold():
        service.catalog.hold(asset['id'],reason='new hold',actor_id='other')
        return scanner.collect()
    with pytest.raises(MediaCatalogError,match='发生变化'):
        service.catalog.reference_preview(initial,concurrent_hold)
    assert service.catalog.get(asset['id'])['holds']


def test_reference_preview_fails_on_source_change_or_incomplete_data(tmp_path):
    from modules.media.workspace_references import WorkspaceMediaReferences
    service=WorkspaceMedia(tmp_path);register(service.catalog)
    state=tmp_path/'.local/workflow-state.json'
    state.write_text(json.dumps({'state':{}}),encoding='utf-8')
    scanner=WorkspaceMediaReferences(tmp_path);initial=scanner.collect()
    def concurrent_state():
        state.write_text(json.dumps({'state':{'contents':[{'id':'new'}]}}),encoding='utf-8')
        return scanner.collect()
    with pytest.raises(MediaCatalogError,match='发生变化'):
        service.catalog.reference_preview(initial,concurrent_state)
    state.write_text('{invalid',encoding='utf-8')
    with pytest.raises(MediaCatalogError,match='未完成'):service.reference_preview()


def test_reference_preview_never_truncates_a_limited_scan(tmp_path):
    from modules.media.workspace_references import WorkspaceMediaReferences
    service=WorkspaceMedia(tmp_path);register(service.catalog,'a');register(service.catalog,'b')
    scanner=WorkspaceMediaReferences(tmp_path);snapshot=scanner.collect()
    with pytest.raises(MediaCatalogError,match='超过'):service.catalog.reference_preview(snapshot,scanner.collect,limit=1)


def test_reference_preview_handles_scanner_setup_failure(tmp_path,monkeypatch):
    from modules.media.workspace_references import MediaReferenceError
    def invalid_scanner(*args,**kwargs):raise MediaReferenceError('unavailable source')
    monkeypatch.setattr('apps.media_workspace.WorkspaceMediaReferences',invalid_scanner)
    with pytest.raises(MediaCatalogError,match='未完成'):WorkspaceMedia(tmp_path).reference_preview()
    assert not (tmp_path/'.local').exists()


def test_reference_preview_empty_workspace_does_not_initialize_data(tmp_path):
    result=WorkspaceMedia(tmp_path).reference_preview()
    assert result['items']==[] and result['cleanup_authorized'] is False
    assert not (tmp_path/'.local').exists()


@pytest.mark.parametrize('uri',['<svg/>','data:image/svg+xml;base64,PHN2Zy8+','data:image/png;base64,invalid!'])
def test_placeholders_and_bad_images_do_not_become_assets(tmp_path,uri):
    result=WorkspaceMedia(tmp_path).capture_draft({'image':{'data_uri':uri}},actor_id='x')
    assert not result['registered'] and result['errors']
    assert not (tmp_path/'.local').exists()
