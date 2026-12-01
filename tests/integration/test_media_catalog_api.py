"""Media endpoints against an isolated IAM, state file and private byte store."""
import base64
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from http.cookies import SimpleCookie
import json
import sqlite3
from threading import Event
import time

from fastapi.testclient import TestClient
import pytest

from apps.api.main import create_app
from apps.media_workspace import WorkspaceMedia
from infra.foundation.storage import StorageError
from modules.content_studio.draft_revisions import DraftRevisionStore
from modules.iam.infrastructure.console_auth import ConsoleAuthStore
from modules.media.catalog import MediaCatalog, MediaCatalogError, PURGE_GRACE_SECONDS
from modules.operations import OperationsPolicyStore
from packages.local_state.media_coordination import media_write_activity, update_media_reference_json


PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrZkAAAAASUVORK5CYII=')
URI='data:image/png;base64,'+base64.b64encode(PNG).decode()
ORIGIN='http://127.0.0.1:18766'


@pytest.fixture
def media(tmp_path,monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE','production')
    monkeypatch.setenv('WORKFLOW_WEB_ORIGIN',ORIGIN)
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    state=tmp_path/'state.json'
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',state)
    state.write_text(json.dumps({'revision':'fixture-r1','state':{'contents':[{'id':'draft','image':{'data_uri':URI}}]}}),encoding='utf-8')
    auth=ConsoleAuthStore(tmp_path/'auth.sqlite3')
    auth.create_user('owner','synthetic media password only',['owner'])
    app=create_app(console_auth_store=auth,operations_policy_store=OperationsPolicyStore(tmp_path/'policy.json'))
    def client(role):
        if role!='owner':auth.create_user(role,'synthetic media password only',[role])
        value=TestClient(app)
        result=value.post('/internal/auth/login',json={'username':role,'password':'synthetic media password only'},headers={'Origin':ORIGIN})
        assert result.status_code==200,result.text
        value.headers.update({'Origin':ORIGIN,'X-CSRF-Token':result.json()['data']['csrf_token']})
        return value
    return tmp_path,state,app,client


def test_revision_guard_registration_does_not_rewrite_saved_state(media):
    root,state,app,client=media;editor=client('editor');before=state.read_bytes()
    assert editor.get('/internal/media/assets').json()['data']['items']==[]
    assert not (root/'.local').exists()
    for command,expected in [({},400),({'expected_revision':None},400),({'expected_revision':'stale'},409),({'expected_revision':'fixture-r1','actor_id':'forged'},400)]:
        result=editor.post('/internal/media/drafts/draft:register',json=command)
        assert result.status_code==expected,result.text
    assert not (root/'.local/media-catalog.sqlite3').exists()
    result=editor.post('/internal/media/drafts/draft:register',json={'expected_revision':'fixture-r1'},headers={'X-Actor-Id':'forged'})
    assert result.status_code==200,result.text
    data=result.json()['data'];assert not data['errors']
    record=data['registered'][0]
    assert record['created_by']==editor.get('/internal/auth/session').json()['data']['user']['id']
    assert state.read_bytes()==before
    replay=editor.post('/internal/media/drafts/draft:register',json={'expected_revision':'fixture-r1'})
    assert replay.json()['data']['registered'][0]['id']==record['id']
    assert len(editor.get('/internal/media/assets').json()['data']['items'])==1


def test_media_permissions_private_download_and_retention(media):
    _,_,app,client=media;owner=client('owner');viewer=client('viewer')
    assert TestClient(app).get('/internal/media/assets').status_code==401
    assert viewer.post('/internal/media/drafts/draft:register',json={'expected_revision':'fixture-r1'},headers={'X-Role':'owner'}).status_code==403
    record=owner.post('/internal/media/drafts/draft:register',json={'expected_revision':'fixture-r1'}).json()['data']['registered'][0]
    url='/internal/media/assets/'+record['id']
    assert viewer.get(url).status_code==200
    response=viewer.get(url+'/bytes')
    assert response.content==PNG
    assert 'no-store' in response.headers['cache-control']
    assert response.headers['x-content-type-options']=='nosniff'
    assert viewer.post(url+':retain',json={'reason':'forged'},headers={'X-Role':'owner'}).status_code==403
    assert TestClient(app).get(url+'/bytes').status_code==401
    assert owner.get('/internal/media/assets/missing/bytes').status_code==404
    result=owner.post(url+':retain',json={'reason':'keep fixture'},headers={'X-Actor-Id':'forged'})
    assert result.status_code==200,result.text
    assert result.json()['data']['holds'][0]['actor_id']!='forged'
    assert owner.post(url+':release-retention').json()['data']['holds']==[]


def test_short_download_is_bound_to_current_session_and_asset_version(media, monkeypatch):
    _, state, app, client = media
    owner, viewer = client('owner'), client('viewer')
    record = owner.post('/internal/media/drafts/draft:register', json={'expected_revision': 'fixture-r1'}).json()['data']['registered'][0]
    asset_path = '/internal/media/assets/' + record['id']
    assert viewer.get('/internal/media/assets').json()['data']['short_download_available'] is True
    issued = viewer.post(asset_path + ':download-ticket', json={})
    assert issued.status_code == 200, issued.text
    grant = issued.json()['data']
    path = grant['path']
    cookies = SimpleCookie(issued.headers['set-cookie'])
    ticket = cookies['workflow_media_download']
    assert grant['expires_in'] == 60 and ticket['max-age'] == '60' and ticket['path'] == path
    assert ticket['httponly'] and ticket['samesite'] == 'strict' and ticket.value not in issued.text
    assert ticket.value not in state.read_text(encoding='utf-8')
    assert TestClient(app).get(path).status_code == 401
    assert viewer.get(path).content == PNG

    def redeem(other, *, value=ticket.value, url=path):
        session = other.cookies.get('workflow_console_session')
        return other.get(url, headers={'Cookie': f'workflow_console_session={session}; workflow_media_download={value}'})

    assert redeem(owner).status_code == 403
    second_session = TestClient(app)
    assert second_session.post('/internal/auth/login', headers={'Origin': ORIGIN}, json={
        'username': 'viewer', 'password': 'synthetic media password only',
    }).status_code == 200
    assert redeem(second_session).status_code == 403
    assert redeem(viewer, value='malformed').status_code == 403
    assert redeem(viewer, url=path.rsplit('/', 1)[0] + '/' + '0' * 32).status_code == 403
    get = MediaCatalog.get
    with monkeypatch.context() as patch:
        patch.setattr(MediaCatalog, 'get', lambda catalog, identity: {**get(catalog, identity), 'created_at': 'different-version'})
        assert redeem(viewer).status_code == 403
    assert viewer.get(asset_path + '/bytes').content == PNG
    viewer_session = viewer.cookies.get('workflow_console_session')
    assert viewer.post('/internal/auth/logout').status_code == 200
    assert viewer.get(path, headers={'Cookie': f'workflow_console_session={viewer_session}; workflow_media_download={ticket.value}'}).status_code == 401


def test_quarantine_denies_existing_and_new_downloads_and_restore_invalidates_old_ticket(media):
    root, state, _, client = media
    owner = client('owner')
    state.write_text(json.dumps({'revision': 'fixture-r1', 'state': {'contents': []}}), encoding='utf-8')
    service = WorkspaceMedia(root, state_path=state)
    asset = service.register_image(URI, {}, actor_id='fixture')
    asset_path = '/internal/media/assets/' + asset['id']
    issued = owner.post(asset_path + ':download-ticket', json={})
    assert issued.status_code == 200, issued.text
    ticket_path = issued.json()['data']['path']
    assert owner.get(ticket_path).content == PNG
    preview = service.preview_quarantine(asset['id'], offline=True)
    isolated = service.quarantine(asset['id'], expected_preview=preview['preview_fingerprint'],
                                  actor_id='fixture', reason='Synthetic quarantine', offline=True)

    for response in (owner.get(asset_path + '/bytes'), owner.get(ticket_path),
                     owner.post(asset_path + ':download-ticket', json={})):
        assert response.status_code == 409 and response.json()['detail']['code'] == 'MEDIA_QUARANTINED'
    assert owner.get(asset_path).json()['data']['lifecycle_state'] == 'quarantined'

    service.restore_quarantined(asset['id'], expected_revision=isolated['lifecycle_revision'],
                                actor_id='fixture', reason='Synthetic restore', offline=True)
    assert owner.get(asset_path + '/bytes').content == PNG
    assert owner.get(ticket_path).status_code == 403
    issued = owner.post(asset_path + ':download-ticket', json={})
    assert owner.get(issued.json()['data']['path']).content == PNG


def test_purged_media_keeps_metadata_and_denies_download(media):
    root, state, _, client = media
    owner = client('owner')
    state.write_text(json.dumps({'revision': 'fixture-r1', 'state': {'contents': []}}), encoding='utf-8')
    service = WorkspaceMedia(root, state_path=state)
    asset_id = service.register_image(URI, {}, actor_id='fixture')['id']
    preview = service.preview_quarantine(asset_id, offline=True)
    options = {'actor_id': 'fixture', 'reason': 'Synthetic maintenance', 'offline': True}
    isolated = service.quarantine(asset_id, expected_preview=preview['preview_fingerprint'], **options)
    service.catalog.clock = lambda: isolated['quarantined_at'] + PURGE_GRACE_SECONDS
    preview = service.preview_purge(asset_id, offline=True)
    service.purge_quarantined(asset_id, expected_preview=preview['preview_fingerprint'], confirm_asset=asset_id, **options)
    asset_path = '/internal/media/assets/' + asset_id
    assert owner.get(asset_path).json()['data']['lifecycle_state'] == 'purged'
    assert owner.get('/internal/media/assets').json()['data']['total_bytes'] == 0
    for response in (owner.get(asset_path + '/bytes'), owner.post(asset_path + ':download-ticket', json={})):
        assert response.status_code == 410 and response.json()['detail']['code'] == 'MEDIA_PURGED'


def test_workbench_cleanup_preview_tracks_references_and_offline_grace_period(media, monkeypatch):
    root, state, _, client = media
    viewer = client('viewer')
    service = WorkspaceMedia(root, state_path=state)
    now = time.time()
    service.catalog.clock = lambda: now
    monkeypatch.setattr('apps.api.main.WorkspaceMedia', lambda *args, **kwargs: service)
    asset = service.register_image(URI, {}, actor_id='fixture')
    identity = asset['id']
    endpoint = '/internal/media/assets/' + identity + '/lifecycle'

    def save(revision, contents):
        update_media_reference_json(root / '.local', state,
                                    lambda _: {'revision': revision, 'state': {'contents': contents}})

    def inspect():
        response = viewer.get(endpoint)
        assert response.status_code == 200, response.text
        return response.json()['data']

    save('unreferenced', [])
    options = {'actor_id': 'fixture', 'reason': 'Synthetic quarantine', 'offline': True}
    first = service.preview_quarantine(identity, offline=True)
    assert inspect()['cleanup_preview'] == {'operation': 'quarantine', 'eligible': True, 'blocking_reasons': []}

    save('referenced', [{'id': 'draft', 'media_object_id': identity}])
    assert inspect()['cleanup_preview'] == {'operation': 'quarantine', 'eligible': False, 'blocking_reasons': ['asset_reference']}
    with pytest.raises(MediaCatalogError) as protected:
        service.quarantine(identity, expected_preview=first['preview_fingerprint'], **options)
    assert protected.value.code == 'MEDIA_PROTECTED'

    save('reference-removed', [])
    with pytest.raises(MediaCatalogError) as stale:
        service.quarantine(identity, expected_preview=first['preview_fingerprint'], **options)
    assert stale.value.code == 'MEDIA_PREVIEW_STALE'
    fresh = service.preview_quarantine(identity, offline=True)
    service.quarantine(identity, expected_preview=fresh['preview_fingerprint'], **options)
    assert inspect()['cleanup_preview'] == {'operation': 'purge', 'eligible': False, 'blocking_reasons': ['purge_grace_period']}

    now += PURGE_GRACE_SECONDS
    assert inspect()['cleanup_preview'] == {'operation': 'purge', 'eligible': True, 'blocking_reasons': []}
    with media_write_activity(root / '.local'):
        busy = inspect()
        assert busy['reference_check'] == 'incomplete' and busy['cleanup_preview'] is None
    assert service.catalog.get(identity)['lifecycle_state'] == 'quarantined'


def test_authenticated_workbench_restore_checks_permissions_version_and_bytes(media):
    root, state, app, client = media
    owner, editor, viewer = client('owner'), client('editor'), client('viewer')
    state.write_text(json.dumps({'revision': 'fixture-r1', 'state': {'contents': []}}), encoding='utf-8')
    service = WorkspaceMedia(root, state_path=state)
    asset_id = service.register_image(URI, {}, actor_id='fixture')['id']
    path = service.catalog.verified_path(asset_id)
    preview = service.preview_quarantine(asset_id, offline=True)
    isolated = service.quarantine(asset_id, expected_preview=preview['preview_fingerprint'],
                                  actor_id='fixture', reason='Synthetic quarantine', offline=True)
    url = '/internal/media/assets/' + asset_id
    command = {'expected_revision': isolated['lifecycle_revision'], 'reason': 'Synthetic workbench restore'}
    anonymous = TestClient(app)
    assert anonymous.get(url + '/lifecycle').status_code == 401
    assert anonymous.post(url + ':restore', json=command).status_code == 401
    for reader in (editor, viewer):
        assert reader.get(url + '/lifecycle').json()['data']['can_restore'] is False
        assert reader.post(url + ':restore', json=command, headers={'X-Role': 'owner'}).status_code == 403
    inspection = owner.get(url + '/lifecycle').json()['data']
    assert inspection['can_restore'] and inspection['lifecycle_state'] == 'quarantined'
    assert inspection['purge_available_at'] == isolated['quarantined_at'] + PURGE_GRACE_SECONDS
    assert owner.post(url + ':restore', json=command, headers={'X-CSRF-Token': 'forged'}).status_code == 403
    assert owner.post(url + ':restore', json={**command, 'actor_id': 'forged'}).status_code == 400
    assert owner.post(url + ':restore', json={**command, 'expected_revision': command['expected_revision'] + 1}).status_code == 409

    with media_write_activity(root / '.local'):
        busy = owner.get(url + '/lifecycle').json()['data']
        assert not busy['can_restore'] and busy['maintenance_busy'] and busy['reference_check'] == 'incomplete'
        rejected = owner.post(url + ':restore', json=command)
        assert rejected.status_code == 409 and rejected.json()['detail']['code'] == 'MEDIA_MAINTENANCE_BUSY'

    path.write_bytes(b'X' * len(PNG))
    assert owner.post(url + ':restore', json=command).status_code == 503
    assert service.catalog.get(asset_id)['lifecycle_state'] == 'quarantined'
    path.write_bytes(PNG)
    restored = owner.post(url + ':restore', json=command, headers={'X-Actor-Id': 'forged'})
    assert restored.status_code == 200 and restored.json()['data']['lifecycle_state'] == 'active'
    assert owner.get(url + '/bytes').content == PNG
    assert owner.post(url + ':restore', json=command).status_code == 409
    actor = owner.get('/internal/auth/session').json()['data']['user']['id']
    with sqlite3.connect(service.catalog.path) as db:
        rows = db.execute("SELECT actor_id,details_json FROM media_catalog_events WHERE asset_id=? AND event='restored'", (asset_id,)).fetchall()
    assert len(rows) == 1 and rows[0][0] == actor
    assert json.loads(rows[0][1]) == {'reason': command['reason'], 'quarantine_revision': command['expected_revision']}


def test_development_mode_does_not_allow_anonymous_workbench_restore(tmp_path, monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE', 'development')
    monkeypatch.setenv('WORKFLOW_AUTH_REQUIRED', '0')
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT', tmp_path)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', tmp_path / '.local/workflow-state.json')
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(tmp_path / 'policy.json')))
    response = client.post('/internal/media/assets/fixture:restore', json={'expected_revision': 1, 'reason': 'Synthetic restore'},
                           headers={'X-Role': 'owner', 'X-Actor-Id': 'forged'})
    assert response.status_code == 401
    assert not (tmp_path / '.local/media-catalog.sqlite3').exists()


def test_download_integrity_and_catalog_corruption_fail_closed(media):
    root,_,_,client=media;owner=client('owner')
    row=owner.post('/internal/media/drafts/draft:register',json={'expected_revision':'fixture-r1'}).json()['data']['registered'][0]
    from apps.media_workspace import WorkspaceMedia
    path=WorkspaceMedia(root).catalog.verified_path(row['id']);path.write_bytes(b'corrupt')
    response=owner.get('/internal/media/assets/'+row['id']+'/bytes')
    assert response.status_code==503 and str(root) not in response.text
    (root/'.local/media-catalog.sqlite3').write_bytes(b'corrupt sqlite')
    response=owner.get('/internal/media/assets')
    assert response.status_code==503 and str(root) not in response.text


def test_native_motion_output_registers_and_survives_catalog_failure(media,monkeypatch):
    root,_,_,client=media;owner=client('owner')
    path=root/'.local/generated-media/studio-fixture.mp4';path.parent.mkdir(parents=True)
    data=b'\x00\x00\x00\x18ftypisom'+b'x'*20;path.write_bytes(data)
    monkeypatch.setattr('apps.api.main.assemble_motion_video',lambda *args:{'output_path':str(path),'output_sha256':sha256(data).hexdigest(),'version_id':'v1','production_method':'canvas_motion_graphics'})
    response=owner.post('/internal/content/studio:assemble-motion-video',json={})
    assert response.status_code==200,response.text
    record=response.json()['data'];assert record['media_registration']['status']=='registered'
    assert path.read_bytes()==data
    (root/'.local/media-catalog.sqlite3').write_bytes(b'corrupt sqlite')
    response=owner.post('/internal/content/studio:assemble-motion-video',json={})
    assert response.status_code==200,response.text
    assert response.json()['data']['media_registration']['status']=='failed'
    assert path.read_bytes()==data


def test_motion_activity_blocks_preview_through_catalog_registration(media, monkeypatch):
    root, _, _, client = media
    owner = client('owner')
    path = root / '.local/generated-media/studio-fixture.mp4'
    path.parent.mkdir(parents=True)
    data = b'\x00\x00\x00\x18ftypisom' + b'x' * 20
    path.write_bytes(data)
    monkeypatch.setattr('apps.api.main.assemble_motion_video', lambda *args: {
        'output_path': str(path), 'output_sha256': sha256(data).hexdigest(), 'version_id': 'v1',
    })
    capture = WorkspaceMedia.capture_native
    entered, release = Event(), Event()

    def pause_capture(self, *args, **kwargs):
        entered.set()
        assert release.wait(10)
        return capture(self, *args, **kwargs)

    monkeypatch.setattr(WorkspaceMedia, 'capture_native', pause_capture)
    with ThreadPoolExecutor(max_workers=1) as pool:
        render = pool.submit(owner.post, '/internal/content/studio:assemble-motion-video', json={})
        try:
            assert entered.wait(5)
            response = owner.get('/internal/media/reference-preview')
            assert response.status_code == 409
            assert response.json()['detail']['code'] == 'MEDIA_PREVIEW_INCOMPLETE'
        finally:
            release.set()
        assert render.result(timeout=10).json()['data']['media_registration']['status'] == 'registered'
    assert owner.get('/internal/media/reference-preview').status_code == 200


def test_recording_upload_keeps_activity_during_probe_and_clears_it_on_failure(media, monkeypatch):
    root, _, _, client = media
    owner = client('owner')
    activities = root / '.local/media-writes'
    inspected = Event()

    def reject(path):
        assert path.read_bytes() == b'synthetic upload'
        assert len(list(activities.glob('*.active'))) == 1
        inspected.set()
        raise ValueError('synthetic probe failure')

    monkeypatch.setattr('apps.api.main.register_recording', reject)
    response = owner.post('/internal/content/studio/recordings', content=b'synthetic upload')
    assert response.status_code == 400 and inspected.is_set(), response.text
    assert not list(activities.iterdir())
    assert not list((root / '.local/generated-media').glob('recording-*.mp4'))
    assert owner.get('/internal/media/reference-preview').status_code == 200


def test_read_only_reference_preview_requires_identity_and_fails_on_corrupt_state(media):
    _,state,app,client=media;owner=client('owner');viewer=client('viewer')
    assert TestClient(app).get('/internal/media/reference-preview').status_code==401
    created=owner.post('/internal/media/drafts/draft:register',json={'expected_revision':'fixture-r1'})
    assert created.status_code==200
    preview=viewer.get('/internal/media/reference-preview')
    assert preview.status_code==200,preview.text
    data=preview.json()['data']
    assert data['cleanup_authorized'] is False and data['protected']==1 and data['observed_unmatched']==0
    state.write_text('{broken',encoding='utf-8')
    denied=viewer.get('/internal/media/reference-preview')
    assert denied.status_code==409 and denied.json()['detail']['code']=='MEDIA_PREVIEW_INCOMPLETE'


def test_standard_saved_draft_registration_coordinates_catalog_commit(media,monkeypatch):
    root,state,_,client=media;owner=client('owner')
    local=root/'.local';local.mkdir()
    normal_state=local/'workflow-state.json';normal_state.write_bytes(state.read_bytes())
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',normal_state)
    result=owner.post('/internal/media/drafts/draft:register',json={'expected_revision':'fixture-r1'})
    assert result.status_code==200,result.text
    assert len(result.json()['data']['registered'])==1


def test_coordination_timeout_is_reported_without_modifying_state(media,monkeypatch):
    from contextlib import contextmanager
    _,state,_,client=media;owner=client('owner');before=state.read_bytes()
    @contextmanager
    def busy(*args,**kwargs):
        raise TimeoutError('synthetic lock timeout')
        yield
    monkeypatch.setattr('apps.api.main.media_reference_guard',busy)
    result=owner.put('/internal/console/state',json={'state':{'contents':[]},'expected_revision':'fixture-r1'})
    assert result.status_code==409 and result.json()['detail']['code']=='MEDIA_COORDINATION_BUSY'
    assert state.read_bytes()==before


def test_saving_over_legacy_inline_image_requires_retention_before_revision_commit(media, monkeypatch):
    root, state, _, client = media
    owner = client('owner')
    local = root / '.local'
    local.mkdir()
    normal_state = local / 'workflow-state.json'
    before = state.read_bytes()
    normal_state.write_bytes(before)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', normal_state)
    revisions = DraftRevisionStore(local / 'draft-revisions.sqlite3')

    def fail(*args, **kwargs):
        raise StorageError('synthetic storage failure')

    command = {'state': {'contents': [{'id': 'draft', 'title': 'Synthetic replacement'}]}, 'expected_revision': 'fixture-r1'}
    with monkeypatch.context() as patch:
        patch.setattr(WorkspaceMedia, 'register_image', fail)
        rejected = owner.put('/internal/console/state', json=command)
    assert rejected.status_code == 503 and rejected.json()['detail']['code'] == 'DRAFT_MEDIA_RETENTION_FAILED'
    assert normal_state.read_bytes() == before and revisions.list_revisions('draft') == []

    saved = owner.put('/internal/console/state', json=command)
    assert saved.status_code == 200, saved.text
    history = revisions.list_revisions('draft')
    uri_hash = sha256(URI.encode()).hexdigest()
    assert len(history) == 2 and history[-1]['snapshot']['image']['data_uri']['sha256'] == uri_hash
    catalog = WorkspaceMedia(root).catalog
    image_id, = catalog.resolve_alias('data_uri_sha256', uri_hash)
    assert catalog.verified_path(image_id).read_bytes() == PNG
