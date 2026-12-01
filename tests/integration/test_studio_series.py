from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

from apps.api import main as api
from modules.content_studio.series import EditorialSeriesService


ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "packages/contracts/jsonschema/content-editorial-series.schema.json").read_text(encoding="utf-8"))
CATALOG_VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


def test_studio_editorial_api_covers_bilingual_slots_and_tenant_boundaries():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    service = EditorialSeriesService(connection=connection)
    app = api.create_app(editorial_series_service=service)
    client = TestClient(app)
    org, actor, other_org = (str(uuid4()) for _ in range(3))
    headers = {"X-Org-Id": org, "X-Actor-Id": actor}
    try:
        empty = client.get("/internal/content/studio/editorial", headers=headers)
        assert empty.status_code == 200
        assert empty.json()["data"] == {"columns": [], "series": []}
        created = client.post("/internal/content/studio/editorial/columns", headers={**headers, "Idempotency-Key": "api-column"},
            json={"name": "AI 工程", "description": "系统与工具"})
        assert created.status_code == 201, created.text
        column = created.json()["data"]
        series_response = client.post("/internal/content/studio/editorial/series", headers={**headers, "Idempotency-Key": "api-series"},
            json={"column_id": column["id"], "title": "RAG 实践", "description": "检索增强生成",
                  "audience": "后端工程师", "planned_episodes": 3, "target_locales": ["zh-CN", "en-US"]})
        assert series_response.status_code == 201, series_response.text
        series = series_response.json()["data"]
        zh = client.post(f"/internal/content/studio/editorial/series/{series['id']}/episodes",
            headers={**headers, "Idempotency-Key": "api-episode-zh"},
            json={"episode_no": 1, "locale": "zh-CN", "draft_id": "draft-抖音", "draft_title": "中文稿", "expected_revision": 0})
        en = client.post(f"/internal/content/studio/editorial/series/{series['id']}/episodes",
            headers={**headers, "Idempotency-Key": "api-episode-en"},
            json={"episode_no": 1, "locale": "en-US", "draft_id": "draft-en", "draft_title": "English draft", "expected_revision": 0})
        assert zh.status_code == en.status_code == 201
        catalog = client.get("/internal/content/studio/editorial", headers=headers).json()["data"]
        CATALOG_VALIDATOR.validate(catalog)
        assert catalog["series"][0]["filled_slots"] == 2
        assert catalog["series"][0]["planned_slots"] == 6
        assert {row["locale"] for row in catalog["series"][0]["episodes"]} == {"zh-CN", "en-US"}
        assert {row["draft_id"] for row in catalog["series"][0]["episodes"]} == {"draft-抖音", "draft-en"}
        assert "body" not in json.dumps(catalog)

        foreign = client.get("/internal/content/studio/editorial", headers={"X-Org-Id": other_org, "X-Actor-Id": actor})
        assert foreign.status_code == 200 and foreign.json()["data"] == {"columns": [], "series": []}
        denied = client.post(f"/internal/content/studio/editorial/columns/{column['id']}",
            headers={"X-Org-Id": other_org, "X-Actor-Id": actor, "Idempotency-Key": "foreign-update"},
            json={"name": "Hidden", "description": "", "status": "active", "expected_revision": 1})
        assert denied.status_code == 404
        malformed = client.post("/internal/content/studio/editorial/columns", headers={**headers, "Idempotency-Key": "bad-command"},
            json={"name": "bad", "description": "", "actor_id": actor})
        assert malformed.status_code == 400
        replay = client.post("/internal/content/studio/editorial/columns", headers={**headers, "Idempotency-Key": "api-column"},
            json={"name": "AI 工程", "description": "系统与工具"})
        assert replay.status_code == 201 and replay.json()["data"] == column
    finally:
        client.close()
        connection.close()


def test_studio_editorial_api_rejects_missing_identity_and_slot_conflict():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    service = EditorialSeriesService(connection=connection)
    client = TestClient(api.create_app(editorial_series_service=service))
    org, actor = str(uuid4()), str(uuid4())
    headers = {"X-Org-Id": org, "X-Actor-Id": actor}
    try:
        missing = client.get("/internal/content/studio/editorial")
        assert missing.status_code == 400
        column_response = client.post("/internal/content/studio/editorial/columns", headers={**headers, "Idempotency-Key": "c10-column"},
            json={"name": "AI 工程", "description": ""}).json()["data"]
        column = column_response
        series = client.post("/internal/content/studio/editorial/series", headers={**headers, "Idempotency-Key": "c10-series"},
            json={"column_id": column["id"], "title": "RAG", "description": "", "audience": "",
                  "planned_episodes": 1, "target_locales": ["zh-CN"]}).json()["data"]
        first = client.post(f"/internal/content/studio/editorial/series/{series['id']}/episodes",
            headers={**headers, "Idempotency-Key": "c10-assign"}, json={"episode_no": 1, "locale": "zh-CN",
                "draft_id": "draft-one", "draft_title": "Draft one", "expected_revision": 0})
        assert first.status_code == 201
        collision = client.post(f"/internal/content/studio/editorial/series/{series['id']}/episodes",
            headers={**headers, "Idempotency-Key": "c10-collision"}, json={"episode_no": 1, "locale": "zh-CN",
                "draft_id": "draft-two", "draft_title": "Draft two", "expected_revision": 0})
        assert collision.status_code == 409
        assert collision.json()["detail"]["code"] == "EDITORIAL_VERSION_CONFLICT"
        body_rejected = client.post(f"/internal/content/studio/editorial/series/{series['id']}/episodes",
            headers={**headers, "Idempotency-Key": "c10-body-rejected"}, json={"episode_no": 1, "locale": "zh-CN",
                "draft_id": "draft-two", "draft_title": "Draft two", "expected_revision": 1, "body": "must not be stored"})
        assert body_rejected.status_code == 400
        assert body_rejected.json()["detail"]["code"] == "EDITORIAL_INPUT_INVALID"
    finally:
        client.close()
        connection.close()
