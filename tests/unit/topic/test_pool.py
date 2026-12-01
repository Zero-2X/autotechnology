import sqlite3
from uuid import uuid4

import pytest

from apps.workspace_services import create_source_library as ContentSourceLibrary
from modules.topic.pool import TopicPoolError, TopicPoolService


ACTOR = '00000000-0000-4000-8000-000000000021'
REVIEWER = '00000000-0000-4000-8000-000000000022'


def make_source(library, *, locale='zh-CN', title='Vector cache eviction', token='source'):
    return library.capture({
        'title': title, 'language': locale,
        'excerpt': f'Synthetic technical source material for {title}.',
        'terms_excerpt': 'Synthetic terms excerpt for isolated verification tests.',
        'collection_basis': 'owned', 'collection_note': 'Synthetic source statement.',
    }, actor_id=ACTOR, idempotency_key=token)


def create_family(service, library, *, label='Vector cache reliability', key='family'):
    return service.create_family({'canonical_topic': label, 'notes': 'Human-curated cross-language theme.'},
        org_id=library.org_id, actor_id=ACTOR, trace_id='topic-pool-test', idempotency_key=key)


def add_candidate(service, library, family, source, *, locale='en-US', key='candidate', angle='Explain the engineering trade-off.'):
    return service.add_candidate(family['id'], {
        'snapshot_id': source['snapshot']['id'], 'source_region': 'CN' if locale == 'en-US' else 'GLOBAL',
        'target_locale': locale, 'editorial_angle': angle,
    }, org_id=library.org_id, actor_id=ACTOR, trace_id='topic-pool-test', idempotency_key=key)


def test_two_languages_can_be_human_linked_in_one_family_without_copying_source_rights(tmp_path):
    library = ContentSourceLibrary(tmp_path / 'sources.sqlite3')
    service = TopicPoolService(library)
    try:
        zh = make_source(library, locale='zh-CN', token='zh')
        en = make_source(library, locale='en-US', title='Cache invalidation patterns', token='en')
        family = create_family(service, library)
        first = add_candidate(service, library, family, zh)
        second = add_candidate(service, library, family, en, locale='zh-CN', key='candidate-en')
        pooled = service.list_families(org_id=library.org_id)['items'][0]

        assert first['direction'] == 'zh_to_en' and first['target_locale'] == 'en-US'
        assert second['direction'] == 'en_to_zh' and second['target_locale'] == 'zh-CN'
        assert pooled['bidirectional'] is True
        assert pooled['directions'] == ['en_to_zh', 'zh_to_en']
        assert {item['snapshot_id'] for item in pooled['candidates']} == {zh['snapshot']['id'], en['snapshot']['id']}
        assert all(item['source']['rights_status'] == 'unknown' for item in pooled['candidates'])
        assert all('excerpt' not in item['source'] for item in pooled['candidates'])
        assert len(service.events(org_id=library.org_id)) == 3
        assert library.connection.execute('PRAGMA user_version').fetchone()[0] == 3
    finally:
        library.close()


def test_family_and_candidate_commands_are_idempotent_versioned_and_audited(tmp_path):
    library = ContentSourceLibrary(tmp_path / 'sources.sqlite3')
    service = TopicPoolService(library)
    try:
        source = make_source(library)
        family = create_family(service, library)
        replayed_family = create_family(service, library)
        assert replayed_family == family
        candidate = add_candidate(service, library, family, source)
        assert add_candidate(service, library, family, source) == candidate
        with pytest.raises(TopicPoolError) as duplicate:
            add_candidate(service, library, family, source, key='different-key')
        assert duplicate.value.code == 'TOPIC_CANDIDATE_EXISTS'
        with pytest.raises(TopicPoolError) as reused:
            service.create_family({'canonical_topic': 'Changed payload'}, org_id=library.org_id,
                actor_id=ACTOR, trace_id='topic-pool-test', idempotency_key='family')
        assert reused.value.code == 'IDEMPOTENCY_KEY_REUSED'

        updated = service.update_family(family['id'], {'canonical_topic': 'Vector cache operation',
            'notes': 'Updated by editor.', 'status': 'active', 'expected_revision': 1}, org_id=library.org_id,
            actor_id=ACTOR, trace_id='topic-pool-test', idempotency_key='family-update')
        assert updated['revision'] == 2 and updated['canonical_topic'] == 'Vector cache operation'
        with pytest.raises(TopicPoolError) as stale:
            service.update_family(family['id'], {'canonical_topic': 'Stale edit', 'notes': '', 'status': 'active',
                'expected_revision': 1}, org_id=library.org_id, actor_id=ACTOR, trace_id='topic-pool-test',
                idempotency_key='family-update-stale')
        assert stale.value.code == 'VERSION_CONFLICT'

        changed = service.update_candidate(candidate['id'], {'source_region': 'EU', 'target_locale': 'en-US',
            'editorial_angle': 'Focus on invalidation cost.', 'expected_revision': 1}, org_id=library.org_id,
            actor_id=ACTOR, trace_id='topic-pool-test', idempotency_key='candidate-update')
        assert changed['revision'] == 2 and changed['source_region'] == 'EU'
        archived = service.archive_candidate(candidate['id'], {'reason': 'Editorial priority changed.',
            'expected_revision': 2}, org_id=library.org_id, actor_id=ACTOR, trace_id='topic-pool-test',
            idempotency_key='candidate-archive')
        assert archived['status'] == 'archived' and archived['archived_by'] == ACTOR
        assert service.list_families(org_id=library.org_id)['items'][0]['directions'] == []
        assert [event['event_type'] for event in service.events(org_id=library.org_id)] == [
            'topic.family.created', 'topic.candidate.added', 'topic.family.updated',
            'topic.candidate.updated', 'topic.candidate.archived']
        with pytest.raises(sqlite3.DatabaseError):
            library.connection.execute('DELETE FROM studio_topic_events')
        library.connection.rollback()
    finally:
        library.close()


def test_snapshot_locale_region_and_tenant_boundaries_are_explicit(tmp_path):
    library = ContentSourceLibrary(tmp_path / 'sources.sqlite3')
    service = TopicPoolService(library)
    try:
        family = create_family(service, library)
        chinese = make_source(library, token='zh')
        with pytest.raises(TopicPoolError) as wrong_target:
            add_candidate(service, library, family, chinese, locale='zh-CN')
        assert wrong_target.value.code == 'TOPIC_DIRECTION_INVALID'
        with pytest.raises(TopicPoolError) as wrong_region:
            service.add_candidate(family['id'], {'snapshot_id': chinese['snapshot']['id'], 'source_region': 'CN-2',
                'target_locale': 'en-US', 'editorial_angle': 'Angle'}, org_id=library.org_id, actor_id=ACTOR,
                trace_id='topic-pool-test', idempotency_key='bad-region')
        assert wrong_region.value.code == 'INVALID_TOPIC_POOL_COMMAND'
        with pytest.raises(TopicPoolError) as other_tenant:
            service.list_families(org_id=str(uuid4()))
        assert other_tenant.value.code == 'TENANT_SCOPE_VIOLATION'

        french = make_source(library, locale='fr-FR', token='fr')
        with pytest.raises(TopicPoolError) as unsupported:
            service.add_candidate(family['id'], {'snapshot_id': french['snapshot']['id'], 'source_region': 'EU',
                'target_locale': 'zh-CN', 'editorial_angle': 'Angle'}, org_id=library.org_id, actor_id=ACTOR,
                trace_id='topic-pool-test', idempotency_key='unsupported-locale')
        assert unsupported.value.code == 'TOPIC_SOURCE_LOCALE_UNSUPPORTED'
    finally:
        library.close()


def test_only_current_actual_unblocked_snapshot_can_be_added_and_rights_projection_is_live(tmp_path):
    library = ContentSourceLibrary(tmp_path / 'sources.sqlite3')
    service = TopicPoolService(library)
    try:
        source = make_source(library, token='old')
        newer = library.capture({'title': 'Updated vector cache notes', 'language': 'zh-CN',
            'source_url': None, 'excerpt': 'Updated synthetic technical source material.',
            'collection_basis': 'owned', 'collection_note': 'Synthetic update.',
            'terms_excerpt': 'Synthetic updated terms for rights verification.'},
            source_id=source['source']['id'], actor_id=ACTOR, idempotency_key='newer')
        family = create_family(service, library)
        with pytest.raises(TopicPoolError) as old_snapshot:
            add_candidate(service, library, family, source)
        assert old_snapshot.value.code == 'TOPIC_SOURCE_NOT_CURRENT'

        quarantined = library.transition(newer['snapshot']['id'], action='quarantine', expected_revision=0,
            reason='Synthetic source review', actor_id=REVIEWER, idempotency_key='quarantine')
        library.transition(newer['snapshot']['id'], action='mark_usable', expected_revision=quarantined['revision'],
            reason='Synthetic source review complete', actor_id=REVIEWER, idempotency_key='usable')
        entry = library.declare_rights(newer['snapshot']['id'], {
            'rights_holder': 'Synthetic author', 'license_ref': 'https://example.org/license',
            'evidence_object_refs': [], 'permitted_regions': ['GLOBAL'],
            'permitted_locales': ['en-US'], 'permitted_media': ['text'], 'permitted_use': 'derivative',
        }, actor_id=ACTOR, idempotency_key='rights-pending')
        assert entry['rights_record']['status'] == 'pending'
        candidate = add_candidate(service, library, family, newer)
        assert candidate['source']['rights_status'] == 'pending'
        version = entry['rights_versions'][-1]
        library.change_rights(newer['snapshot']['id'], version['id'], action='verify', reason='Synthetic reviewer check',
            expected_version=1, actor_id=REVIEWER, idempotency_key='rights-verify')
        refreshed = service.list_families(org_id=library.org_id)['items'][0]['candidates'][0]
        assert refreshed['source']['rights_status'] == 'verified'

        blocked = make_source(library, token='blocked')
        library.transition(blocked['snapshot']['id'], action='block', expected_revision=0, reason='Synthetic block',
            actor_id=REVIEWER, idempotency_key='block')
        with pytest.raises(TopicPoolError) as blocked_source:
            add_candidate(service, library, family, blocked, key='blocked-candidate')
        assert blocked_source.value.code == 'TOPIC_SOURCE_NOT_ELIGIBLE'
    finally:
        library.close()


def test_database_v3_has_the_fixed_topic_pool_table_set(tmp_path):
    library = ContentSourceLibrary(tmp_path / 'sources.sqlite3')
    try:
        tables = {row[0] for row in library.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'studio_topic_%'")}
        assert tables == {'studio_topic_families', 'studio_topic_candidates', 'studio_topic_commands', 'studio_topic_events'}
        assert {row[0] for row in library.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'studio_topic_%_no_%'")} == {
            'studio_topic_families_no_delete', 'studio_topic_candidates_no_delete',
            'studio_topic_commands_no_update', 'studio_topic_commands_no_delete',
            'studio_topic_events_no_update', 'studio_topic_events_no_delete',
        }
    finally:
        library.close()
