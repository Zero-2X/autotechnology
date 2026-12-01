from uuid import uuid4

import pytest

from apps.workspace_services import create_source_library as ContentSourceLibrary
from modules.topic.evaluation import TopicEvaluationError, TopicEvaluationService
from modules.topic.opportunity import TopicOpportunityError, TopicOpportunityService
from modules.topic.pool import TopicPoolError, TopicPoolService
from modules.topic.signal import TopicSignalImportService


ACTOR = '00000000-0000-4000-8000-000000000071'
REVIEWER = '00000000-0000-4000-8000-000000000072'
SCORES = {'demand': 80, 'relevance': 90, 'evidence_availability': 70,
          'differentiation': 60, 'timeliness': 50, 'cost': 20, 'risk': 10}


def candidate_fixture(tmp_path, *, verified=True, token='evaluation'):
    library = ContentSourceLibrary(tmp_path / f'{token}-sources.sqlite3')
    source = library.capture({
        'title': '合成缓存一致性来源', 'language': 'zh-CN',
        'excerpt': 'Synthetic source excerpt that must remain in C01.',
        'terms_excerpt': 'Synthetic terms excerpt for rights verification.',
        'source_url': 'https://fixture.test/cache', 'collection_basis': 'owned',
        'collection_note': 'Synthetic isolated fixture.',
    }, actor_id=ACTOR, idempotency_key=f'{token}-capture')
    library.transition(source['snapshot']['id'], action='quarantine', expected_revision=0,
        reason='Synthetic review', actor_id=REVIEWER, idempotency_key=f'{token}-quarantine')
    library.transition(source['snapshot']['id'], action='mark_usable', expected_revision=1,
        reason='Synthetic review complete', actor_id=REVIEWER, idempotency_key=f'{token}-usable')
    rights = library.declare_rights(source['snapshot']['id'], {
        'rights_holder': 'Synthetic author', 'license_ref': 'https://fixture.test/license',
        'permitted_regions': ['GLOBAL'], 'permitted_locales': ['zh-CN', 'en-US'],
        'permitted_media': ['text'], 'permitted_use': 'derivative',
    }, actor_id=ACTOR, idempotency_key=f'{token}-rights')
    if verified:
        version = rights['rights_versions'][-1]
        library.change_rights(source['snapshot']['id'], version['id'], action='verify',
            reason='Synthetic reviewer verification', expected_version=1,
            actor_id=REVIEWER, idempotency_key=f'{token}-verify')
    pool = TopicPoolService(library)
    family = pool.create_family({'canonical_topic': f'{token} reliability'}, org_id=library.org_id,
        actor_id=ACTOR, trace_id='evaluation-fixture', idempotency_key=f'{token}-family')
    candidate = pool.add_candidate(family['id'], {
        'snapshot_id': source['snapshot']['id'], 'source_region': 'CN',
        'target_locale': 'en-US', 'editorial_angle': 'Explain the reliability trade-off.',
    }, org_id=library.org_id, actor_id=ACTOR, trace_id='evaluation-fixture',
        idempotency_key=f'{token}-candidate')
    database = tmp_path / f'{token}-topic.sqlite3'
    signals = TopicSignalImportService(database)
    opportunities = TopicOpportunityService(signals, database)
    evaluation = TopicEvaluationService(pool, signals, opportunities)
    return library, source, pool, family, candidate, signals, opportunities, evaluation


def score(evaluation, library, family, candidate, *, key='score', scores=None):
    expiry = '2099-01-01T00:00:00Z'
    return evaluation.score_family(org_id=library.org_id, actor_id=ACTOR,
        trace_id='evaluation-test', idempotency_key=key, family_id=family['id'],
        candidate_ids=[candidate['id']], scores=scores or SCORES, expires_at=expiry)


def test_score_family_captures_only_candidate_metadata_and_lists_fixed_snapshot(tmp_path):
    library, _, _, family, candidate, signals, opportunities, evaluation = candidate_fixture(tmp_path)
    try:
        result = score(evaluation, library, family, candidate)
        opportunity, snapshot = result['opportunity'], result['snapshot']
        signal = signals.get(org_id=library.org_id, signal_id=opportunity['signal_ids'][0])
        assert result['family_id'] == family['id'] and result['candidate_ids'] == [candidate['id']]
        assert signal['source_type'] == 'manual'
        assert signal['source_ref'] == f"c03:{family['id']}:{candidate['id']}:r1"
        assert signal['locale'] == 'zh-CN' and signal['region'] == 'CN'
        assert signal['summary'] == candidate['editorial_angle']
        assert 'excerpt' not in signal and 'source_url' not in signal and 'terms_excerpt' not in signal
        assert snapshot['scoring_version'] == 'topic-score-v1'
        assert snapshot['weights'] == evaluation.scoring_config()['weights']
        assert opportunities.recompute_snapshot(org_id=library.org_id, snapshot_id=snapshot['id']) == snapshot
        listed = evaluation.list_opportunities(org_id=library.org_id)
        assert listed['total'] == 1
        assert listed['items'][0]['family_id'] == family['id']
        assert listed['items'][0]['candidate_refs'][0]['candidate_id'] == candidate['id']
        assert listed['items'][0]['score_snapshot']['content_hash'] == snapshot['content_hash']
    finally:
        opportunities.close(); signals.close(); library.close()


def test_score_family_idempotency_and_manual_score_validation(tmp_path):
    library, _, _, family, candidate, signals, opportunities, evaluation = candidate_fixture(tmp_path)
    try:
        first = score(evaluation, library, family, candidate, key='same-score')
        assert score(evaluation, library, family, candidate, key='same-score') == first
        changed = {**SCORES, 'risk': 11}
        with pytest.raises(TopicOpportunityError) as reused:
            score(evaluation, library, family, candidate, key='same-score', scores=changed)
        assert reused.value.code == 'IDEMPOTENCY_KEY_REUSED'
        with pytest.raises(TopicEvaluationError) as invalid:
            score(evaluation, library, family, candidate, key='bad-score', scores={**SCORES, 'risk': 101})
        assert invalid.value.code == 'INVALID_SCORE_COMPONENT'
        with pytest.raises(TopicPoolError) as mismatch:
            evaluation.score_family(org_id=library.org_id, actor_id=ACTOR, trace_id='evaluation-test',
                idempotency_key='wrong-family', family_id=str(uuid4()), candidate_ids=[candidate['id']],
                scores=SCORES, expires_at='2099-01-01T00:00:00Z')
        assert mismatch.value.code == 'TOPIC_FAMILY_NOT_FOUND'
    finally:
        opportunities.close(); signals.close(); library.close()


def test_unknown_rights_can_be_scored_but_current_rights_block_shortlist(tmp_path):
    library, _, _, family, candidate, signals, opportunities, evaluation = candidate_fixture(tmp_path, verified=False, token='unknown')
    try:
        result = score(evaluation, library, family, candidate)
        assert result['snapshot']['deductions']['rights_blocked'] is True
        assert result['snapshot']['score_components']['evidence_availability'] == 0
        with pytest.raises(TopicEvaluationError) as blocked:
            evaluation.shortlist(org_id=library.org_id, opportunity_id=result['opportunity']['id'],
                actor_id=REVIEWER, trace_id='evaluation-review', idempotency_key='blocked-shortlist',
                expected_version=0, decision_reason='Rights evidence is missing.')
        assert blocked.value.code == 'TOPIC_SOURCE_RIGHTS_CHANGED'
    finally:
        opportunities.close(); signals.close(); library.close()


def test_shortlist_rechecks_candidate_revision(tmp_path):
    library, source, pool, family, candidate, signals, opportunities, evaluation = candidate_fixture(tmp_path, token='revision')
    try:
        result = score(evaluation, library, family, candidate)
        pool.update_candidate(candidate['id'], {'source_region': 'EU', 'target_locale': 'en-US',
            'editorial_angle': 'A revised human angle.', 'expected_revision': 1},
            org_id=library.org_id, actor_id=ACTOR, trace_id='evaluation-test', idempotency_key='revise-candidate')
        with pytest.raises(TopicEvaluationError) as stale:
            evaluation.shortlist(org_id=library.org_id, opportunity_id=result['opportunity']['id'],
                actor_id=REVIEWER, trace_id='evaluation-review', idempotency_key='stale-shortlist',
                expected_version=0, decision_reason='Checking current candidate revision.')
        assert stale.value.code == 'TOPIC_SOURCE_RIGHTS_CHANGED'

    finally:
        opportunities.close(); signals.close(); library.close()


def test_shortlist_rechecks_current_rights_after_revoke(tmp_path):
    library, source, _, family, candidate, signals, opportunities, evaluation = candidate_fixture(tmp_path, token='revoked')
    try:
        result = score(evaluation, library, family, candidate)
        version = library.get(source['snapshot']['id'])['rights_versions'][-1]
        library.change_rights(source['snapshot']['id'], version['id'], action='revoke',
            reason='Synthetic rights revoked.', expected_version=1,
            actor_id=REVIEWER, idempotency_key='revoke-current-rights')
        with pytest.raises(TopicEvaluationError) as revoked:
            evaluation.shortlist(org_id=library.org_id, opportunity_id=result['opportunity']['id'],
                actor_id=REVIEWER, trace_id='evaluation-review', idempotency_key='revoked-shortlist',
                expected_version=0, decision_reason='Rights were revoked.')
        assert revoked.value.code == 'TOPIC_SOURCE_RIGHTS_CHANGED'
    finally:
        opportunities.close(); signals.close(); library.close()
