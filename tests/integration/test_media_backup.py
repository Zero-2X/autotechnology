import base64
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from uuid import uuid4

import pytest

from adapters.platform_browser.reservations import BrowserPublishReservations
from adapters.platform_browser.operator import BrowserLaunchError, launch_platform_session, validate_browser_job
from adapters.xiaohongshu.operator import launch_operator_session
from apps.media_backup import MediaBackupError,create_media_backup,restore_media_backup,restore_paired_backups,create_paired_backup,restore_paired_bundle
from apps.media_workspace import WorkspaceMedia
from apps.workspace_services import create_source_library
from infra.foundation.storage import StorageError
from modules.operations import OperationsPolicyStore
from modules.operations.business_backup import BusinessBackupError
from modules.operations.offline_backup import create_offline_backup
from modules.content_studio.draft_revisions import DraftRevisionStore
from modules.content_studio.recording import register_recording, validate_cut
from modules.content_studio.service import _media_assets
from modules.media.catalog import MediaCatalogError
from modules.media.workspace_references import RESTORED_PATH_ALIAS, MediaReferenceError, WorkspaceMediaReferences, media_path_digest
from packages.contracts.browser_media import BACKUP_IMAGE_HASHES
from packages.local_state.media_coordination import media_reference_guard, media_write_activity


PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrZkAAAAASUVORK5CYII=')
URI='data:image/png;base64,'+base64.b64encode(PNG).decode()


@pytest.fixture
def source(tmp_path):
    root=tmp_path/'source';root.mkdir();service=WorkspaceMedia(root)
    image=service.register_image(URI,{'source':'fixture'},actor_id='editor')
    path=root/'.local/generated-media/fixture.mp4';path.parent.mkdir(parents=True)
    path.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'fixture-data')
    video=service.capture_native({'version_id':'v1'},path,actor_id='renderer')
    assert video['media_registration']['status']=='registered'
    service.catalog.add_parent(video['media_object_id'],image['id'],actor_id='editor')
    service.catalog.hold(image['id'],reason='fixture hold',actor_id='editor')
    return root,image['id'],video['media_object_id']


def test_media_backup_roundtrip_preserves_identity_bytes_holds_and_lineage(source,tmp_path):
    root,image,video=source;package=tmp_path/'package';target=tmp_path/'restored'
    manifest=create_media_backup(root,package,offline=True)
    assert manifest['kind']=='workspace-media-only' and 'business_state' in manifest['excludes']
    assert len(manifest['files'])==4
    result=restore_media_backup(package,target)
    assert result['business_state_included'] is False
    service=WorkspaceMedia(target)
    assert service.catalog.verified_path(image).read_bytes()==PNG
    assert service.catalog.get(video)['parents']==[image]
    assert service.catalog.get(video)['holds'][0]['reason']=='video_version'
    assert service.catalog.get(image)['holds'][0]['reason']=='fixture hold'
    assert service.register_image(URI,{'source':'fixture'},actor_id='editor')['id']==image
    assert not (target/'.local/workflow-state.json').exists()


def test_offline_confirmation_and_existing_destinations(source,tmp_path):
    root,_,_=source
    with pytest.raises(MediaBackupError):create_media_backup(root,tmp_path/'backup')
    with pytest.raises(MediaBackupError):create_media_backup(root,root/'inside',offline=True)
    target=tmp_path/'existing';target.mkdir()
    with pytest.raises(MediaBackupError):create_media_backup(root,target,offline=True)


def test_backup_refuses_active_writer_and_resumes_after_normal_exit(source, tmp_path):
    root, _, _ = source
    destination = tmp_path / 'backup'
    with media_write_activity(root / '.local'):
        with pytest.raises(MediaBackupError, match='媒体写入'):
            create_media_backup(root, destination, offline=True)
        assert not destination.exists()
    assert create_media_backup(root, destination, offline=True)['kind'] == 'workspace-media-only'


def test_crashed_media_writer_remains_visible_to_scan_and_backup(source, tmp_path):
    root, _, _ = source
    code = (
        'import os, sys\n'
        'from packages.local_state.media_coordination import media_write_activity\n'
        'with media_write_activity(sys.argv[1]): os._exit(73)\n'
    )
    result = subprocess.run([sys.executable, '-c', code, str(root / '.local')],
                            cwd=Path(__file__).resolve().parents[2], timeout=15)
    assert result.returncode == 73
    with pytest.raises(MediaReferenceError, match='异常中断'):
        WorkspaceMediaReferences(root).collect()
    with pytest.raises(MediaBackupError, match='异常中断'):
        create_media_backup(root, tmp_path / 'backup', offline=True)


def test_corrupt_backup_never_restores_and_preserves_existing_data(source,tmp_path):
    root,image,_=source;package=tmp_path/'package';create_media_backup(root,package,offline=True)
    blob=WorkspaceMedia(package/'workspace').catalog.verified_path(image)
    blob.write_bytes(b'corrupt')
    target=tmp_path/'restored'
    with pytest.raises((ValueError,StorageError)):restore_media_backup(package,target)
    assert not target.exists() and WorkspaceMedia(root).catalog.verified_path(image).read_bytes()==PNG


def test_manifest_path_injection_is_rejected(source,tmp_path):
    root,_,_=source;package=tmp_path/'package';create_media_backup(root,package,offline=True)
    path=package/'manifest.json';data=json.loads(path.read_text(encoding='utf-8'))
    data['files'][0]['path']='../../outside';path.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(MediaBackupError):restore_media_backup(package,tmp_path/'restored')
    assert not (tmp_path/'restored').exists()


def test_creation_refuses_manifest_that_restore_cannot_read(source, tmp_path, monkeypatch):
    monkeypatch.setattr('apps.media_backup.MEDIA_MANIFEST_LIMIT', 64)
    destination = tmp_path / 'oversized'
    with pytest.raises(MediaBackupError, match='媒体清单过大'):
        create_media_backup(source[0], destination, offline=True)
    assert not destination.exists()


@pytest.mark.parametrize('mutation',['version_boolean','size_boolean','unknown_field'])
def test_manifest_rejects_noncanonical_field_types(source,tmp_path,mutation):
    root,_,_=source;package=tmp_path/'package';create_media_backup(root,package,offline=True)
    path=package/'manifest.json';data=json.loads(path.read_text(encoding='utf-8'))
    if mutation=='version_boolean':data['version']=True
    elif mutation=='size_boolean':data['files'][0]['size']=True
    else:data['files'][0]['unexpected']='fixture'
    path.write_text(json.dumps(data),encoding='utf-8')
    with pytest.raises(MediaBackupError):restore_media_backup(package,tmp_path/'restored')
    assert not (tmp_path/'restored').exists()


def test_missing_registered_object_rejects_backup(source,tmp_path):
    root,image,_=source;service=WorkspaceMedia(root)
    service.catalog.verified_path(image).unlink()
    with pytest.raises((ValueError,StorageError)):create_media_backup(root,tmp_path/'backup',offline=True)
    assert not (tmp_path/'backup').exists()


def test_same_size_corruption_is_rejected_by_hash(source,tmp_path):
    root,image,_=source;package=tmp_path/'package';create_media_backup(root,package,offline=True)
    blob=WorkspaceMedia(package/'workspace').catalog.verified_path(image)
    data=bytearray(blob.read_bytes());data[-1]^=1;blob.write_bytes(data)
    with pytest.raises(StorageError):restore_media_backup(package,tmp_path/'restored')
    assert not (tmp_path/'restored').exists()


def test_unlisted_sqlite_companion_cannot_change_backup_view(source,tmp_path):
    root,_,_=source;package=tmp_path/'package';create_media_backup(root,package,offline=True)
    companion=package/'workspace/.local/media-catalog.sqlite3-wal';companion.write_bytes(b'unlisted')
    with pytest.raises(MediaBackupError):restore_media_backup(package,tmp_path/'restored')
    assert not (tmp_path/'restored').exists()


def test_orphan_idempotency_record_is_not_backed_up(source,tmp_path):
    root,_,_=source
    database=root/'.local/media-objects/objects.sqlite3'
    with sqlite3.connect(database) as db:
        db.execute("INSERT INTO local_storage_commands VALUES(?,?,?,?)",('fixture','command','hash','private://missing'))
    with pytest.raises(MediaBackupError):create_media_backup(root,tmp_path/'package',offline=True)
    assert not (tmp_path/'package').exists()


def paired_packages(source,tmp_path,*,media_id=None,object_ref=None,video_path=None):
    root,image,video=source
    policy=OperationsPolicyStore(root/'.local/operations-policy.json')
    policy.update_stop(paused=True,reason='synthetic fixture')
    asset=WorkspaceMedia(root).catalog.get(image)
    state={'tasks':[],'accounts':[],'contents':[{'id':'draft','status':'draft',
           'media_object_id':media_id or image,'object_ref':object_ref or asset['object_ref'],
           'video_path':video_path or '.local/generated-media/fixture.mp4'}],'inbox':[],'settings':{'runMode':'manual_export'}}
    (root/'.local/workflow-state.json').write_text(json.dumps({'state':state,'revision':'fixture'}),encoding='utf-8')
    business=tmp_path/'business-backup';media=tmp_path/'media-backup'
    create_offline_backup(root,business,offline=True)
    create_media_backup(root,media,offline=True)
    return business,media,image,video


def test_paired_recovery_checks_explicit_references_and_keeps_emergency_stop(source,tmp_path):
    business,media,image,video=paired_packages(source,tmp_path)
    target=tmp_path/'combined';result=restore_paired_backups(business,media,target)
    assert result['requires_review'] and result['verified_media_ids']==1 and result['verified_object_refs']==1
    assert result['restored_generated_paths']==1 and result['legacy_path_references_to_review']==0
    assert WorkspaceMedia(target).catalog.verified_path(image).read_bytes()==PNG
    assert WorkspaceMedia(target).catalog.get(video)['parents']==[image]
    assert OperationsPolicyStore(target/'.local/operations-policy.json').get()['emergency_stop']
    assert (target/'.local/generated-media/fixture.mp4').read_bytes()==(source[0]/'.local/generated-media/fixture.mp4').read_bytes()
    assert json.loads((target/'.local/media-restore-review.json').read_text(encoding='utf-8'))==result


@pytest.mark.parametrize('kwargs',[{'media_id':'missing-media-id'},{'object_ref':'private://missing/object'}])
def test_paired_recovery_rejects_missing_explicit_media_reference(source,tmp_path,kwargs):
    business,media,_,_=paired_packages(source,tmp_path,**kwargs)
    with pytest.raises(MediaBackupError):restore_paired_backups(business,media,tmp_path/'combined')
    assert not (tmp_path/'combined').exists()


def test_paired_recovery_checks_history_media_identifiers(source,tmp_path):
    root,_,_=source
    revisions=DraftRevisionStore(root/'.local/draft-revisions.sqlite3')
    with revisions.transition(None,{'contents':[{'id':'historical','media_object_id':'missing-history-media'}]},actor_id='fixture'):
        pass
    business,media,_,_=paired_packages(source,tmp_path)
    with pytest.raises(MediaBackupError):restore_paired_backups(business,media,tmp_path/'combined')
    assert not (tmp_path/'combined').exists()


@pytest.mark.parametrize('known',[True,False])
def test_paired_recovery_checks_redacted_history_image(source,tmp_path,known):
    root,_,_=source
    image_uri=URI if known else 'data:image/png;base64,'+base64.b64encode(b'synthetic-other').decode()
    asset = {'data_uri': image_uri} if known else {**_media_assets('Fixture', ['YouTube'])[0], 'data_uri': image_uri}
    revisions=DraftRevisionStore(root/'.local/draft-revisions.sqlite3')
    with revisions.transition(None,{'contents':[{'id':'history-image','mediaAssets':[asset]}]},actor_id='fixture'):
        pass
    business,media,_,_=paired_packages(source,tmp_path)
    if known:
        assert restore_paired_backups(business,media,tmp_path/'combined')['verified_history_images']==1
    else:
        with pytest.raises(MediaBackupError):restore_paired_backups(business,media,tmp_path/'combined')
        assert not (tmp_path/'combined').exists()


def test_paired_recovery_cli_restores_only_synthetic_directory(source,tmp_path):
    business,media,image,_=paired_packages(source,tmp_path)
    target=tmp_path/'cli-restored'
    script=Path(__file__).resolve().parents[2]/'scripts/media-backup.py'
    result=subprocess.run([sys.executable,str(script),'restore-paired','--business-backup',str(business),
                           '--media-backup',str(media),'--destination',str(target)],capture_output=True,text=True,encoding='utf-8',timeout=60)
    assert result.returncode==0,result.stderr
    output=json.loads(result.stdout)
    assert output['ok'] and output['requires_review']
    assert WorkspaceMedia(target).catalog.verified_path(image).read_bytes()==PNG


def test_paired_recovery_rejects_conflicting_historical_path_aliases(source,tmp_path):
    root,_,_=source;file=root/'.local/generated-media/fixture.mp4'
    file.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'another-version')
    second=WorkspaceMedia(root).capture_native({'version_id':'v2'},file,actor_id='renderer')
    assert second['media_registration']['status']=='registered'
    business,media,_,_=paired_packages(source,tmp_path)
    with pytest.raises(MediaBackupError,match='同一原路径'):
        restore_paired_backups(business,media,tmp_path/'combined')
    assert not (tmp_path/'combined').exists()


def test_paired_recovery_rejects_unsafe_recorded_generated_path(source,tmp_path):
    root,image,_=source
    with sqlite3.connect(root/'.local/media-catalog.sqlite3') as db:
        db.execute('INSERT INTO media_catalog_aliases VALUES(?,?,?)',(image,'path','.local/generated-media/../escape.png'))
    business,media,_,_=paired_packages(source,tmp_path)
    with pytest.raises(MediaBackupError,match='原路径'):
        restore_paired_backups(business,media,tmp_path/'combined')
    assert not (tmp_path/'combined').exists()


def test_paired_recovery_preserves_imported_audio_and_system_hold(source,tmp_path):
    root,_,_=source;audio=root/'.local/generated-media/voice-fixture.wav'
    content=b'RIFF'+(4).to_bytes(4,'little')+b'WAVE'
    audio.write_bytes(content)
    asset=WorkspaceMedia(root).register_file(audio,{'audio_id':'voice-fixture'},actor_id='editor')
    business,media,_,_=paired_packages(source,tmp_path)
    target=tmp_path/'combined';report=restore_paired_backups(business,media,target)
    assert report['restored_generated_paths']==2
    assert (target/'.local/generated-media/voice-fixture.wav').read_bytes()==content
    assert WorkspaceMedia(target).catalog.get(asset['id'])['holds'][0]['reason']=='imported_audio'


def test_original_absolute_paths_remain_explicitly_unresolved(source,tmp_path):
    old_path=str(source[0]/'.local/generated-media/fixture.mp4')
    business,media,_,_=paired_packages(source,tmp_path,video_path=old_path)
    target=tmp_path/'combined';report=restore_paired_backups(business,media,target)
    record=json.loads((target/'.local/workflow-state.json').read_text(encoding='utf-8'))
    assert record['state']['contents'][0]['video_path']==old_path
    assert report['legacy_path_references_to_review']==1


def test_paired_bundle_roundtrip_binds_manifests_and_preserves_media(source,tmp_path):
    _,_,image,video=paired_packages(source,tmp_path)
    root=source[0];bundle=tmp_path/'bundle'
    manifest=create_paired_backup(root,bundle,offline=True)
    assert manifest['kind']=='workspace-paired-offline'
    target=tmp_path/'recovered';report=restore_paired_bundle(bundle,target)
    assert report['requires_review'] and report['restored_generated_paths']==1
    assert WorkspaceMedia(target).catalog.verified_path(image).read_bytes()==PNG
    assert WorkspaceMedia(target).catalog.get(video)['parents']==[image]
    assert OperationsPolicyStore(target/'.local/operations-policy.json').get()['emergency_stop']


def test_paired_recovery_keeps_browser_image_references_without_recreating_jobs(source, tmp_path, monkeypatch):
    from types import SimpleNamespace

    root, image_id, _ = source
    paired_packages(source, tmp_path)
    local = root / '.local'
    policy = OperationsPolicyStore(local / 'operations-policy.json')
    policy.update_stop(paused=False, reason='Synthetic browser preparation')
    second_uri = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
    second = WorkspaceMedia(root).register_image(second_uri, {'source': 'fixture'}, actor_id='fixture')
    monkeypatch.setattr('adapters.platform_browser.operator.subprocess.Popen', lambda *args, **kwargs: SimpleNamespace(pid=12345))
    monkeypatch.setattr('adapters.xiaohongshu.operator._existing_profile_pid', lambda _: None)

    x_result = launch_platform_session('X', 'acct-x', target='publish', root=root,
                                       content={'body': 'Synthetic draft', 'media_assets': [
                                           {'data_uri': URI}, {'data_uri': second_uri}]})
    xhs_result = launch_operator_session('acct-xhs', target='publish', root=root,
                                         content={'title': 'Synthetic note', 'body': 'Synthetic draft', 'cover_data_uri': URI})
    x_name = f"platform-browser-jobs/X/{x_result['job_id']}/job.json"
    xhs_name = f"xhs-launches/{xhs_result['job_id']}.json"
    job_path, xhs_receipt_path = local / x_name, local / xhs_name
    job = json.loads(job_path.read_text(encoding='utf-8'))
    xhs_receipt = json.loads(xhs_receipt_path.read_text(encoding='utf-8'))
    policy.update_stop(paused=True, reason='Synthetic offline backup')

    job_path.write_text(json.dumps({**job, 'image_paths': [str(tmp_path / 'outside.png'), job['image_paths'][1]]}), encoding='utf-8')
    with pytest.raises(MediaReferenceError, match='超出专用目录'):
        create_paired_backup(root, tmp_path / 'escaped', offline=True)
    job_path.write_text(json.dumps({**job, 'image_data_uri_sha256': ['0' * 64, job['image_data_uri_sha256'][1]]}), encoding='utf-8')
    with pytest.raises(MediaBackupError, match='缺少可恢复的登记原图'):
        create_paired_backup(root, tmp_path / 'missing', offline=True)
    job_path.write_text(json.dumps(job), encoding='utf-8')

    copy = Path(job['image_paths'][0])
    copy.write_bytes(b'X' * len(PNG))
    with pytest.raises(MediaBackupError, match='临时配图与登记原图不一致'):
        create_paired_backup(root, tmp_path / 'tampered', offline=True)
    copy.unlink()
    legacy_copy = job_path.parent / 'media/cover.png'
    Path(job['image_paths'][1]).rename(legacy_copy)
    job_path.write_text(json.dumps({**job, 'image_paths': [job['image_paths'][0], str(legacy_copy)]}), encoding='utf-8')

    xhs_receipt_path.write_text(json.dumps({**xhs_receipt, 'account_key': 'different'}), encoding='utf-8')
    with pytest.raises(BusinessBackupError, match='回执身份不一致'):
        create_paired_backup(root, tmp_path / 'wrong-account', offline=True)
    xhs_receipt_path.write_text(json.dumps({**xhs_receipt, 'status': 'submitted_unknown', 'requires_requery': True}), encoding='utf-8')
    assert all(not (tmp_path / name).exists() for name in ('escaped', 'missing', 'tampered', 'wrong-account'))

    bundle = tmp_path / 'bundle'
    create_paired_backup(root, bundle, offline=True)
    restored = tmp_path / 'recovered'
    report = restore_paired_bundle(bundle, restored)
    assert report['verified_browser_image_references'] == 3
    assert report['legacy_path_references_to_review'] == 0
    x = json.loads((restored / '.local' / x_name).read_text(encoding='utf-8'))
    xhs = json.loads((restored / '.local' / xhs_name).read_text(encoding='utf-8'))
    assert x[BACKUP_IMAGE_HASHES] == job['image_data_uri_sha256']
    assert xhs[BACKUP_IMAGE_HASHES] == [job['image_data_uri_sha256'][0]]
    assert xhs['status'] == 'submitted_unknown' and xhs['requires_requery']
    assert not {'body', 'title', 'image_paths', 'cover_path'} & (x.keys() | xhs.keys())
    with pytest.raises(BrowserLaunchError) as read_only:
        validate_browser_job(x, platform='X', account_key='acct-x', job_id=x_result['job_id'], target='publish')
    assert read_only.value.code == 'BROWSER_RECOVERED_JOB_REVIEW_REQUIRED'
    assert not (restored / '.local/xhs-jobs').exists()
    assert not (restored / '.local' / x_name).parent.joinpath('media').exists()
    catalog = WorkspaceMedia(restored).catalog
    snapshot = WorkspaceMediaReferences(restored).collect()
    for identity in (image_id, second['id']):
        assert 'history_reference' in catalog.protections(catalog.get(identity), snapshot)
    assert catalog.verified_path(image_id).read_bytes() == PNG
    assert OperationsPolicyStore(restored / '.local/operations-policy.json').get()['emergency_stop']

    repeated = tmp_path / 'repeat-bundle'
    create_paired_backup(restored, repeated, offline=True)
    assert restore_paired_bundle(repeated, tmp_path / 'recovered-again')['verified_browser_image_references'] == 3


def test_saved_draft_history_and_video_versions_survive_paired_browser_recovery(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from fastapi.testclient import TestClient
    from apps.api.main import create_app

    root = tmp_path / 'history'
    local = root / '.local'
    videos = local / 'generated-media'
    videos.mkdir(parents=True)
    monkeypatch.setenv('WORKFLOW_MODE', 'development')
    monkeypatch.delenv('WORKFLOW_DEV_DIRECT_PUBLISH', raising=False)

    def client_for(workspace):
        monkeypatch.setattr('apps.api.main.PROJECT_ROOT', workspace)
        monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', workspace / '.local/workflow-state.json')
        return TestClient(create_app(operations_policy_store=OperationsPolicyStore(workspace / '.local/operations-policy.json')))

    service = WorkspaceMedia(root)
    versions = []
    for index in (1, 2):
        path = videos / f'studio-{index:012x}-landscape.mp4'
        path.write_bytes(b'\x00\x00\x00\x18ftypisom' + bytes([index]))
        assembly = {'version_id': f'v{index}', 'output_sha256': sha256(path.read_bytes()).hexdigest(),
                    'preview_url': '/internal/content/studio/videos/' + path.name}
        registered = service.capture_native(assembly, path, actor_id='fixture')
        assert registered['media_registration']['status'] == 'registered'
        versions.append({'version_id': assembly['version_id'], 'video': {'video_path': str(path), 'assembly': registered}})

    def variant(index):
        return {'platform': 'YouTube', 'title': 'Fixture', 'body': 'Synthetic draft', 'video': versions[index]['video'],
                'current_video_version_id': versions[index]['version_id'], 'video_versions': versions[:index + 1],
                'youtube_options': {'visibility': 'PRIVATE', 'made_for_kids': False}}

    first = {'id': 'draft', 'status': 'draft', 'accountId': 'acct', 'variants': [variant(0)],
             'mediaAssets': [{'source': 'operator_import', 'data_uri': URI},
                             _media_assets('Fixture', ['YouTube'])[0]]}
    state = {'tasks': [], 'accounts': [{'id': 'acct', 'platform': 'YouTube', 'name': 'Fixture'}],
             'contents': [first], 'inbox': [], 'settings': {'runMode': 'manual_export'}}
    client = client_for(root)
    initial = client.put('/internal/console/state', json={'state': state})
    assert initial.status_code == 200, initial.text
    image_digest = sha256(URI.encode()).hexdigest()
    image_ids = service.catalog.resolve_alias('data_uri_sha256', image_digest)
    assert len(image_ids) == 1
    record = initial.json()['data']
    updated = deepcopy(record['state'])
    approval = {'reviewedAt': '2026-11-10T00:00:00Z', 'facts_checked': True, 'style_checked': True,
                'rights_checked': True, 'media_checked': True, 'platforms': ['YouTube']}
    updated['contents'][0].update(variants=[variant(1)], mediaAssets=[], status='ready', approval=approval)
    saved = client.put('/internal/console/state', json={'state': updated, 'expected_revision': record['revision']})
    assert saved.status_code == 200, saved.text
    historical = client.get('/internal/content/drafts/draft/revisions').json()['data']['revisions']
    assert len(historical) == 2 and historical[-1]['snapshot']['mediaAssets'][0]['data_uri']['sha256'] == image_digest
    assert URI not in json.dumps(historical)

    old_key = ('prior', 'YouTube', 'previous-acct')
    receipts = BrowserPublishReservations(local / 'browser-publish-reservations.sqlite3')
    claimed, previous = receipts.reserve(old_key)
    assert claimed
    receipts.attach_job(old_key, 'prior-job', previous['attempt_id'])
    receipts.record_status('prior-job', {'status': 'submitted_unknown', 'requires_requery': True, 'browser_context_closed': True})
    OperationsPolicyStore(local / 'operations-policy.json').update_stop(paused=True, reason='Synthetic backup')
    bundle = tmp_path / 'bundle'
    create_paired_backup(root, bundle, offline=True)
    target = tmp_path / 'recovered'
    assert restore_paired_bundle(bundle, target)['verified_history_images'] == 1
    recovered = client_for(target)
    assert recovered.get('/internal/content/drafts/draft/revisions').json()['data']['revisions'] == historical
    restored_catalog = WorkspaceMedia(target).catalog
    assert restored_catalog.verified_path(image_ids[0]).read_bytes() == PNG
    for version in versions:
        assembly = version['video']['assembly']
        assert sha256(recovered.get(assembly['preview_url']).content).hexdigest() == assembly['output_sha256']
        assert restored_catalog.get(assembly['media_object_id'])['holds'][0]['reason'] == 'video_version'
    restored_receipt = BrowserPublishReservations(target / '.local/browser-publish-reservations.sqlite3').get(old_key)
    assert restored_receipt['state'] == 'submitted_unknown' and restored_receipt['result']['requires_requery']

    launched = []
    def launch(command, **kwargs):
        launched.append(json.loads(Path(command[command.index('--job') + 1]).read_text(encoding='utf-8')))
        return SimpleNamespace(pid=12345)

    monkeypatch.setattr('adapters.platform_browser.operator.subprocess.Popen', launch)
    endpoint = '/internal/platforms/YouTube/browser:open'
    command = {'target': 'publish', 'content_id': 'draft', 'account': {'id': 'acct'}}
    stopped = recovered.post(endpoint, json=command)
    assert stopped.status_code == 409 and not launched
    OperationsPolicyStore(target / '.local/operations-policy.json').update_stop(paused=False, reason='Synthetic operator review')
    response = recovered.post(endpoint, json=command)
    assert response.status_code == 200, response.text
    assert len(launched) == 1 and not launched[0]['auto_publish']
    assert Path(launched[0]['video_path']) == target / '.local/generated-media/studio-000000000002-landscape.mp4'
    assert launched[0]['video_integrity']['sha256'] == versions[1]['video']['assembly']['output_sha256']


def test_paired_bundle_restores_editable_recording_metadata(source, tmp_path, monkeypatch):
    root = source[0]
    paired_packages(source, tmp_path)
    recording_id = 'recording-' + 'a' * 16
    relative = Path('.local/generated-media') / (recording_id + '.mp4')
    original = root / relative
    original.write_bytes(b'\x00\x00\x00\x18ftypisomsynthetic recording')
    monkeypatch.setattr('modules.content_studio.recording.probe', lambda _: {
        'duration_seconds': 12.0, 'width': 1280, 'height': 720, 'audio_present': True,
    })
    metadata = register_recording(original)
    assert WorkspaceMedia(root).capture_native(metadata, original, actor_id='fixture', kind='recording')['media_registration']['status'] == 'registered'
    unrelated = original.with_name('recording-' + 'b' * 16 + '.json')
    unrelated.write_text('{"source":"unregistered fixture"}', encoding='utf-8')

    bundle = tmp_path / 'recordings'
    create_paired_backup(root, bundle, offline=True)
    destination = tmp_path / 'recovered'
    report = restore_paired_bundle(bundle, destination)
    command = {'recording_id': recording_id, 'scenes': [{'start': 0, 'end': 10, 'caption': 'Synthetic cut'}]}
    path, restored_metadata, _, _, duration = validate_cut(command, (destination / relative).parent)
    assert restored_metadata == metadata and duration == 10
    assert path.read_bytes() == original.read_bytes()
    assert report['restored_recording_metadata'] == 1
    assert report['recording_metadata_to_review'] == 0
    assert not path.with_name(unrelated.name).exists()
    assert OperationsPolicyStore(destination / '.local/operations-policy.json').get()['emergency_stop']

    sidecar = (bundle / 'media/workspace' / relative).with_suffix('.json')
    sidecar.write_text(json.dumps({**metadata, 'duration_seconds': 11.0}), encoding='utf-8')
    with pytest.raises(MediaBackupError, match='备份文件校验失败'):
        restore_paired_bundle(bundle, tmp_path / 'damaged')
    assert not (tmp_path / 'damaged').exists()

    original.with_suffix('.json').write_text(json.dumps({**metadata, 'sha256': '0' * 64}), encoding='utf-8')
    with pytest.raises(MediaBackupError, match='实录编辑元数据'):
        create_paired_backup(root, tmp_path / 'mismatched', offline=True)
    assert not (tmp_path / 'mismatched').exists()

    original.with_suffix('.json').unlink()
    legacy = tmp_path / 'legacy'
    create_paired_backup(root, legacy, offline=True)
    assert json.loads((legacy / 'media/manifest.json').read_text(encoding='utf-8'))['version'] == 1
    legacy_target = tmp_path / 'legacy-recovered'
    legacy_report = restore_paired_bundle(legacy, legacy_target)
    assert legacy_report['recording_metadata_to_review'] == 1
    assert (legacy_target / relative).read_bytes() == original.read_bytes()


@pytest.mark.parametrize('relocate', [False, True])
def test_registered_video_reaches_browser_only_after_integrity_check(source, tmp_path, monkeypatch, relocate):
    from types import SimpleNamespace

    from fastapi.testclient import TestClient
    from apps.api.main import create_app

    root, _, video_id = source
    alias = '.local/generated-media/fixture.mp4'
    original = root / alias
    source_bytes = original.read_bytes()
    digest = sha256(source_bytes).hexdigest()
    policy = OperationsPolicyStore(root / '.local/operations-policy.json')
    policy.update_stop(paused=True, reason='Synthetic fixture')
    saved_path = original.with_name(original.name.upper()) if os.name == 'nt' else original
    variant = {'platform': 'YouTube', 'title': 'Fixture', 'body': 'Fixture',
               'video': {'video_path': str(saved_path)},
               'youtube_options': {'visibility': 'PRIVATE', 'made_for_kids': False}}
    if relocate:
        variant['video']['assembly'] = {'media_object_id': video_id, 'output_sha256': digest}
    approval = {'reviewedAt': '2026-11-10T00:00:00Z', 'facts_checked': True, 'style_checked': True,
                'rights_checked': True, 'media_checked': True, 'platforms': ['YouTube']}
    state = {'tasks': [], 'accounts': [{'id': 'acct', 'platform': 'YouTube', 'name': 'Fixture'}],
             'contents': [{'id': 'draft', 'status': 'ready', 'accountId': 'acct', 'variants': [variant], 'approval': approval}],
             'inbox': [], 'settings': {'runMode': 'manual_export'}}
    (root / '.local/workflow-state.json').write_text(json.dumps({'state': state, 'revision': 'fixture'}), encoding='utf-8')

    current = root
    for index in range(2 if relocate else 0):
        bundle = tmp_path / f'bundle-{index}'
        create_paired_backup(current, bundle, offline=True)
        current = tmp_path / f'restored-{index}'
        report = restore_paired_bundle(bundle, current)
        assert report['legacy_path_references_to_review'] == 0
        assert report['verified_relocated_path_references'] == 1

    assert not WorkspaceMedia(root).catalog.resolve_alias(RESTORED_PATH_ALIAS, media_path_digest(original))
    with pytest.raises(MediaCatalogError, match='媒体对象与视频路径不匹配'):
        WorkspaceMedia(current).resolve_registered_video(saved_path, {'media_object_id': 'wrong-object'})
    catalog = WorkspaceMedia(current).catalog
    snapshot = WorkspaceMediaReferences(current).collect()
    assert 'legacy_path_reference' in catalog.protections(catalog.get(video_id), snapshot)
    state_path = current / '.local/workflow-state.json'
    restored_draft = json.loads(state_path.read_text(encoding='utf-8'))['state']['contents'][0]
    assert restored_draft['variants'][0] == variant and restored_draft['approval'] == approval
    policy = OperationsPolicyStore(current / '.local/operations-policy.json')
    assert policy.get()['emergency_stop']
    policy.update_stop(paused=False, reason='Simulated operator review')

    monkeypatch.setattr('apps.api.main.PROJECT_ROOT', current)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', state_path)
    monkeypatch.delenv('WORKFLOW_DEV_DIRECT_PUBLISH', raising=False)
    calls = []

    def launch(command, **kwargs):
        calls.append(json.loads(Path(command[command.index('--job') + 1]).read_text(encoding='utf-8')))
        return SimpleNamespace(pid=12345)

    monkeypatch.setattr('adapters.platform_browser.operator.subprocess.Popen', launch)
    client = TestClient(create_app(operations_policy_store=policy))
    command = {'target': 'publish', 'content_id': 'draft', 'account': {'id': 'acct'}}
    endpoint = '/internal/platforms/YouTube/browser:open'
    recovered_video = current / alias
    recovered_video.write_bytes(source_bytes[:-1] + b'!')
    blocked = client.post(endpoint, json=command)
    assert blocked.status_code == 400, blocked.text
    assert blocked.json()['detail']['code'] == 'BROWSER_VIDEO_INTEGRITY_FAILED'
    assert not calls
    if relocate:
        assert original.read_bytes() == source_bytes

    recovered_video.write_bytes(source_bytes)
    response = client.post(endpoint, json=command)
    assert response.status_code == 200, response.text
    assert len(calls) == 1 and os.path.normcase(calls[0]['video_path']) == os.path.normcase(recovered_video)
    assert calls[0]['video_integrity'] == {'sha256': digest, 'size_bytes': len(source_bytes)}
    assert calls[0]['auto_publish'] is False


def test_paired_bundle_verifies_embedded_source_material_and_terms(source, tmp_path):
    paired_packages(source, tmp_path)
    root = source[0]
    db_path = root / '.local/source-library.sqlite3'
    library = create_source_library(db_path)
    try:
        entry = library.capture({'title': 'Synthetic source', 'language': 'en-US', 'excerpt': 'Source excerpt',
                                 'collection_basis': 'owned', 'collection_note': 'Test fixture',
                                 'terms_excerpt': 'Synthetic terms'}, actor_id=uuid4(), idempotency_key='capture-fixture')
    finally:
        library.connection.close()
    bundle = tmp_path / 'bundle'
    create_paired_backup(root, bundle, offline=True)
    target = tmp_path / 'recovered'
    report = restore_paired_bundle(bundle, target)
    assert report['verified_object_refs'] == 1
    assert report['verified_embedded_source_refs'] == 2
    restored = create_source_library(target / '.local/source-library.sqlite3')
    try:
        assert restored.get(entry['snapshot']['id'])['material'] == entry['material']
    finally:
        restored.connection.close()

    connection = sqlite3.connect(db_path)
    try:
        with connection:
            connection.execute('DROP TRIGGER studio_source_materials_no_update')
            connection.execute('UPDATE studio_source_materials SET material_json=?', (json.dumps({'terms_excerpt': 'changed'}),))
    finally:
        connection.close()
    with pytest.raises(MediaBackupError, match='缺失的对象'):
        create_paired_backup(root, tmp_path / 'tampered', offline=True)
    assert not (tmp_path / 'tampered').exists()


def test_paired_backup_holds_media_guard_across_both_packages(source, tmp_path, monkeypatch):
    import apps.media_backup as backup_module

    paired_packages(source, tmp_path)
    root = source[0]
    business_ready = threading.Event()
    release = threading.Event()
    attempted = threading.Event()
    acquired = threading.Event()

    def pause_after_business(*args, **kwargs):
        create_offline_backup(*args, **kwargs)
        business_ready.set()
        assert release.wait(15)

    def take_reference_lock():
        attempted.set()
        with media_reference_guard(root / '.local'):
            acquired.set()

    monkeypatch.setattr(backup_module, 'create_offline_backup', pause_after_business)
    with ThreadPoolExecutor(max_workers=2) as pool:
        backup = pool.submit(create_paired_backup, root, tmp_path / 'bundle', offline=True)
        try:
            assert business_ready.wait(10)
            contender = pool.submit(take_reference_lock)
            assert attempted.wait(10)
            assert not acquired.wait(0.25)
        finally:
            release.set()
        assert backup.result(timeout=20)['kind'] == 'workspace-paired-offline'
        contender.result(timeout=20)
    assert acquired.is_set()


def test_paired_bundle_rejects_changed_manifest_before_recovery(source,tmp_path):
    paired_packages(source,tmp_path);bundle=tmp_path/'bundle'
    create_paired_backup(source[0],bundle,offline=True)
    manifest=bundle/'media/manifest.json'
    manifest.write_text(manifest.read_text(encoding='utf-8')+' ',encoding='utf-8')
    with pytest.raises(MediaBackupError,match='绑定'):
        restore_paired_bundle(bundle,tmp_path/'recovered')
    assert not (tmp_path/'recovered').exists()


def test_paired_backup_rejects_business_change_between_packages(source,tmp_path,monkeypatch):
    paired_packages(source,tmp_path);root=source[0]
    import apps.media_backup as module
    original=module.create_media_backup
    def change_after_media(*args,**kwargs):
        result=original(*args,**kwargs)
        path=root/'.local/workflow-state.json';record=json.loads(path.read_text(encoding='utf-8'))
        record['revision']='changed-during-backup'
        path.write_text(json.dumps(record),encoding='utf-8')
        return result
    monkeypatch.setattr(module,'create_media_backup',change_after_media)
    with pytest.raises(MediaBackupError,match='发生变化'):
        create_paired_backup(root,tmp_path/'bundle',offline=True)
    assert not (tmp_path/'bundle').exists()


def test_paired_backup_rejects_media_change_between_packages(source,tmp_path,monkeypatch):
    paired_packages(source,tmp_path);root=source[0]
    import apps.media_backup as module
    original=module.create_offline_backup
    def change_after_business(*args,**kwargs):
        result=original(*args,**kwargs)
        WorkspaceMedia(root).register_image(URI,{'source':'added-during-backup'},actor_id='fixture')
        return result
    monkeypatch.setattr(module,'create_offline_backup',change_after_business)
    with pytest.raises(MediaBackupError,match='发生变化'):
        create_paired_backup(root,tmp_path/'bundle',offline=True)
    assert not (tmp_path/'bundle').exists()


def test_paired_backup_requires_explicit_offline_confirmation(source,tmp_path):
    paired_packages(source,tmp_path)
    with pytest.raises(MediaBackupError):create_paired_backup(source[0],tmp_path/'bundle')
    assert not (tmp_path/'bundle').exists()


def test_media_backup_refuses_active_staging_then_succeeds_afterward(source,tmp_path,monkeypatch):
    from infra.foundation.local_storage import LocalStorage
    root,_,_=source;file=root/'.local/generated-media/second.mp4'
    file.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'second-video')
    ready=threading.Event();release=threading.Event();original=LocalStorage.stage_file
    @contextmanager
    def paused(self,*args,**kwargs):
        with original(self,*args,**kwargs) as staged:
            ready.set()
            assert release.wait(15)
            yield staged
    monkeypatch.setattr(LocalStorage,'stage_file',paused)
    service=WorkspaceMedia(root)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future=pool.submit(service.capture_native,{'version_id':'v2'},file,actor_id='fixture')
        try:
            assert ready.wait(10)
            with pytest.raises(MediaBackupError,match='暂存'):
                create_media_backup(root,tmp_path/'backup',offline=True)
            assert not (tmp_path/'backup').exists()
        finally:release.set()
        assert future.result(timeout=10)['media_registration']['status']=='registered'
    assert create_media_backup(root,tmp_path/'afterward',offline=True)['kind']=='workspace-media-only'


def test_backup_holds_staging_reservation_until_snapshot_is_complete(source,tmp_path,monkeypatch):
    import apps.media_backup as backup_module
    from infra.foundation.local_storage import LocalStorage
    root,_,_=source;file=root/'.local/generated-media/second.mp4'
    file.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'second-video')
    backup_ready=threading.Event();release=threading.Event();attempted=threading.Event()
    original_check=backup_module._require_no_incoming;original_stage=LocalStorage._stage
    def paused_check(path):
        original_check(path)
        if not backup_ready.is_set():
            backup_ready.set()
            assert release.wait(15)
    def notify_stage(self,stream,**kwargs):
        attempted.set()
        return original_stage(self,stream,**kwargs)
    monkeypatch.setattr(backup_module,'_require_no_incoming',paused_check)
    monkeypatch.setattr(LocalStorage,'_stage',notify_stage)
    service=WorkspaceMedia(root)
    with ThreadPoolExecutor(max_workers=2) as pool:
        backup=pool.submit(create_media_backup,root,tmp_path/'backup',offline=True)
        try:
            assert backup_ready.wait(10)
            writer=pool.submit(service.capture_native,{'version_id':'v2'},file,actor_id='fixture')
            assert attempted.wait(10)
            assert not list((root/'.local/media-objects/incoming').glob('*.part'))
            assert not writer.done()
        finally:release.set()
        assert backup.result(timeout=20)['kind']=='workspace-media-only'
        assert writer.result(timeout=20)['media_registration']['status']=='registered'
    restored=tmp_path/'restored'
    restore_media_backup(tmp_path/'backup',restored)
    assert WorkspaceMedia(restored).catalog.summary()['total_assets']==2


def test_paired_backup_refuses_leftover_staging_without_deleting_it(source,tmp_path):
    paired_packages(source,tmp_path);incoming=source[0]/'.local/media-objects/incoming'
    incoming.mkdir(exist_ok=True);leftover=incoming/'unfinished.part';leftover.write_bytes(b'fixture')
    with pytest.raises(MediaBackupError,match='暂存'):
        create_paired_backup(source[0],tmp_path/'bundle',offline=True)
    assert leftover.read_bytes()==b'fixture' and not (tmp_path/'bundle').exists()


@pytest.mark.parametrize('when',['before','during'])
def test_paired_backup_rejects_original_media_changed_from_registered_bytes(source,tmp_path,monkeypatch,when):
    paired_packages(source,tmp_path);root=source[0];path=root/'.local/generated-media/fixture.mp4'
    def change():
        data=bytearray(path.read_bytes());data[-1]^=1;path.write_bytes(data)
    if when=='before':change()
    else:
        import apps.media_backup as module
        original=module.create_offline_backup
        def change_after_business(*args,**kwargs):
            result=original(*args,**kwargs);change();return result
        monkeypatch.setattr(module,'create_offline_backup',change_after_business)
    with pytest.raises(MediaBackupError,match='不一致'):
        create_paired_backup(root,tmp_path/'bundle',offline=True)
    assert not (tmp_path/'bundle').exists()


def test_paired_bundle_cli_create_and_restore(source,tmp_path):
    paired_packages(source,tmp_path)
    script=Path(__file__).resolve().parents[2]/'scripts/media-backup.py'
    bundle=tmp_path/'bundle';target=tmp_path/'recovered'
    commands=[
        ['create-paired','--root',str(source[0]),'--destination',str(bundle),'--offline'],
        ['restore-bundle','--backup',str(bundle),'--destination',str(target)],
    ]
    for arguments in commands:
        result=subprocess.run([sys.executable,str(script),*arguments],capture_output=True,text=True,encoding='utf-8',timeout=90)
        assert result.returncode==0,result.stderr
        assert json.loads(result.stdout)['ok']
    assert WorkspaceMedia(target).catalog.verified_path(source[1]).read_bytes()==PNG


def test_paired_backup_rejects_missing_source_media_reference(source,tmp_path):
    paired_packages(source,tmp_path,media_id='missing-source-object')
    with pytest.raises(MediaBackupError,match='缺失'):
        create_paired_backup(source[0],tmp_path/'bundle',offline=True)
    assert not (tmp_path/'bundle').exists()


def test_paired_backup_detects_reference_sidecar_created_between_packages(source,tmp_path,monkeypatch):
    paired_packages(source,tmp_path);root=source[0]
    import apps.media_backup as module
    original=module.create_offline_backup
    def change_after_business(*args,**kwargs):
        result=original(*args,**kwargs)
        (root/'.local/generated-media/new-sidecar.json').write_text('{"fixture":"changed"}',encoding='utf-8')
        return result
    monkeypatch.setattr(module,'create_offline_backup',change_after_business)
    with pytest.raises(MediaBackupError,match='发生变化'):
        create_paired_backup(root,tmp_path/'bundle',offline=True)
    assert not (tmp_path/'bundle').exists()


def test_paired_backup_rejects_unregistered_media_path(source,tmp_path):
    paired_packages(source,tmp_path,video_path='.local/generated-media/unregistered.mp4')
    with pytest.raises(MediaBackupError,match='未登记'):
        create_paired_backup(source[0],tmp_path/'bundle',offline=True)
    assert not (tmp_path/'bundle').exists()


def test_bundle_restore_rechecks_manifest_before_commit(source,tmp_path,monkeypatch):
    paired_packages(source,tmp_path);bundle=tmp_path/'bundle'
    create_paired_backup(source[0],bundle,offline=True)
    import apps.media_backup as module
    original=module.restore_media_backup
    def change_after_media(*args,**kwargs):
        result=original(*args,**kwargs)
        path=bundle/'business/manifest.json'
        path.write_text(path.read_text(encoding='utf-8')+' ',encoding='utf-8')
        return result
    monkeypatch.setattr(module,'restore_media_backup',change_after_media)
    with pytest.raises(MediaBackupError,match='清单发生变化'):
        restore_paired_bundle(bundle,tmp_path/'recovered')
    assert not (tmp_path/'recovered').exists()
