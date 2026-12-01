import sqlite3
from uuid import uuid4

from fastapi.testclient import TestClient

from apps.api.main import create_app
from modules.production import TerminologyService


def test_terminology_api_versions_memory_exact_hash_and_tenant_scope():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    service = TerminologyService(connection=connection)
    org_id, other_org_id, actor_id = str(uuid4()), str(uuid4()), str(uuid4())
    headers = {"X-Org-Id": org_id, "X-Actor-Id": actor_id, "X-Trace-Id": "c06-api-trace"}
    source = "Acme Pro latency is 25 ms."

    try:
        with TestClient(create_app(terminology_service=service)) as client:
            body = {"locale": "en-US", "entries": [{"source": "latency", "target": "latency budget"}],
                    "locked_product_names": ["Acme Pro"]}
            created = client.post("/internal/terminology/glossaries", headers={
                **headers, "Idempotency-Key": "c06-api-glossary",
            }, json=body)
            assert created.status_code == 201
            glossary = created.json()["data"]
            assert glossary["created_by"] == actor_id and glossary["version_no"] == 1
            replay = client.post("/internal/terminology/glossaries", headers={
                **headers, "Idempotency-Key": "c06-api-glossary",
            }, json=body)
            assert replay.json()["data"] == glossary
            listed = client.get("/internal/terminology/glossaries?locale=en-US", headers=headers)
            assert [row["id"] for row in listed.json()["data"]] == [glossary["id"]]

            memory = client.post("/internal/terminology/memory", headers={
                **headers, "Idempotency-Key": "c06-api-memory",
            }, json={"locale": "en-US", "source_text": source,
                    "target_text": "Acme Pro latency budget is 25 ms."})
            assert memory.status_code == 201 and memory.json()["data"]["approved_by"] == actor_id
            suggestion = client.post("/internal/terminology/memory:suggest", headers=headers,
                                     json={"locale": "en-US", "source_text": source})
            assert [row["id"] for row in suggestion.json()["data"]] == [memory.json()["data"]["id"]]
            assert "source_text" not in suggestion.json()["data"][0]
            no_exact_match = client.post("/internal/terminology/memory:suggest", headers=headers,
                                         json={"locale": "en-US", "source_text": source + "!"})
            assert no_exact_match.json()["data"] == []
            oversized = client.post("/internal/terminology/memory:suggest", headers=headers,
                                    json={"locale": "en-US", "source_text": "x" * 10001})
            assert oversized.status_code == 400

            check = client.post("/internal/terminology/check", headers=headers, json={
                "glossary_version_id": glossary["id"], "source_text": source,
                "target_text": "The system is fast.",
            })
            codes = {row["code"] for row in check.json()["data"]}
            assert {"MISSING_NUMBER", "PRODUCT_NAME_CHANGED", "PREFERRED_TERM_MISSING"} <= codes
            oversized_check = client.post("/internal/terminology/check", headers=headers, json={
                "glossary_version_id": glossary["id"], "source_text": "x" * 10001,
                "target_text": "y",
            })
            assert oversized_check.status_code == 400
            assert client.get("/internal/terminology/glossaries?locale=en-US", headers={
                "X-Org-Id": other_org_id, "X-Actor-Id": str(uuid4()),
            }).json()["data"] == []
            assert client.post("/internal/terminology/memory:suggest", headers={
                "X-Org-Id": other_org_id, "X-Actor-Id": str(uuid4()),
            }, json={"locale": "en-US", "source_text": source}).json()["data"] == []
            forged = client.post("/internal/terminology/glossaries", headers={
                **headers, "Idempotency-Key": "c06-api-forged",
            }, json={**body, "org_id": other_org_id, "created_by": other_org_id})
            assert forged.status_code == 400
    finally:
        connection.close()
