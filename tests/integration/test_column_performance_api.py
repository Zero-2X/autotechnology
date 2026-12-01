import json
import sqlite3
from uuid import uuid4

from fastapi.testclient import TestClient

from adapters.platform_browser.reservations import BrowserPublishReservations
from apps.api import main as api
from modules.content_studio.series import EditorialSeriesService


def test_column_comparison_uses_verified_account_scope_and_catalog(tmp_path, monkeypatch):
    root = tmp_path / '.local'
    root.mkdir()
    state_path = root / 'workflow-state.json'
    monkeypatch.setattr(api, 'PROJECT_ROOT', tmp_path)
    monkeypatch.setattr(api, 'CONSOLE_STATE_PATH', state_path)
    workspace = {'accounts': [{'id': name, 'platform': 'X'} for name in ('a', 'b')], 'contents': []}
    for content, account in (('one', 'a'), ('three', 'a'), ('unassigned', 'a'), ('other', 'b'), ('old-binding', 'a')):
        workspace['contents'].append({'id': content, 'pillar': 'Not authoritative', 'deliveries': {
            'X': {'status': 'verified', 'accountId': account, 'externalId': 'post-' + content}}})
    workspace['contents'].append({'id': 'two', 'title': 'Verified before sync'})
    state_path.write_text(json.dumps({'state': workspace}), encoding='utf-8')
    receipt_path = root / 'browser-publish-reservations.sqlite3'
    store = BrowserPublishReservations(receipt_path)
    key = ('two', 'X', 'a')
    _, claim = store.reserve(key)
    store.attach_job(key, 'browser-task', claim['attempt_id'])
    store.confirm_published('browser-task', external_id='post-two', note='Verified fixture', actor_id='test')

    connection = sqlite3.connect(':memory:', check_same_thread=False)
    try:
        client = TestClient(api.create_app(editorial_series_service=EditorialSeriesService(connection=connection)))
        headers = {'X-Org-Id': str(api.LOCAL_ORG_ID), 'X-Actor-Id': str(uuid4())}

        def editorial(path, command):
            response = client.post('/internal/content/studio/editorial/' + path, json=command,
                                   headers={**headers, 'Idempotency-Key': uuid4().hex})
            assert response.status_code in (200, 201), response.text
            return response.json()['data']

        for label, drafts in (('Column A', [('one', 'zh-CN'), ('one', 'en-US'), ('three', 'zh-CN'), ('old-binding', 'zh-CN')]),
                              ('Column B', [('two', 'zh-CN'), ('three', 'en-US'), ('other', 'zh-CN')])):
            column = editorial('columns', {'name': label, 'description': ''})
            series = editorial('series', {'column_id': column['id'], 'title': label + ' series', 'description': '',
                                          'audience': '', 'planned_episodes': 4, 'target_locales': ['zh-CN', 'en-US']})
            for episode, (draft, locale) in enumerate(drafts, 1):
                editorial(f'series/{series["id"]}/episodes', {'episode_no': episode, 'locale': locale, 'draft_id': draft,
                         'draft_title': draft, 'expected_revision': 0})
            if label == 'Column A':
                editorial(f'columns/{column["id"]}', {'name': label, 'description': '', 'status': 'archived',
                                                      'expected_revision': column['revision']})

        import_path = '/internal/content/performance:import'
        query_path = '/internal/content/studio/editorial/performance'
        params = {'account_id': 'a', 'from_date': '2026-11-08', 'through_date': '2026-11-10'}
        db_path = root / 'content-performance.sqlite3'
        initial = client.get(query_path, params=params)
        assert initial.status_code == 200 and initial.json()['data']['cohorts'] == []
        assert not db_path.exists()

        def observe(account, when, lines, window, metric_column='Views'):
            command = {'csv_text': f'Post,{metric_column},Likes\n{lines}\n', 'evidence_note': 'Fixture report', 'export': {
                'platform': 'X', 'account_id': account, 'observed_at': when, 'report_window': window,
                'columns': {'post_id': 'Post', 'views': metric_column, 'likes': 'Likes'},
            }}
            response = client.post(import_path, json=command)
            assert response.status_code == 200, response.text

        dates = {'kind': 'date_range', 'start': '2026-11-01', 'end': '2026-11-07'}
        observe('a', '2026-11-08T00:00:00Z', 'post-one,10,0\npost-two,8,0\npost-three,999,0\npost-unassigned,999,0\npost-old-binding,777,0', dates)
        observe('a', '2026-11-10T23:59:59Z', 'post-one,,1\npost-two,0,1', dates)
        observe('a', '2026-11-11T00:00:00Z', 'post-one,900,0', dates)
        observe('a', '2026-11-09T01:00:00Z', 'post-one,50,0', {'kind': 'lifetime'})
        observe('a', '2026-11-09T01:01:00Z', 'post-one,17,0', dates, 'Another views field')
        observe('a', '2026-11-09T01:02:00Z', 'post-one,12,0', {**dates, 'end': '2026-11-06'})
        observe('b', '2026-11-10T12:00:00Z', 'post-other,7777,0', dates)
        old = client.post('/internal/content/performance', json={'content_id': 'one', 'account_id': 'a', 'platform': 'X',
            'post_id': 'post-one', 'observed_at': '2026-11-09T03:00:00Z', 'metrics': {'views': 888}})
        assert old.status_code == 200, old.text
        workspace['contents'][4]['deliveries']['X']['externalId'] = 'post-replaced'
        state_path.write_text(json.dumps({'state': workspace}), encoding='utf-8')
        before = [path.read_bytes() for path in (state_path, receipt_path, db_path)]

        report = client.get(query_path, params=params).json()['data']
        assert report['excluded'] == {'unassigned_posts': 1, 'ambiguous_posts': 1, 'missing_scope_posts': 1, 'unmatched_observations': 1}
        assert len(report['cohorts']) == 4
        assert {row['name']: row['verified_posts'] for row in report['columns']} == {'Column A': 2, 'Column B': 1}
        assert next(row for row in report['columns'] if row['name'] == 'Column A')['status'] == 'archived'
        names = {row['id']: row['name'] for row in report['columns']}
        group = next(row for row in report['cohorts'] if row['kind'] == 'date_range' and row['end'] == dates['end'] and row['source_column'] == 'Views')
        assert group['last_observed_at'] == '2026-11-10T23:59:59+00:00'
        assert {names[id_]: row for id_, row in group['columns'].items()} == {
            'Column A': {'observed_posts': 1, 'metric_posts': 0, 'median': None, 'total': None},
            'Column B': {'observed_posts': 1, 'metric_posts': 1, 'median': 0, 'total': 0},
        }
        assert client.get(query_path, params=params, headers={'X-Org-Id': str(uuid4())}).status_code == 403
        assert client.get(query_path, params={**params, 'account_id': 'missing'}).status_code == 404
        assert client.get(query_path, params={**params, 'metric': 'unknown'}).status_code == 400
        assert client.get(query_path, params={**params, 'from_date': '2025-11-01'}).status_code == 400
        assert [path.read_bytes() for path in (state_path, receipt_path, db_path)] == before
    finally:
        connection.close()
