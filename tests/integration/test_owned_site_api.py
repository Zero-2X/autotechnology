from hashlib import sha256
from io import BytesIO
import json
import shutil
from uuid import uuid4
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from fastapi.testclient import TestClient

from apps.api import main as api
from modules.content_studio.owned_site import OwnedSiteCatalog
from modules.operations.offline_backup import create_offline_backup, restore_offline_backup
from modules.operations.policy import OperationsPolicyStore


SITE = '/internal/content/owned-site'


def _client(tmp_path, monkeypatch):
    monkeypatch.setattr(api, 'PROJECT_ROOT', tmp_path)
    monkeypatch.setattr(api, 'CONSOLE_STATE_PATH', tmp_path / 'state.json')
    return TestClient(api.create_app())


def _drafts(source):
    contents = []
    for key, locale, platform, title, body in (
        ('zh', 'zh-CN', '小红书', '可追溯的 <标题>', '中文正文 & 核对。\n\n后续段落。'),
        ('en', 'en-US', 'X', 'Traceable engineering', '<script>never execute</script>\n\nIndependent English text.\n\n## Example\n```python\nprint(1 < 2)\n```'),
    ):
        contents.append({'id': key, 'status': 'ready', 'title': title, 'sourceRecord': source,
                         'variants': [{'locale': locale, 'platform': platform, 'title': title, 'body': body}],
                         'coverData': 'PRIVATE_COVER_BYTES',
                         'approval': {'reviewedAt': '2026-11-10T00:00:00Z', 'reviewedBy': str(uuid4()), 'platforms': [platform],
                                      **dict.fromkeys(('facts_checked', 'style_checked', 'rights_checked', 'media_checked'), True)}})
    return {'contents': contents, 'accounts': [], 'tasks': [], 'inbox': [], 'settings': {'apiKey': 'PRIVATE_KEY_FIXTURE'}}


def _approve():
    return {'expected_version': 0, 'author': 'Public Engineering Team', 'note': 'PRIVATE_REVIEW_NOTE', 'public_text_reviewed': True,
            'selections': {'zh-CN': {'content_id': 'zh', 'platform': '小红书'}, 'en-US': {'content_id': 'en', 'platform': 'X'}}}


def _post(client, path, body, key=None):
    return client.post(path, json=body, headers={'Idempotency-Key': key or uuid4().hex})


def test_bilingual_bundle_is_approved_reproducible_and_removed_on_withdrawal(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    state = _drafts({'kind': 'original_brief', 'rights_status': 'not_applicable'})
    saved = client.put('/internal/console/state', json={'state': state})
    assert saved.status_code == 200, saved.text
    assert client.get(SITE).json()['data'] == {'articles': []}
    assert not (tmp_path / 'owned-site.sqlite3').exists()
    assert client.get(SITE, headers={'X-Org-Id': str(uuid4())}).status_code == 403

    path = SITE + '/engineering-trace/approve'
    body = _approve()
    assert _post(client, path, {**body, 'public_text_reviewed': False}).status_code == 400
    assert _post(client, SITE + '/con/approve', body).status_code == 400
    swapped = {'zh-CN': body['selections']['en-US'], 'en-US': body['selections']['zh-CN']}
    assert _post(client, path, {**body, 'selections': swapped}).status_code == 400
    key = uuid4().hex
    reviewed = _post(client, path, body, key)
    assert reviewed.status_code == 200, reviewed.text
    assert _post(client, path, body, key).json()['data'] == reviewed.json()['data']
    assert _post(client, path, {**body, 'note': 'Different'}, key).status_code == 409

    package = client.post(SITE + '/export', json={'origin': 'https://notes.example.test'})
    assert package.status_code == 200, package.text if package.status_code != 200 else ''
    assert package.headers['content-type'] == 'application/zip'
    assert client.post(SITE + '/export', json={'origin': 'https://user:password@example.test'}).status_code == 400
    assert client.post(SITE + '/export', json={'origin': 'https://notes.example.test'}).content == package.content
    with ZipFile(BytesIO(package.content)) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        assert manifest['article_count'] == 2
        assert {name: sha256(archive.read(name)).hexdigest() for name in archive.namelist() if name != 'manifest.json'} == manifest['sha256']
        assert {'index.html', 'site.css', 'zh/index.html', 'en/index.html', 'sitemap.xml', 'robots.txt',
                'zh/rss.xml', 'en/rss.xml', 'zh/atom.xml', 'en/atom.xml'} <= set(archive.namelist())
        zh, en = ('/' + lang + '/articles/engineering-trace.html' for lang in ('zh', 'en'))
        zh_html, en_html = (archive.read(page[1:]).decode() for page in (zh, en))
        assert '<html lang="zh-CN">' in zh_html and '<html lang="en-US">' in en_html
        assert '<script>' not in en_html and '&lt;script&gt;never execute' in en_html
        assert '<h2>Example</h2>' in en_html and '<pre>print(1 &lt; 2)</pre>' in en_html
        assert f'href="{en}" hreflang="en-US"' in zh_html and f'href="{zh}" hreflang="zh-CN"' in en_html
        assert all(b'PRIVATE_' not in archive.read(name) for name in archive.namelist())
        assert ET.fromstring(archive.read('zh/rss.xml')).findtext('channel/item/link').endswith(zh)
        ns = '{http://www.w3.org/2005/Atom}'
        atom = ET.fromstring(archive.read('en/atom.xml'))
        assert atom.findtext(ns + 'id') == 'https://notes.example.test/en/atom.xml'
        assert [entry.findtext(ns + 'id') for entry in atom.findall(ns + 'entry')] == ['https://notes.example.test' + en]

    snapshot = client.get('/internal/console/state').json()['data']
    snapshot['state']['contents'][1]['variants'][0]['body'] = 'English article changed after review'
    modified = client.put('/internal/console/state', json={'state': snapshot['state'], 'expected_revision': snapshot['revision']})
    assert modified.status_code == 200, modified.text
    stale = client.post(SITE + '/export', json={'origin': 'https://notes.example.test'})
    assert stale.status_code == 409 and 'engineering-trace' in stale.json()['detail']['message']
    withdrawn = _post(client, SITE + '/engineering-trace/withdraw', {'expected_version': 1, 'note': 'Withdraw fixture article'})
    assert withdrawn.status_code == 200, withdrawn.text
    empty = client.post(SITE + '/export', json={'origin': 'http://127.0.0.1:8788'})
    assert empty.status_code == 200, empty.text if empty.status_code != 200 else ''
    with ZipFile(BytesIO(empty.content)) as archive:
        assert not any('engineering-trace' in name for name in archive.namelist())
        for name in ('sitemap.xml', 'rss.xml', 'zh/atom.xml', 'en/index.html'):
            assert b'engineering-trace' not in archive.read(name)

    local = tmp_path / 'backup-source' / '.local'
    local.mkdir(parents=True)
    OperationsPolicyStore(local / 'operations-policy.json').update_stop(paused=True, reason='Fixture offline restore')
    shutil.copyfile(tmp_path / 'state.json', local / 'workflow-state.json')
    shutil.copyfile(tmp_path / 'owned-site.sqlite3', local / 'owned-site.sqlite3')
    backup, restored = tmp_path / 'backup', tmp_path / 'restored'
    create_offline_backup(local.parent, backup, offline=True)
    restore_offline_backup(backup, restored)
    assert OwnedSiteCatalog(restored / '.local' / 'owned-site.sqlite3').entries() == [withdrawn.json()['data']]


def test_site_export_rechecks_revoked_source_rights(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    source = _post(client, '/internal/content/sources', {
        'title': 'Synthetic public text source', 'author': 'Fixture author', 'language': 'en-US', 'topics': ['AI'],
        'source_url': 'https://example.org/source', 'excerpt': 'PRIVATE_SOURCE_EXCERPT', 'method': 'manual',
        'collection_basis': 'owned', 'collection_note': 'Fixture for source rights checks', 'terms_excerpt': 'Synthetic text rights',
    })
    assert source.status_code == 200, source.text
    snapshot = source.json()['data']['snapshot']
    prefix = '/internal/content/sources/snapshots/' + snapshot['id']
    assert _post(client, prefix + ':quarantine', {'expected_revision': 0, 'reason': 'Check provenance'}).status_code == 200
    assert _post(client, prefix + ':mark_usable', {'expected_revision': 1, 'reason': 'Verified provenance'}).status_code == 200
    declared = _post(client, prefix + '/rights', {'rights_holder': 'Fixture author', 'license_ref': 'https://example.org/license',
        'permitted_regions': ['GLOBAL'], 'permitted_locales': ['zh-CN', 'en-US'], 'permitted_media': ['text'], 'permitted_use': 'derivative'})
    assert declared.status_code == 200, declared.text
    rights = declared.json()['data']['rights_versions'][-1]['id']
    rights_path = prefix + '/rights/' + rights
    verified = _post(client, rights_path + ':verify', {'expected_version': 1, 'reason': 'Synthetic verified grant'})
    assert verified.status_code == 200, verified.text
    state = _drafts({'kind': 'operator_supplied_source', 'rights_status': 'verified_basis', 'excerpt': 'PRIVATE_SOURCE_EXCERPT',
                     'library': {'snapshot_id': snapshot['id'], 'snapshot_hash': snapshot['content_hash'], 'rights_version_id': rights}})
    assert client.put('/internal/console/state', json={'state': state}).status_code == 200
    approved = _post(client, SITE + '/licensed-note/approve', _approve())
    assert approved.status_code == 200, approved.text
    package = client.post(SITE + '/export', json={'origin': 'https://notes.example.test'})
    assert package.status_code == 200
    with ZipFile(BytesIO(package.content)) as archive:
        assert all(b'PRIVATE_SOURCE_EXCERPT' not in archive.read(name) for name in archive.namelist())
    revoked = _post(client, rights_path + ':revoke', {'expected_version': 1, 'reason': 'Synthetic source revoked'})
    assert revoked.status_code == 200, revoked.text
    rejected = client.post(SITE + '/export', json={'origin': 'https://notes.example.test'})
    assert rejected.status_code == 409 and 'licensed-note' in rejected.json()['detail']['message']
    assert client.get(SITE).json()['data']['articles'][0]['status'] == 'approved'
