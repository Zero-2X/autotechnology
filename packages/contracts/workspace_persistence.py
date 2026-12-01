"""Workspace persistence table contract. Owner: team/foundation. No I/O.

Membership only defines supported data shapes; it never authorizes access,
backup, retention or deletion. Authentication stores are deliberately absent.
"""
from types import MappingProxyType

_TABLES = {
    'content-publish-queue.sqlite3': {'queue'},
    'browser-publish-reservations.sqlite3': {'browser_publish_reservations'},
    'browser-resource-scheduler.sqlite3': {'browser_resources','browser_resource_events'},
    'publish-receipts.sqlite3': {'publish_receipts'},
    'draft-revisions.sqlite3': {'local_draft_revisions'},
    'content-impact-tracking.sqlite3': {'impact_cases','impact_scans','impact_item_events'},
    'content-generation.sqlite3': {'jobs', 'batches'},
    'recording-renders.sqlite3': {'jobs', 'batches'},
    'content-performance.sqlite3': {'content_performance'},
    'content-costs.sqlite3': {'cost_entries', 'model_attempts'},
    'content-experiments.sqlite3': {'content_experiment_events'},
    'owned-site.sqlite3': {'owned_site_events'},
    'collaboration.sqlite3': {'collaboration_projects', 'collaboration_membership_events',
        'collaboration_versions', 'collaboration_feedback'},
    'expansion-reviews.sqlite3': {'expansion_events'},
    'support-browser/replies.sqlite3': {'comments', 'comment_jobs'},
    'source-library.sqlite3': {'sources','source_snapshots','source_commands','source_events','source_snapshot_state_events',
        'rights_records','rights_record_versions','rights_commands','rights_events','rights_guard_commands',
        'rights_guard_decisions','rights_expiry_reminders','rights_lineage_edges','rights_derivative_blocks','studio_source_materials',
        'studio_source_subscriptions','studio_collection_runs','studio_collection_observations','studio_collection_decisions',
        'studio_collection_commands','studio_collection_events','studio_collection_hosts',
        'studio_topic_families','studio_topic_candidates','studio_topic_commands','studio_topic_events',
        'entities','claims','evidences','entity_claims','claim_evidences','knowledge_commands','knowledge_events',
        'knowledge_cores','knowledge_core_versions','knowledge_conflict_sets','knowledge_core_commands'},
    'topic-intelligence.sqlite3': {'topic_signals','topic_signal_imports','topic_signal_events',
        'topic_scoring_versions','topic_opportunities','topic_score_snapshots',
        'topic_score_snapshot_verifications','topic_opportunity_commands','topic_opportunity_events',
        'topic_opportunity_state_events','topic_briefs','topic_brief_commands','topic_brief_events',
        'topic_editorial_plans','topic_editorial_commands','topic_editorial_audit'},
    'terminology.sqlite3': {'production_terminology_versions','production_translation_memory',
        'production_terminology_commands'},
}

WORKSPACE_DATABASE_TABLES = MappingProxyType({name: frozenset(tables) for name, tables in _TABLES.items()})
del _TABLES
