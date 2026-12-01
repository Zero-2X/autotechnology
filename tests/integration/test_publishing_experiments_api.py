from datetime import datetime, timezone
import shutil
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from adapters.platform_browser import reservations
from apps.api import main as api
from modules.content_studio.publishing_experiments import ContentExperimentStore
from modules.operations.offline_backup import create_offline_backup, restore_offline_backup
from modules.operations.policy import OperationsPolicyStore


def test_paired_experiment_preregisters_then_freezes_verified_report(tmp_path, monkeypatch):
    state_path = tmp_path / 'state.json'
    monkeypatch.setattr(api, 'PROJECT_ROOT', tmp_path)
    monkeypatch.setattr(api, 'CONSOLE_STATE_PATH', state_path)
    now = datetime(2026, 11, 10, 9, tzinfo=timezone.utc)
    monkeypatch.setattr(api, 'ContentExperimentStore', lambda path: ContentExperimentStore(path, clock=lambda: now))
    monkeypatch.setattr(reservations, 'time', SimpleNamespace(time=lambda: now.timestamp()))
    def forbidden(*args, **kwargs):
        raise AssertionError('experiment routes must not start or query a browser')
    monkeypatch.setattr(api, 'launch_platform_session', forbidden)
    monkeypatch.setattr(api, 'read_browser_launch_status', forbidden)

    client = TestClient(api.create_app())
    endpoint = '/internal/content/publishing-experiments'
    state = {'accounts': [{'id': 'acct', 'platform': 'LinkedIn'}, {'id': 'other', 'platform': 'LinkedIn'}], 'contents': [],
             'tasks': [], 'inbox': [], 'settings': {'runMode': 'manual_export'}}
    for draft, opening, rest, account in [('a', 'Opening A', 'Same evidence', 'acct'), ('b', 'Opening B', 'Same evidence', 'acct'),
                                          ('wrong-body', 'Opening C', 'Different evidence', 'acct'), ('wrong-account', 'Opening D', 'Same evidence', 'other'),
                                          ('stop-a', 'Opening A', 'Other pair', 'acct'), ('stop-b', 'Opening B', 'Other pair', 'acct')]:
        state['contents'].append({'id': draft, 'title': 'Fixture', 'accountId': account, 'status': 'review',
            'variants': [{'platform': 'LinkedIn', 'title': 'Fixture', 'body': f'{opening}\n\n{rest}', 'hashtags': ['test']}]})
    saved = client.put('/internal/console/state', json={'state': state})
    assert saved.status_code == 200, saved.text
    assert client.get(endpoint).json()['data'] == {'experiments': []}
    assert not state_path.with_name('content-experiments.sqlite3').exists()

    command = {'title': 'Synthetic opening test', 'hypothesis': 'Opening B will be read more often', 'account_id': 'acct',
               'factor': 'opening', 'metric': 'views', 'source_column': 'Video views', 'report_start': '2026-11-10',
               'report_through': '2026-11-11', 'pairs': [{'a': 'a', 'b': 'b'}]}
    def post(path, body, key=None):
        return client.post(path, json=body, headers={'Idempotency-Key': key or uuid4().hex})

    for wrong in ('wrong-body', 'wrong-account'):
        assert post(endpoint, {**command, 'pairs': [{'a': 'a', 'b': wrong}]}).status_code == 400
    assert post(endpoint, {**command, 'report_start': '2026-11-09'}).status_code == 400
    registration_key = uuid4().hex
    created = post(endpoint, command, registration_key)
    assert created.status_code == 200, created.text
    plan = created.json()['data']
    detail = endpoint + '/' + plan['id']
    assert post(endpoint, command, registration_key).json()['data'] == plan
    assert post(endpoint, {**command, 'hypothesis': 'Changed'}, registration_key).status_code == 409
    assert post(endpoint, command).status_code == 409
    assert client.get(detail, headers={'X-Org-Id': str(uuid4())}).status_code == 403
    first_result = client.get(detail).json()['data']['result']
    finish = {'expected_version': 1, 'note': 'One pair, descriptive result only', 'evidence_hash': first_result['evidence_hash']}
    assert post(detail + '/conclude', finish).status_code == 409

    second = post(endpoint, {**command, 'pairs': [{'a': 'stop-a', 'b': 'stop-b'}]}).json()['data']
    second_path = endpoint + '/' + second['id']
    snapshot = client.get('/internal/console/state').json()['data']
    stopped_draft = next(row for row in snapshot['state']['contents'] if row['id'] == 'stop-b')
    stopped_draft['variants'][0]['body'] = 'Changed opening\n\nOther pair'
    updated = client.put('/internal/console/state', json={'state': snapshot['state'], 'expected_revision': snapshot['revision']})
    assert updated.status_code == 200, updated.text
    assert client.get(second_path).json()['data']['result']['pairs'][0]['b']['status'] == 'draft_changed'
    stop_key = uuid4().hex
    stopped = post(second_path + '/stop', {'expected_version': 1, 'note': 'Editorial revision changed'}, stop_key).json()['data']
    assert stopped['status'] == 'stopped' and stopped['result'] is None
    assert post(second_path + '/stop', {'expected_version': 1, 'note': 'Editorial revision changed'}, stop_key).json()['data'] == stopped

    ledger = reservations.BrowserPublishReservations(tmp_path / 'browser-publish-reservations.sqlite3')
    now = datetime(2026, 11, 10, 10, tzinfo=timezone.utc)
    for draft in ('a', 'b'):
        key = (draft, 'LinkedIn', 'acct')
        _, claim = ledger.reserve(key)
        ledger.attach_job(key, 'job-' + draft, claim['attempt_id'])
        ledger.confirm_published('job-' + draft, external_id='post-' + draft, note='Verified fixture', actor_id='operator')

    now = datetime(2026, 11, 12, 13, tzinfo=timezone.utc)
    def import_effect(when, values, column='Video views', start='2026-11-10'):
        response = post('/internal/content/performance:import', {'csv_text': f'Post,{column}\n{values}\n', 'evidence_note': 'Fixture report',
            'export': {'platform': 'LinkedIn', 'account_id': 'acct', 'observed_at': when,
                       'columns': {'post_id': 'Post', 'views': column}, 'report_window': {
                           'kind': 'date_range', 'start': start, 'end': '2026-11-11'}}})
        assert response.status_code == 200, response.text

    import_effect('2026-11-11T23:59:59Z', 'post-a,999\npost-b,999')
    import_effect('2026-11-12T00:00:00Z', 'post-a,300', column='Another metric')
    import_effect('2026-11-12T00:01:00Z', 'post-b,400', start='2026-11-11')
    assert client.get(detail).json()['data']['result']['complete_pairs'] == 0
    import_effect('2026-11-12T00:02:00Z', 'post-a,0\npost-b,12')
    import_effect('2026-11-13T00:00:00Z', 'post-b,999')
    result = client.get(detail).json()['data']['result']
    assert result['ready'] and result['median_difference'] == 12
    assert result['pairs'][0]['a']['value'] == 0
    assert post(detail + '/conclude', finish).status_code == 409
    finish['evidence_hash'] = result['evidence_hash']
    final_key = uuid4().hex
    closed = post(detail + '/conclude', finish, final_key)
    assert closed.status_code == 200, closed.text
    frozen = closed.json()['data']
    assert frozen['status'] == 'concluded' and frozen['result'] == result
    assert post(detail + '/conclude', finish, final_key).json()['data'] == frozen
    assert post(detail + '/stop', {'expected_version': 1, 'note': finish['note']}).status_code == 409
    now = datetime(2026, 11, 14, tzinfo=timezone.utc)
    restarted = TestClient(api.create_app())
    assert restarted.get(detail).json()['data'] == frozen

    source = tmp_path / 'source'
    local = source / '.local'
    local.mkdir(parents=True)
    OperationsPolicyStore(local / 'operations-policy.json').update_stop(paused=True, reason='Fixture offline restore')
    shutil.copyfile(state_path, local / 'workflow-state.json')
    name = 'content-experiments.sqlite3'
    shutil.copyfile(tmp_path / name, local / name)
    backup, restored = tmp_path / 'backup', tmp_path / 'restored'
    create_offline_backup(source, backup, offline=True)
    restore_offline_backup(backup, restored)
    assert ContentExperimentStore(restored / '.local' / name).get(plan['id']) == frozen
    assert ContentExperimentStore(restored / '.local' / name).get(second['id']) == stopped
