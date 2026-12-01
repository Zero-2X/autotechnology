from copy import deepcopy
from datetime import datetime, timezone

import pytest

from modules.iam.domain.console_permissions import ConsolePermissionError, authorize_snapshot, require_route


def user(role):
    return {'id': 'server-actor', 'username': 'fixture', 'roles': [role], 'permissions': ['identity:create']}


def draft():
    return {'contents': [{'id': 'content', 'title': 'original', 'body': 'text', 'status': 'review', 'variants': [{'platform': 'X', 'body': 'text'}]}]}


def approval():
    return {'reviewedAt': 'forged', 'reviewedBy': 'forged', 'facts_checked': True, 'style_checked': True, 'rights_checked': True, 'media_checked': True, 'platforms': ['X']}


@pytest.mark.parametrize('role', ['editor', 'reviewer', 'viewer'])
@pytest.mark.parametrize('path', ['/internal/platforms/X/browser:open', '/internal/xhs/accounts/acct/browser:open', '/internal/content/queue', '/internal/content/queue:tick', '/internal/platforms/X/publish', '/internal/support/douyin/comments:check', '/internal/operations/emergency-stop', '/internal/role-bindings', '/internal/new-unknown-operation', '/internal/content/studio:unknown-admin', '/internal/support/unknown-admin'])
def test_lower_roles_cannot_mutate_operational_routes_or_forge_permissions(role, path):
    with pytest.raises(ConsolePermissionError):
        require_route(user(role), 'POST', path)


def test_editor_reviewer_operator_and_viewer_route_boundaries():
    require_route(user('editor'), 'POST', '/internal/content/studio:generate')
    require_route(user('editor'), 'POST', '/internal/content/studio:fact-review')
    require_route(user('editor'), 'POST', '/internal/content/studio:contributions')
    require_route(user('viewer'), 'GET', '/internal/content/studio/contributions')
    with pytest.raises(ConsolePermissionError):
        require_route(user('viewer'), 'POST', '/internal/content/studio:contributions')
    with pytest.raises(ConsolePermissionError):
        require_route(user('viewer'), 'POST', '/internal/content/studio:fact-review')
    require_route(user('reviewer'), 'PUT', '/internal/console/state')
    require_route(user('operator'), 'POST', '/internal/platforms/X/browser:open')
    require_route(user('viewer'), 'GET', '/internal/console/state')
    require_route(user('owner'), 'POST', '/internal/new-unknown-operation')
    with pytest.raises(ConsolePermissionError):
        require_route(user('viewer'), 'PUT', '/internal/console/state')


def test_impact_tracking_requires_review_for_mutations_and_read_for_queries():
    require_route(user('viewer'), 'GET', '/internal/content/impact-tracking/cases')
    require_route(user('viewer'), 'GET', '/internal/content/impact-tracking/cases/case-1')
    for path in (
        '/internal/content/impact-tracking/cases',
        '/internal/content/impact-tracking/cases/case-1:scan',
        '/internal/content/impact-tracking/cases/case-1:link',
        '/internal/content/impact-tracking/cases/case-1/items/delivery:123456789012345678901234:resolve',
    ):
        require_route(user('reviewer'), 'POST', path)
        with pytest.raises(ConsolePermissionError):
            require_route(user('editor'), 'POST', path)
        with pytest.raises(ConsolePermissionError):
            require_route(user('viewer'), 'POST', path)
    with pytest.raises(ConsolePermissionError):
        require_route(user('operator'), 'PUT', '/internal/operations/policy')


def test_draft_revision_history_is_read_only_and_server_metadata_does_not_count_as_editorial():
    require_route(user('viewer'), 'GET', '/internal/content/drafts/draft-1/revisions')
    with pytest.raises(ConsolePermissionError):
        require_route(user('viewer'), 'POST', '/internal/content/drafts/draft-1/revisions')
    before = {'contents': [{'id': 'draft-1', 'title': 'Title', 'editorialRevision': {'revisionNo': 1, 'snapshotHash': 'server'}}]}
    after = {'contents': [{'id': 'draft-1', 'title': 'Title', 'editorialRevision': {'revisionNo': 100, 'snapshotHash': 'forged'}}]}
    assert authorize_snapshot(before, after, user('editor'))['contents'][0]['editorialRevision']['revisionNo'] == 100


def test_experiment_workspace_permissions_separate_editing_and_execution():
    workspace = '/internal/content/studio/experiments/00000000-0000-4000-8000-000000000001'
    require_route(user('editor'), 'POST', '/internal/content/studio:experiments')
    require_route(user('viewer'), 'GET', '/internal/content/studio/experiments')
    require_route(user('viewer'), 'GET', workspace + '/versions/1')
    require_route(user('operator'), 'POST', workspace + ':run')
    with pytest.raises(ConsolePermissionError):
        require_route(user('editor'), 'POST', workspace + ':run')
    with pytest.raises(ConsolePermissionError):
        require_route(user('viewer'), 'POST', '/internal/content/studio:experiments')


def test_editorial_columns_series_and_episode_slots_use_content_permissions():
    reads = ['/internal/content/studio/editorial']
    writes = [
        '/internal/content/studio/editorial/columns',
        '/internal/content/studio/editorial/columns/00000000-0000-4000-8000-000000000101',
        '/internal/content/studio/editorial/series',
        '/internal/content/studio/editorial/series/00000000-0000-4000-8000-000000000102',
        '/internal/content/studio/editorial/series/00000000-0000-4000-8000-000000000102/episodes',
        '/internal/content/studio/editorial/series/00000000-0000-4000-8000-000000000102/episodes/1/en-US:remove',
    ]
    for path in reads:
        require_route(user('viewer'), 'GET', path)
    for path in writes:
        require_route(user('editor'), 'POST', path)
        with pytest.raises(ConsolePermissionError):
            require_route(user('viewer'), 'POST', path)


def test_public_source_collection_roles_separate_registration_review_and_run():
    subscriptions='/internal/content/source-collections/subscriptions'
    require_route(user('editor'),'POST',subscriptions)
    require_route(user('editor'),'PUT',subscriptions+'/sub-1')
    require_route(user('editor'),'POST',subscriptions+'/sub-1:pause')
    require_route(user('reviewer'),'POST',subscriptions+'/sub-1:enable')
    require_route(user('operator'),'POST',subscriptions+'/sub-1:run')
    require_route(user('viewer'),'GET',subscriptions)
    for role,path in [('editor',subscriptions+'/sub-1:enable'),('reviewer',subscriptions+'/sub-1:run'),
                      ('viewer',subscriptions),('editor',subscriptions+'/sub-1:run')]:
        with pytest.raises(ConsolePermissionError):require_route(user(role),'POST',path)


def test_topic_pool_roles_separate_read_and_editorial_changes():
    require_route(user('viewer'), 'GET', '/internal/topic-pool/families')
    require_route(user('viewer'), 'GET', '/internal/topic-pool/source-options')
    require_route(user('editor'), 'POST', '/internal/topic-pool/families')
    require_route(user('editor'), 'PUT', '/internal/topic-pool/families/00000000-0000-4000-8000-000000000001')
    require_route(user('editor'), 'POST', '/internal/topic-pool/families/00000000-0000-4000-8000-000000000001/candidates')
    require_route(user('editor'), 'PUT', '/internal/topic-pool/candidates/00000000-0000-4000-8000-000000000002')
    require_route(user('editor'), 'POST', '/internal/topic-pool/candidates/00000000-0000-4000-8000-000000000002:archive')
    for role, method, path in (
        ('viewer', 'POST', '/internal/topic-pool/families'),
        ('reviewer', 'POST', '/internal/topic-pool/families'),
        ('reviewer', 'PUT', '/internal/topic-pool/candidates/00000000-0000-4000-8000-000000000002'),
    ):
        with pytest.raises(ConsolePermissionError):
            require_route(user(role), method, path)


def test_topic_evaluation_scoring_and_shortlist_role_boundaries():
    require_route(user('viewer'), 'GET', '/internal/topic-opportunities')
    require_route(user('viewer'), 'GET', '/internal/topic-opportunities/scoring-config')
    require_route(user('editor'), 'POST', '/internal/topic-opportunities:score-family')
    require_route(user('reviewer'), 'POST', '/internal/topic-opportunities/00000000-0000-4000-8000-000000000003:shortlist')
    require_route(user('editor'), 'POST', '/internal/topic-opportunities/00000000-0000-4000-8000-000000000003:defer')
    for role, path in (
        ('viewer', '/internal/topic-opportunities:score-family'),
        ('reviewer', '/internal/topic-opportunities:score-family'),
        ('editor', '/internal/topic-opportunities/00000000-0000-4000-8000-000000000003:shortlist'),
        ('operator', '/internal/topic-opportunities/00000000-0000-4000-8000-000000000003:shortlist'),
    ):
        with pytest.raises(ConsolePermissionError):
            require_route(user(role), 'POST', path)


def test_terminology_reads_are_available_to_readers_and_writes_require_reviewers():
    require_route(user('viewer'), 'GET', '/internal/terminology/glossaries')
    require_route(user('viewer'), 'POST', '/internal/terminology/memory:suggest')
    require_route(user('viewer'), 'POST', '/internal/terminology/check')
    require_route(user('reviewer'), 'POST', '/internal/terminology/glossaries')
    require_route(user('reviewer'), 'POST', '/internal/terminology/memory')
    for role, path in (
        ('editor', '/internal/terminology/glossaries'),
        ('editor', '/internal/terminology/memory'),
        ('viewer', '/internal/terminology/glossaries'),
        ('viewer', '/internal/terminology/memory'),
    ):
        with pytest.raises(ConsolePermissionError):
            require_route(user(role), 'POST', path)


def test_editor_cannot_attach_approval_or_publishing_facts():
    before = draft()
    for changes in ({'approval': approval(), 'status': 'ready'}, {'deliveries': {'X': {'status': 'verified'}}}, {'status': 'published'}, {'platformPostId': 'post'}):
        after = deepcopy(before)
        after['contents'][0].update(changes)
        with pytest.raises(ConsolePermissionError):
            authorize_snapshot(before, after, user('editor'))


def test_server_binds_actual_reviewer_and_does_not_mutate_request():
    before, after = draft(), draft()
    after['contents'][0].update(approval=approval(), status='ready')
    stamp = datetime(2026, 11, 2, tzinfo=timezone.utc)
    saved = authorize_snapshot(before, after, user('reviewer'), now=stamp)
    assert saved['contents'][0]['approval']['reviewedBy'] == 'server-actor'
    assert saved['contents'][0]['approval']['reviewedAt'] == stamp.isoformat()
    assert after['contents'][0]['approval']['reviewedBy'] == 'forged'


def test_reviewer_cannot_change_body_or_smuggle_settings_with_approval():
    before, after = draft(), draft()
    after['contents'][0].update(approval=approval(), status='ready', body='replacement')
    with pytest.raises(ConsolePermissionError):
        authorize_snapshot(before, after, user('reviewer'))
    after = deepcopy(before)
    after['settings'] = {'supportKnowledge': {'acct': 'unreviewed replacement'}}
    with pytest.raises(ConsolePermissionError):
        authorize_snapshot(before, after, user('reviewer'))
    after = deepcopy(before)
    after['operations_policy'] = {'allow_browser_submit': True}
    with pytest.raises(ConsolePermissionError):
        authorize_snapshot(before, after, user('reviewer'))


def test_editing_approved_content_invalidates_approval():
    before = draft()
    before['contents'][0].update(approval=approval(), status='ready')
    after = deepcopy(before)
    after['contents'][0]['body'] = 'edited'
    saved = authorize_snapshot(before, after, user('editor'))
    assert saved['contents'][0]['status'] == 'review'
    assert 'approval' not in saved['contents'][0]


def test_review_dialog_can_record_rights_basis_but_not_change_quality_scores():
    before = draft()
    before['contents'][0].update(sourceRecord={'kind': 'operator_supplied_source', 'rights_status': 'pending'}, quality={'editorial_score': 92, 'risk_flags': ['source_rights_review']})
    after = deepcopy(before)
    row = after['contents'][0]
    row.update(approval=approval(), status='ready')
    row['sourceRecord'].update(rights_basis='permission fixture', rights_status='verified_basis')
    row['quality'].update(source_rights_ready=True, risk_flags=[])
    assert authorize_snapshot(before, after, user('reviewer'))['contents'][0]['approval']
    row['quality']['editorial_score'] = 100
    with pytest.raises(ConsolePermissionError):
        authorize_snapshot(before, after, user('reviewer'))


def test_cached_health_changes_do_not_grant_account_management():
    before = {'accounts': [{'id': 'acct', 'platform': 'X', 'health': 'unknown'}], **draft()}
    after = deepcopy(before)
    after['accounts'][0]['health'] = 'connected'
    authorize_snapshot(before, after, user('reviewer'))
    after['accounts'][0]['platform'] = 'YouTube'
    with pytest.raises(ConsolePermissionError):
        authorize_snapshot(before, after, user('editor'))


def test_duplicates_and_deleting_submission_facts_fail():
    before = draft()
    after = {'contents': before['contents'] * 2}
    with pytest.raises(ConsolePermissionError):
        authorize_snapshot(before, after, user('owner'))
    before['contents'][0]['deliveries'] = {'X': {'status': 'outcome_unknown'}}
    with pytest.raises(ConsolePermissionError):
        authorize_snapshot(before, {'contents': []}, user('owner'))
