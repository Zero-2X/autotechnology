from datetime import datetime, timedelta, timezone
import json
import sqlite3
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from adapters.platform_browser.reservations import BrowserPublishReservations
from apps.api.console_auth import install_console_auth
from apps.api.expansion import install_expansion
from modules.content_studio.performance import LocalPerformanceStore, performance_targets
from modules.iam.infrastructure.console_auth import ConsoleAuthStore
from modules.operations import OperationsPolicyStore, PilotRunStore
from modules.operations.offline_backup import create_offline_backup, restore_offline_backup


ORIGIN = 'http://127.0.0.1:18766'
PASSWORD = 'Expansion fixture password only'
PLAN = {'next_accounts': 2, 'next_platforms': 1, 'min_publish_pct': 100, 'min_translation_pct': 90,
        'max_support_error_pct': 5, 'currency': 'CNY', 'max_cost_minor': 10000, 'max_review_minutes': 300}
WEEK = {'replaces': None, 'evidence_ref': 'Synthetic weekly review', 'major_warning': False,
        'translation_checked': 10, 'translation_passed': 10, 'support_checked': 10, 'support_errors': 0,
        'cost_minor': 500, 'review_minutes': 45, 'review_completed': True}


def _command(body):
    return {'command_id': str(uuid4()), **body}


@pytest.fixture
def trial(tmp_path):
    root = tmp_path / 'workspace'
    local = root / '.local'
    local.mkdir(parents=True)
    auth = ConsoleAuthStore(local / 'console-auth.sqlite3')
    auth.create_user('owner', PASSWORD, ['owner'])
    users = {role: auth.create_user(role, PASSWORD, [role]) for role in ('operator', 'reviewer', 'viewer')}
    app = FastAPI()
    app.state.operations_policy = OperationsPolicyStore(local / 'operations-policy.json')
    app.state.pilot_runs = PilotRunStore(local / 'pilot-runs.json')
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=28, minutes=5)
    end = start + timedelta(days=28)
    clock = [start - timedelta(days=1)]
    items = [{'title': f'Week {index+1}', 'content_id': f'content-{index}', 'account_key': 'fixture-x',
              'scheduled_at': (start + timedelta(days=7*index+1)).isoformat(), 'status': 'published'} for index in range(4)]
    run = app.state.pilot_runs.create({'name': 'Synthetic trial', 'owner': 'operator', 'backup': 'reviewer',
                                     'account_keys': ['fixture-x'], 'start_at': start.isoformat(), 'end_at': end.isoformat(),
                                     'stop_conditions': ['Platform warning'], 'items': items})
    prefix = f"/internal/operations/pilot-runs/{run['id']}/expansion"
    state = {'accounts': [{'id': 'fixture-x', 'platform': 'X'}], 'contents': [{'id': item['content_id']} for item in items],
             'tasks': [], 'inbox': [], 'settings': {}}
    (local / 'workflow-state.json').write_text(json.dumps({'state': state}), encoding='utf-8')
    store = BrowserPublishReservations(local / 'browser-publish-reservations.sqlite3')

    def publications():
        return state, store.list_records(read_only=True)

    install_console_auth(app, store=auth, runtime={'authentication_required': True, 'web_origin': ORIGIN})
    install_expansion(app, local / 'workflow-state.json', publications, respond=lambda data: {'data': data}, clock=lambda: clock[0])

    def client(role):
        session = TestClient(app)
        result = session.post('/internal/auth/login', json={'username': role, 'password': PASSWORD}, headers={'Origin': ORIGIN})
        assert result.status_code == 200
        session.headers.update({'Origin': ORIGIN, 'X-CSRF-Token': result.json()['data']['csrf_token']})
        return session

    def fill_publications():
        for index, item in enumerate(items):
            key, job = (item['content_id'], 'X', 'fixture-x'), f'job-{index}'
            assert store.reserve(key)[0]
            store.attach_job(key, job)
            store.record_status(job, {'status': 'publish_submitted', 'requires_requery': True})
            store.confirm_published(job, external_id=f'post-{index}', note='Synthetic confirmed work', actor_id=users['operator']['id'])
            with sqlite3.connect(store.path) as db:
                db.execute('UPDATE browser_publish_reservations SET claimed_at=? WHERE job_id=?',
                           (datetime.fromisoformat(item['scheduled_at']).timestamp(), job))
        clock[0] = datetime.now(timezone.utc) + timedelta(minutes=1)
        targets = performance_targets(state, browser_receipts=store.list_records(read_only=True))
        assert len(targets) == 4
        rows = 'ID,Views\n' + ''.join(f'post-{i},100\n' for i in range(4))
        LocalPerformanceStore(local / 'content-performance.sqlite3').import_csv(
            rows, targets, actor_id=users['operator']['id'], evidence_note='Synthetic exported rows',
            export={'platform': 'X', 'account_id': 'fixture-x', 'observed_at': clock[0].isoformat(),
                    'columns': {'post_id': 'ID', 'views': 'Views'}, 'report_window': {'kind': 'lifetime'}})
        app.state.operations_policy.observe_health('fixture-x', 'healthy', source='operator', actor_id=users['operator']['id'])

    return app, root, run, prefix, clock, client, fill_publications, store


def test_expansion_gates_and_decisions_use_current_evidence(trial, tmp_path):
    app, root, run, path, clock, client, fill, receipts = trial
    operator, reviewer, viewer = (client(role) for role in ('operator', 'reviewer', 'viewer'))
    local = root / '.local'
    assert TestClient(app).get(path).status_code == 401
    assert viewer.get(path).json()['data']['assessment']['recommendation'] == 'hold'
    assert not (local / 'expansion-reviews.sqlite3').exists()
    assert reviewer.post(path + '/plan', json=_command(PLAN)).status_code == 403
    assert operator.post(path + '/plan', json=_command({**PLAN, 'next_platforms': 2})).status_code == 422
    plan = _command(PLAN)
    reply = operator.post(path + '/plan', json=plan)
    assert reply.status_code == 200, reply.text
    assert operator.post(path + '/plan', json=plan).json()['data'] == reply.json()['data']
    assert operator.post(path + '/plan', json=_command(PLAN)).status_code == 409
    assert operator.post(path + '/weeks/1', json=_command(WEEK)).status_code == 409

    app.state.pilot_runs.transition(run['id'], 'running')
    app.state.pilot_runs.transition(run['id'], 'completed')
    fill()
    hold = reviewer.get(path).json()['data']['assessment']
    assert hold['recommendation'] == 'hold' and hold['summary']['verified'] == 4
    stale = _command({'expected_fingerprint': hold['fingerprint'], 'decision': 'go', 'reason': 'Fixture',
                      'follow_up': 'Record next small cohort', 'controls_ref': 'controls-1', 'drill_ref': 'drill-1',
                      'controls_passed': True, 'drills_passed': True})
    assert reviewer.post(path + '/decisions', json=stale).status_code == 409
    for number in range(1, 5):
        response = operator.post(f'{path}/weeks/{number}', json=_command(WEEK))
        assert response.status_code == 200, response.text
    ready = reviewer.get(path).json()['data']['assessment']
    assert ready['recommendation'] == 'ready', ready['blocking']
    assert ready['summary']['verified'] == 4 and all(len(week['reported']) == 1 for week in ready['evidence'])
    assert reviewer.post(path + '/decisions', json=stale).status_code == 409
    decision = {**stale, 'expected_fingerprint': ready['fingerprint']}
    assert operator.post(path + '/decisions', json=decision).status_code == 403
    assert reviewer.post(path + '/decisions', json={**decision, 'drill_ref': None}).status_code == 409
    assert reviewer.post(path + '/decisions', json={**decision, 'controls_passed': False}).status_code == 409
    assert reviewer.post(path + '/decisions', json=decision, headers={'X-CSRF-Token': ''}).status_code == 403
    policy = (local / 'operations-policy.json').read_bytes()
    publication = receipts.path.read_bytes()
    result = reviewer.post(path + '/decisions', json=decision)
    assert result.status_code == 200, result.text
    assert reviewer.post(path + '/decisions', json=decision).json()['data'] == result.json()['data']
    assert reviewer.post(path + '/decisions', json={**decision, 'command_id': str(uuid4())}).status_code == 409
    assert (local / 'operations-policy.json').read_bytes() == policy and receipts.path.read_bytes() == publication

    pending_key = ('outside-schedule', 'X', 'fixture-x')
    receipts.reserve(pending_key)
    assert reviewer.get(path).json()['data']['assessment']['recommendation'] == 'pause'
    app.state.operations_policy.update_stop(paused=True, reason='Synthetic recovery')
    backup = tmp_path / 'backup'
    create_offline_backup(root, backup, offline=True)
    restored = tmp_path / 'restored'
    restore_offline_backup(backup, restored)
    saved = PilotRunStore(restored / '.local/pilot-runs.json').get(run['id'])
    assert saved['status'] == 'completed'
    with sqlite3.connect(restored / '.local/expansion-reviews.sqlite3') as db:
        assert json.loads(db.execute("SELECT payload FROM expansion_events WHERE kind='decision'").fetchone()[0])['command']['decision'] == 'go'
    assert not (restored / '.local/console-auth.sqlite3').exists()


def test_warning_and_metric_changes_cannot_be_approved(trial):
    app, _, run, path, clock, client, fill, _ = trial
    operator, reviewer = (client(role) for role in ('operator', 'reviewer'))
    assert operator.post(path + '/plan', json=_command(PLAN)).status_code == 200
    app.state.pilot_runs.transition(run['id'], 'running')
    app.state.pilot_runs.transition(run['id'], 'completed')
    fill()
    for number in range(1, 5):
        body = {**WEEK, 'major_warning': number == 2, 'cost_minor': 10000}
        assert operator.post(f'{path}/weeks/{number}', json=_command(body)).status_code == 200
    result = reviewer.get(path).json()['data']['assessment']
    assert result['recommendation'] == 'pause'
    assert any('成本' in message for message in result['blocking'])
    assert operator.post(path + '/weeks/2', json=_command(WEEK)).status_code == 409
    second = result['weekly_reviews'][1]['id']
    assert operator.post(path + '/weeks/2', json=_command({**WEEK, 'replaces': second})).status_code == 200
    latest = reviewer.get(path).json()['data']['assessment']
    assert latest['recommendation'] == 'pause' and latest['warning_events'][0]['event_id'] == second
    pause = _command({'expected_fingerprint': latest['fingerprint'], 'decision': 'pause',
                      'reason': '出现平台警告且成本超出预算', 'follow_up': '复核警告与生成成本'})
    assert reviewer.post(path + '/decisions', json=pause).status_code == 200
