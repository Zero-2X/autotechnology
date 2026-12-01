import base64
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

import pytest

from apps.media_backup import (MediaBackupError, create_media_backup, create_paired_backup,
                               restore_media_backup, restore_paired_bundle)
from apps.media_workspace import WorkspaceMedia
from infra.foundation.storage import StorageError
from infra.foundation.local_storage import LocalStorage
from modules.media.catalog import MediaCatalogError, PURGE_GRACE_SECONDS
from modules.operations import OperationsPolicyStore
from packages.local_state.media_coordination import media_write_activity


PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrZkAAAAASUVORK5CYII=')
URI = 'data:image/png;base64,' + base64.b64encode(PNG).decode()


@pytest.fixture
def workspace(tmp_path):
    service = WorkspaceMedia(tmp_path / 'workspace')
    asset = service.register_image(URI, {'asset_id': 'fixture-image'}, actor_id='fixture')
    service.state_path.write_text(json.dumps({'state': {'contents': []}, 'revision': 'fixture'}), encoding='utf-8')
    return service, asset['id']


def test_offline_command_quarantines_backs_up_and_restores_private_bytes(workspace, tmp_path):
    service, asset_id = workspace
    source_bytes = service.catalog.verified_path(asset_id)
    cli = Path(__file__).resolve().parents[3] / 'scripts/media-lifecycle.py'

    def run(action, *options, offline=True):
        command = [sys.executable, str(cli), action, '--root', str(service.root), '--asset', asset_id, *options]
        if offline:
            command.append('--offline')
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=20)
        return result.returncode, json.loads(result.stdout if result.returncode == 0 else result.stderr)

    code, rejected = run('preview', offline=False)
    assert code == 1 and rejected['code'] == 'MEDIA_OFFLINE_REQUIRED'
    code, preview = run('preview')
    assert code == 0 and preview['eligible']
    code, isolated = run('quarantine', '--expected-preview', preview['preview_fingerprint'], '--reason', 'Synthetic quarantine')
    assert code == 0 and isolated['lifecycle_state'] == 'quarantined'
    with pytest.raises(MediaCatalogError, match='已隔离'):
        service.catalog.verified_path(asset_id)
    assert source_bytes.read_bytes() == PNG
    assert service.inventory()['items'][0]['lifecycle_state'] == 'quarantined'
    backup, target = tmp_path / 'package', tmp_path / 'restored'
    create_media_backup(service.root, backup, offline=True)
    restore_media_backup(backup, target)
    assert WorkspaceMedia(target).catalog.get(asset_id)['lifecycle_state'] == 'quarantined'
    code, recovered = run('restore', '--expected-revision', str(isolated['lifecycle_revision']), '--reason', 'Synthetic restore')
    assert code == 0 and recovered['lifecycle_state'] == 'active'
    assert recovered['lifecycle_revision'] > isolated['lifecycle_revision']
    assert service.catalog.verified_path(asset_id).read_bytes() == PNG
    with sqlite3.connect(service.catalog.path) as db:
        assert db.execute('SELECT event FROM media_catalog_events ORDER BY id').fetchall() == [
            ('registered',), ('quarantined',), ('restored',),
        ]


def test_quarantine_rechecks_protections_and_rejects_changed_or_unavailable_scan(workspace):
    service, asset_id = workspace
    preview = service.preview_quarantine(asset_id, offline=True)
    options = {'expected_preview': preview['preview_fingerprint'], 'actor_id': 'fixture', 'reason': 'Synthetic quarantine', 'offline': True}

    saved_state = service.state_path.read_bytes()
    service.state_path.unlink()
    assert service.inspect_lifecycle(asset_id)['cleanup_preview'] is None
    with pytest.raises(MediaCatalogError) as missing:
        service.quarantine(asset_id, **options)
    assert missing.value.code == 'MEDIA_PREVIEW_INCOMPLETE'
    service.state_path.write_bytes(saved_state)

    with media_write_activity(service.root / '.local'):
        with pytest.raises(MediaCatalogError) as busy:
            service.quarantine(asset_id, **options)
        assert busy.value.code == 'MEDIA_MAINTENANCE_BUSY'

    service.catalog.hold(asset_id, reason='Synthetic manual hold', actor_id='fixture')
    with pytest.raises(MediaCatalogError) as protected:
        service.quarantine(asset_id, **options)
    assert protected.value.code == 'MEDIA_PROTECTED'
    service.catalog.release_hold(asset_id, actor_id='fixture')
    service.state_path.write_text('{invalid', encoding='utf-8')
    with pytest.raises(MediaCatalogError) as incomplete:
        service.quarantine(asset_id, **options)
    assert incomplete.value.code == 'MEDIA_PREVIEW_INCOMPLETE'
    service.state_path.write_text(json.dumps({'state': {'contents': []}}), encoding='utf-8')
    with pytest.raises(MediaCatalogError) as stale:
        service.quarantine(asset_id, **options)
    assert stale.value.code == 'MEDIA_PREVIEW_STALE'

    redacted = {'data_uri': {'sha256': sha256(URI.encode()).hexdigest()}}
    service.state_path.write_text(json.dumps({'state': {'contents': [redacted]}}), encoding='utf-8')
    checked = service.preview_quarantine(asset_id, offline=True)
    assert not checked['eligible'] and 'history_reference' in checked['protection_reasons']
    service.state_path.write_text(json.dumps({'state': {'contents': [{'asset_ids': ['fixture-image']}]}}), encoding='utf-8')
    checked = service.preview_quarantine(asset_id, offline=True)
    assert not checked['eligible'] and 'identifier_reference' in checked['protection_reasons']
    assert service.catalog.verified_path(asset_id).read_bytes() == PNG


def test_restore_requires_current_revision_and_verified_bytes(workspace):
    service, asset_id = workspace
    path = service.catalog.verified_path(asset_id)
    preview = service.preview_quarantine(asset_id, offline=True)
    isolated = service.quarantine(asset_id, expected_preview=preview['preview_fingerprint'],
                                  actor_id='fixture', reason='Synthetic quarantine', offline=True)
    options = {'actor_id': 'fixture', 'reason': 'Synthetic restore', 'offline': True}
    with pytest.raises(MediaCatalogError) as conflict:
        service.restore_quarantined(asset_id, expected_revision=isolated['lifecycle_revision'] + 1, **options)
    assert conflict.value.code == 'MEDIA_CONFLICT'
    path.write_bytes(b'X' * len(PNG))
    with pytest.raises(StorageError):
        service.restore_quarantined(asset_id, expected_revision=isolated['lifecycle_revision'], **options)
    assert service.catalog.get(asset_id)['lifecycle_state'] == 'quarantined'


def _isolate(service, asset_id):
    preview = service.preview_quarantine(asset_id, offline=True)
    return service.quarantine(asset_id, expected_preview=preview['preview_fingerprint'],
                              actor_id='fixture', reason='Synthetic quarantine', offline=True)


def _purge(service, asset_id, preview):
    return service.purge_quarantined(asset_id, expected_preview=preview,
                                    confirm_asset=asset_id, actor_id='fixture', reason='Synthetic purge', offline=True)


def test_purge_enforces_grace_period_confirmation_and_new_references(workspace):
    service, asset_id = workspace
    path = service.catalog.verified_path(asset_id)
    isolated = _isolate(service, asset_id)
    available_at = isolated['quarantined_at'] + PURGE_GRACE_SECONDS
    service.catalog.clock = lambda: available_at - 1
    preview = service.preview_purge(asset_id, offline=True)
    assert preview['preview_fingerprint'] is None and 'purge_grace_period' in preview['protection_reasons']
    with pytest.raises(MediaCatalogError, match='宽限期'):
        _purge(service, asset_id, 'a' * 64)
    service.catalog.clock = lambda: available_at
    fingerprint = service.preview_purge(asset_id, offline=True)['preview_fingerprint']
    with pytest.raises(MediaCatalogError) as wrong_asset:
        service.purge_quarantined(asset_id, expected_preview=fingerprint, confirm_asset='different',
                                  actor_id='fixture', reason='Synthetic purge', offline=True)
    assert wrong_asset.value.code == 'MEDIA_PURGE_CONFIRMATION'
    service.state_path.write_text(json.dumps({'state': {'contents': [{'media_object_id': asset_id}]}}), encoding='utf-8')
    with pytest.raises(MediaCatalogError) as protected:
        _purge(service, asset_id, fingerprint)
    assert protected.value.code == 'MEDIA_PURGE_BLOCKED'
    service.state_path.write_text(json.dumps({'state': {'contents': []}}), encoding='utf-8')
    with pytest.raises(MediaCatalogError) as stale:
        _purge(service, asset_id, fingerprint)
    assert stale.value.code == 'MEDIA_PREVIEW_STALE'
    assert path.read_bytes() == PNG and service.catalog.get(asset_id)['lifecycle_state'] == 'quarantined'


@pytest.mark.parametrize('interrupted_at', ['unlink', 'final_audit'])
def test_purge_resumes_after_interruption_and_preserves_tombstone_in_backup(workspace, tmp_path, monkeypatch, interrupted_at):
    service, asset_id = workspace
    path = service.catalog.verified_path(asset_id)
    isolated = _isolate(service, asset_id)
    service.catalog.clock = lambda: isolated['quarantined_at'] + PURGE_GRACE_SECONDS
    fingerprint = service.preview_purge(asset_id, offline=True)['preview_fingerprint']
    unlink = Path.unlink
    audit = service.catalog._event

    def fail_unlink(target, *args, **kwargs):
        if target == path:
            raise OSError('Synthetic file still in use')
        return unlink(target, *args, **kwargs)

    def fail_audit(db, identity, event, actor, details):
        if event == 'purged':
            raise OSError('Synthetic audit interruption')
        return audit(db, identity, event, actor, details)

    with monkeypatch.context() as failure:
        if interrupted_at == 'unlink':
            failure.setattr(Path, 'unlink', fail_unlink)
        else:
            failure.setattr(service.catalog, '_event', fail_audit)
        with pytest.raises(OSError):
            _purge(service, asset_id, fingerprint)

    assert path.exists() == (interrupted_at == 'unlink')
    assert service.catalog.get(asset_id)['lifecycle_state'] == 'purging'
    with pytest.raises(MediaBackupError, match='未完成'):
        create_media_backup(service.root, tmp_path / 'pending', offline=True)
    storage = LocalStorage(service.root / '.local/media-objects', initialize=False)
    with pytest.raises(StorageError, match='purged'):
        storage.put(service.catalog.org_id, 'media/' + asset_id, PNG, content_type='image/png')
    resumed = service.preview_purge(asset_id, offline=True)
    assert resumed['eligible'] and resumed['preview_fingerprint'] != fingerprint
    if interrupted_at == 'unlink':
        path.write_bytes(b'X' * len(PNG))
        with pytest.raises(StorageError, match='bytes changed'):
            _purge(service, asset_id, resumed['preview_fingerprint'])
        assert path.read_bytes() == b'X' * len(PNG)
        path.write_bytes(PNG)
    completed = _purge(service, asset_id, resumed['preview_fingerprint'])
    assert completed['lifecycle_state'] == 'purged' and not path.exists()
    assert service.catalog.summary() == {'total_assets': 1, 'total_bytes': 0}
    with pytest.raises(MediaCatalogError) as restore:
        service.restore_quarantined(asset_id, expected_revision=completed['lifecycle_revision'],
                                    actor_id='fixture', reason='Synthetic restore', offline=True)
    assert restore.value.code == 'MEDIA_CONFLICT'
    package, target = tmp_path / 'completed', tmp_path / 'restored'
    manifest = create_media_backup(service.root, package, offline=True)
    assert len(manifest['files']) == 2
    restore_media_backup(package, target)
    assert WorkspaceMedia(target).catalog.get(asset_id)['lifecycle_state'] == 'purged'


def test_offline_purge_command_preserves_unregistered_files_and_paired_backup(workspace, tmp_path):
    service, asset_id = workspace
    unrelated = service.root / '.local/unregistered.png'
    unrelated.write_bytes(PNG)
    service.catalog.clock = lambda: time.time() - PURGE_GRACE_SECONDS - 60
    _isolate(service, asset_id)
    cli = Path(__file__).resolve().parents[3] / 'scripts/media-lifecycle.py'
    options = ['--root', str(service.root), '--asset', asset_id, '--offline']
    preview = subprocess.run([sys.executable, str(cli), 'purge-preview', *options],
                             capture_output=True, text=True, encoding='utf-8', timeout=20, check=True)
    fingerprint = json.loads(preview.stdout)['preview_fingerprint']
    result = subprocess.run([sys.executable, str(cli), 'purge', *options, '--expected-preview', fingerprint,
                             '--confirm-asset', asset_id, '--reason', 'Synthetic purge'],
                            capture_output=True, text=True, encoding='utf-8', timeout=20, check=True)
    assert json.loads(result.stdout)['lifecycle_state'] == 'purged'
    assert unrelated.read_bytes() == PNG
    with pytest.raises(MediaCatalogError) as derived:
        service.catalog.register(command_key='new-derivative', kind='image', content_type='image/png',
                                 provenance={}, actor_id='fixture', content=PNG, parents=[asset_id])
    assert derived.value.code == 'MEDIA_PURGED'
    policy = OperationsPolicyStore(service.root / '.local/operations-policy.json')
    policy.update_stop(paused=True, reason='Synthetic workspace fixture')
    state = {'tasks': [], 'accounts': [], 'contents': [], 'inbox': [], 'settings': {'runMode': 'manual_export'}}
    service.state_path.write_text(json.dumps({'state': state, 'revision': 'fixture'}), encoding='utf-8')
    package = tmp_path / 'bundle'
    create_paired_backup(service.root, package, offline=True)
    target = tmp_path / 'combined'
    restore_paired_bundle(package, target)
    assert WorkspaceMedia(target).catalog.get(asset_id)['lifecycle_state'] == 'purged'
    state['contents'] = [{'id': 'draft', 'status': 'draft', 'media_object_id': asset_id}]
    service.state_path.write_text(json.dumps({'state': state, 'revision': 'changed'}), encoding='utf-8')
    with pytest.raises(MediaBackupError, match='缺失的对象'):
        create_paired_backup(service.root, tmp_path / 'inconsistent', offline=True)
    state['contents'] = [{'id': 'draft', 'status': 'draft', 'asset_ids': ['fixture-image']}]
    service.state_path.write_text(json.dumps({'state': state, 'revision': 'alias-only'}), encoding='utf-8')
    with pytest.raises(MediaBackupError, match='已清除的媒体标识'):
        create_paired_backup(service.root, tmp_path / 'inconsistent-alias', offline=True)
