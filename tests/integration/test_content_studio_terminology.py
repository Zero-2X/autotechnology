import sqlite3
from uuid import uuid4

from fastapi.testclient import TestClient

from apps.api import main as api
from modules.production import TerminologyService


def test_generation_uses_fixed_locale_terms_and_records_findings_without_rewriting(monkeypatch):
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    service = TerminologyService(connection=connection)
    org_id, actor_id = str(uuid4()), str(uuid4())
    source = "Acme Pro latency is 25 ms."
    glossary = service.create_glossary(
        org_id=org_id, actor_id=actor_id, trace_id="c06-studio", idempotency_key="c06-studio-glossary",
        locale="en-US", entries=[{"source": "latency", "target": "latency budget"}],
        locked_product_names=["Acme Pro"],
    )
    memory = service.add_memory(
        org_id=org_id, actor_id=actor_id, trace_id="c06-studio", idempotency_key="c06-studio-memory",
        locale="en-US", source_text=source, target_text="Acme Pro latency budget is 25 ms.",
    )
    prompts = []

    def model(**kwargs):
        prompts.append("\n".join(message["content"] for message in kwargs["messages"]))
        return {
            "canonical": {"title": "A practical latency check", "body": "A source-backed engineering note."},
            "variants": [{"platform": "X", "title": "A latency check",
                          "body": "Teams can measure response time before routing traffic. " * 5,
                          "hashtags": ["#Engineering"], "cta": ""}],
        }

    monkeypatch.setattr(api, "model_config", lambda: {"configured": True})
    monkeypatch.setattr(api, "generate_structured", model)
    headers = {"X-Org-Id": org_id, "X-Actor-Id": actor_id}
    try:
        with TestClient(api.create_app(terminology_service=service)) as client:
            response = client.post("/internal/content/studio:generate", headers=headers, json={
                "topic": "Acme Pro latency", "language": "en-US", "platforms": ["X"],
                "source_text": source,
            })
        assert response.status_code == 200
        data = response.json()["data"]
        assert len(prompts) >= 1
        assert all("latency budget" in prompt and memory["id"] in prompt for prompt in prompts)
        assert data["terminology_review"]["variants"][0]["glossary_version_id"] == glossary["id"]
        assert data["terminology_review"]["variants"][0]["translation_memory_suggestion_ids"] == [memory["id"]]
        codes = {row["code"] for row in data["terminology_review"]["findings"]}
        assert {"MISSING_NUMBER", "PRODUCT_NAME_CHANGED", "PREFERRED_TERM_MISSING"} <= codes
        assert data["variants"][0]["body"] == ("Teams can measure response time before routing traffic. " * 5).strip()
        assert "target_text" not in data["generation"]["terminology_review"]
        assert "Acme Pro latency budget is 25 ms." not in str(data["generation"]["terminology_review"])
        assert data["generation"]["terminology_review"]["finding_count"] >= 3
    finally:
        connection.close()


def test_generation_without_a_glossary_is_not_blocked(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "CONSOLE_STATE_PATH", tmp_path / "isolated-state.json")
    monkeypatch.setattr(api, "model_config", lambda: {"configured": False})
    monkeypatch.setattr(api, "generate_structured", lambda **kwargs: (_ for _ in ()).throw(
        api.ModelError("MODEL_CONFIG_INVALID", "synthetic unconfigured model")))
    response = TestClient(api.create_app()).post("/internal/content/studio:generate", json={
        "topic": "Synthetic terminology fallback", "language": "en-US", "platforms": ["X"],
        "source_text": "A synthetic source excerpt.",
    })
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["terminology_review"]["status"] == "not_configured"
    assert data["terminology_review"]["variants"][0]["reason"] == "glossary_missing"
    assert data["generation"]["model_used"] is False


def test_generation_does_not_hash_a_truncated_source_for_tm_suggestions(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "CONSOLE_STATE_PATH", tmp_path / "isolated-state.json")
    monkeypatch.setattr(api, "model_config", lambda: {"configured": False})
    monkeypatch.setattr(api, "generate_structured", lambda **kwargs: (_ for _ in ()).throw(
        api.ModelError("MODEL_CONFIG_INVALID", "synthetic unconfigured model")))
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    service = TerminologyService(connection=connection)
    org_id, actor_id = str(uuid4()), str(uuid4())
    source = "x" * 10001
    glossary = service.create_glossary(
        org_id=org_id, actor_id=actor_id, trace_id="c06-limit", idempotency_key="c06-limit-glossary",
        locale="en-US", entries=[{"source": "x", "target": "preferred x"}],
    )
    service.add_memory(
        org_id=org_id, actor_id=actor_id, trace_id="c06-limit", idempotency_key="c06-limit-memory",
        locale="en-US", source_text=source[:10000], target_text="a reference for the truncated excerpt",
    )
    try:
        with TestClient(api.create_app(terminology_service=service)) as client:
            response = client.post("/internal/content/studio:generate", headers={
                "X-Org-Id": org_id, "X-Actor-Id": actor_id,
            }, json={"topic": "Synthetic long source", "language": "en-US", "platforms": ["X"],
                    "source_text": source})
        assert response.status_code == 200
        review = response.json()["data"]["terminology_review"]["variants"][0]
        assert review["glossary_version_id"] == glossary["id"]
        assert review["status"] == "not_checked" and review["reason"] == "source_text_too_long"
        assert review["translation_memory_suggestion_ids"] == []
    finally:
        connection.close()
