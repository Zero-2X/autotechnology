from __future__ import annotations

import sqlite3
from uuid import uuid4

import pytest

from modules.content_studio.series import EditorialSeriesError, EditorialSeriesService


def fixture_service():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    org, actor = str(uuid4()), str(uuid4())
    return EditorialSeriesService(connection=connection), connection, org, actor


def create_column(service, org, actor, *, name="AI 工程", key="column-create"):
    return service.create_column({"name": name, "description": "面向工程团队的技术内容"},
        org_id=org, actor_id=actor, trace_id="trace-c10", idempotency_key=key)


def create_series(service, org, actor, column_id, *, title="RAG 实践", key="series-create", locales=None, count=2):
    return service.create_series({"column_id": column_id, "title": title, "description": "工程案例连载",
        "audience": "后端工程师", "planned_episodes": count, "target_locales": locales or ["zh-CN", "en-US"]},
        org_id=org, actor_id=actor, trace_id="trace-c10", idempotency_key=key)


def assign(service, org, actor, series_id, *, episode=1, locale="zh-CN", draft="draft-zh", title="中文草稿",
           revision=0, key="assign"):
    return service.assign_episode(series_id, {"episode_no": episode, "locale": locale, "draft_id": draft,
        "draft_title": title, "expected_revision": revision}, org_id=org, actor_id=actor,
        trace_id="trace-c10", idempotency_key=key)


def test_column_create_idempotency_and_casefold_name_conflict():
    service, connection, org, actor = fixture_service()
    try:
        row = create_column(service, org, actor)
        assert row["revision"] == 1
        assert create_column(service, org, actor) == row
        with pytest.raises(EditorialSeriesError) as reused:
            service.create_column({"name": "Different", "description": "different"}, org_id=org,
                actor_id=actor, trace_id="trace-c10", idempotency_key="column-create")
        assert reused.value.code == "IDEMPOTENCY_KEY_REUSED"
        with pytest.raises(EditorialSeriesError) as duplicate:
            create_column(service, org, actor, name="  ai   工程 ", key="column-create-2")
        assert duplicate.value.code == "EDITORIAL_NAME_EXISTS"
        audit = connection.execute("SELECT trace_id FROM studio_editorial_commands WHERE idempotency_key='column-create'").fetchone()
        assert audit["trace_id"] == "trace-c10"
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("DELETE FROM studio_editorial_commands")
    finally:
        connection.close()


def test_catalog_and_mutations_are_tenant_scoped_and_revision_checked():
    service, connection, org, actor = fixture_service()
    other_org = str(uuid4())
    try:
        column = create_column(service, org, actor)
        series = create_series(service, org, actor, column["id"])
        assert service.list_catalog(org_id=other_org) == {"columns": [], "series": []}
        with pytest.raises(EditorialSeriesError) as foreign:
            service.update_column(column["id"], {"name": "Hidden", "description": "", "status": "active", "expected_revision": 1},
                org_id=other_org, actor_id=actor, trace_id="trace", idempotency_key="foreign-update")
        assert foreign.value.code == "EDITORIAL_NOT_FOUND"
        with pytest.raises(EditorialSeriesError) as stale:
            service.update_column(column["id"], {"name": "Renamed", "description": "", "status": "active", "expected_revision": 0},
                org_id=org, actor_id=actor, trace_id="trace", idempotency_key="stale-update")
        assert stale.value.code == "EDITORIAL_VERSION_CONFLICT"
        assert series["planned_slots"] == 4
    finally:
        connection.close()


def test_bilingual_episode_slots_are_distinct_and_body_is_never_persisted():
    service, connection, org, actor = fixture_service()
    try:
        column = create_column(service, org, actor)
        series = create_series(service, org, actor, column["id"])
        zh = assign(service, org, actor, series["id"], draft="draft-zh", title="中文标题", key="assign-zh")
        en = assign(service, org, actor, series["id"], locale="en-US", draft="draft-en", title="English title", key="assign-en")
        assert zh["episode_no"] == en["episode_no"] == 1
        current = service.list_catalog(org_id=org)["series"][0]
        assert current["filled_slots"] == 2 and current["planned_slots"] == 4
        assert {(item["episode_no"], item["locale"]) for item in current["episodes"]} == {(1, "zh-CN"), (1, "en-US")}
        slot_columns = {row["name"] for row in connection.execute("PRAGMA table_info(studio_editorial_episode_slots)")}
        assert "body" not in slot_columns
        assert "A private draft body" not in " ".join(str(row) for row in connection.iterdump())
    finally:
        connection.close()


def test_slot_conflicts_require_explicit_revision_and_assignment_events_are_append_only():
    service, connection, org, actor = fixture_service()
    try:
        column = create_column(service, org, actor)
        first = create_series(service, org, actor, column["id"], key="series-a")
        second = create_series(service, org, actor, column["id"], title="Observability", key="series-b")
        original = assign(service, org, actor, first["id"], key="first-slot")
        assert assign(service, org, actor, first["id"], key="first-slot") == original
        with pytest.raises(EditorialSeriesError) as stale:
            assign(service, org, actor, first["id"], draft="replacement", revision=0, key="stale-slot")
        assert stale.value.code == "EDITORIAL_VERSION_CONFLICT"
        with pytest.raises(EditorialSeriesError) as duplicate:
            assign(service, org, actor, second["id"], draft="draft-zh", title="中文草稿", key="duplicate-draft")
        assert duplicate.value.code == "EDITORIAL_DRAFT_ALREADY_ASSIGNED"
        replaced = assign(service, org, actor, first["id"], draft="draft-revised", title="修订草稿", revision=1, key="replace-slot")
        assert replaced["revision"] == 2
        removed = service.remove_episode(first["id"], 1, "zh-CN", {"expected_revision": 2}, org_id=org,
            actor_id=actor, trace_id="trace-c10", idempotency_key="remove-slot")
        assert removed["status"] == "removed" and removed["revision"] == 3
        assert service.list_catalog(org_id=org)["series"][0]["filled_slots"] == 0
        assert connection.execute("SELECT COUNT(*) FROM studio_editorial_episode_events").fetchone()[0] == 3
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("DELETE FROM studio_editorial_episode_events")
    finally:
        connection.close()


def test_archives_and_locale_or_episode_plan_changes_preserve_existing_links():
    service, connection, org, actor = fixture_service()
    try:
        column = create_column(service, org, actor)
        series = create_series(service, org, actor, column["id"], count=2)
        assign(service, org, actor, series["id"], episode=2, locale="en-US", draft="episode-2", key="assign-2-en")
        with pytest.raises(EditorialSeriesError) as shrink:
            service.update_series(series["id"], {"title": series["title"], "description": series["description"],
                "audience": series["audience"], "planned_episodes": 1, "target_locales": ["zh-CN", "en-US"],
                "status": "active", "expected_revision": 1}, org_id=org, actor_id=actor, trace_id="trace",
                idempotency_key="shrink")
        assert shrink.value.code == "EDITORIAL_EPISODE_IN_USE"
        with pytest.raises(EditorialSeriesError) as locale:
            service.update_series(series["id"], {"title": series["title"], "description": series["description"],
                "audience": series["audience"], "planned_episodes": 2, "target_locales": ["zh-CN"],
                "status": "active", "expected_revision": 1}, org_id=org, actor_id=actor, trace_id="trace",
                idempotency_key="remove-locale")
        assert locale.value.code == "EDITORIAL_LOCALE_IN_USE"
        archived = service.update_column(column["id"], {"name": column["name"], "description": column["description"],
            "status": "archived", "expected_revision": 1}, org_id=org, actor_id=actor, trace_id="trace",
            idempotency_key="archive-column")
        assert archived["status"] == "archived"
        with pytest.raises(EditorialSeriesError) as blocked:
            create_series(service, org, actor, column["id"], title="Blocked", key="blocked-series")
        assert blocked.value.code == "EDITORIAL_COLUMN_ARCHIVED"
        assert service.list_catalog(org_id=org)["series"][0]["episodes"][0]["draft_id"] == "episode-2"
    finally:
        connection.close()


def test_commands_reject_unknown_fields_and_invalid_locale_or_plan_bounds():
    service, connection, org, actor = fixture_service()
    try:
        with pytest.raises(EditorialSeriesError):
            service.create_column({"name": "AI", "description": "", "org_id": org}, org_id=org,
                actor_id=actor, trace_id="trace", idempotency_key="bad-column")
        column = create_column(service, org, actor)
        with pytest.raises(EditorialSeriesError):
            create_series(service, org, actor, column["id"], locales=["zh-CN", "fr-FR"], key="bad-locales")
        with pytest.raises(EditorialSeriesError):
            create_series(service, org, actor, column["id"], count=101, key="bad-count")
    finally:
        connection.close()
