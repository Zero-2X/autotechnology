import json
import shutil
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from adapters.platform_browser import BrowserLaunchError
from apps.api.main import create_app
from integrations.langchain.model import ModelError
from modules.hotspot.pipeline import HotspotPipeline
from modules.iam.infrastructure.console_auth import ConsoleAuthStore


REPO_ROOT = Path(__file__).resolve().parents[2]
DIST = REPO_ROOT / "apps" / "hotspot-desk" / "dist"
ORG = "00000000-0000-4000-8000-0000000000a1"
ACTOR = "00000000-0000-4000-8000-0000000000a2"
LAUNCH_CALLS = []


def build_pipeline(tmp_path):
    class Fetcher:
        def __call__(self, url):
            text = ("Model X 推理提升 30%" if url.endswith("/a")
                    else "首席科学家说：这是范式转变。")
            return {"url": url, "host": "f", "title": "t", "excerpt": text,
                    "content_hash": "f" * 64, "content_type": "text/html", "http_status": 200}

    def search(*, query, prompt_messages, response_schema):
        return {"candidates": [{"title": "Model X 发布", "summary": "Model X 推理提升 30%",
                                "category": "new_model", "sources": [{"url": "https://f.test/a"}]}]}

    def quotes(*, prompt_messages, response_schema):
        return {"quotes": [{"speaker": "Alice", "claim_quote": "这是范式转变",
                            "source_url": "https://f.test/q", "source_type": "interview"}]}

    dims = {"novelty": 70, "impact": 65, "verifiability": 80, "timing_window": 60}

    def panel(*, seat, prompt_messages, response_schema):
        return {"verdict": "pass", "dimensions": dims, "rationale": "ok", "dissent": "",
                "consensus": "值得写，标注未复现"}

    def judge(*, judge, prompt_messages, response_schema):
        kind = json.loads(prompt_messages[-1]["content"])["kind"]
        if kind == "hotspot":
            return {"novelty": 72, "impact": 66, "verifiability": 78, "timing_window": 62}
        return {"accuracy": 70, "depth": 60, "readability": 75,
                "expert_citation_density": 55, "hook_strength": 65}

    def draft(*, hotspot, panel, evidence, platforms):
        return {"draft_id": "draft-x1", "platforms": list(platforms),
                "variants": [{"platform": platform, "title": "标题", "body": "足够长的正文内容"}
                             for platform in platforms]}

    return HotspotPipeline(
        str(tmp_path / "hotspot.sqlite3"), fetcher=Fetcher(), search=search,
        quote_finder=quotes, panel_model=panel, judge_model=judge, draft=draft,
        seats=[
            {"seat_id": "critic", "model": "m1", "persona": "a"},
            {"seat_id": "architect", "model": "m2", "persona": "b"},
            {"seat_id": "contrarian", "model": "m3", "persona": "c"},
            {"seat_id": "decider", "model": "m4", "persona": "d"},
        ],
        judges=[{"judge_id": "j1", "model": "m1"},
                {"judge_id": "j2", "model": "m2"},
                {"judge_id": "j3", "model": "m3"}],
    )


VIDEO_RENDER_CALLS = []


def fake_video_render(candidate, variant, platform):
    VIDEO_RENDER_CALLS.append({"candidate": candidate, "variant": variant, "platform": platform})
    output = Path(candidate.get("title") or "clip").with_suffix(".mp4")
    import tempfile
    directory = Path(tempfile.gettempdir()) / "hotspot-video-test"
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"clip-{len(VIDEO_RENDER_CALLS)}.mp4"
    target.write_bytes(b"fixture-video-bytes")
    return {"output_path": str(target), "output_sha256": "a" * 64,
            "duration_seconds": 12, "width": 1080, "height": 1920, "fps": 30}


def fake_launch(platform, account_key, content, **options):
    LAUNCH_CALLS.append({"platform": platform, "account_key": account_key,
                         "content": content, "auto_publish": options.get("auto_publish"),
                         "target": options.get("target", "publish")})
    return {"job_id": "job-1", "platform": platform, "account_key": account_key,
            "status": "browser_starting", "auto_publish": options.get("auto_publish") is True,
            "title": (content or {}).get("title", "")}


@pytest.fixture
def setup(tmp_path, monkeypatch):
    LAUNCH_CALLS.clear()
    VIDEO_RENDER_CALLS.clear()
    monkeypatch.setenv("WORKFLOW_MODE", "development")
    monkeypatch.setattr("apps.api.main.PROJECT_ROOT", tmp_path)
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH", tmp_path / ".local" / "workflow-state.json")
    if DIST.exists():
        shutil.copytree(DIST, tmp_path / "apps" / "hotspot-desk" / "dist")
    pipeline = build_pipeline(tmp_path)
    app = create_app(hotspot_pipeline=pipeline, hotspot_launch=fake_launch,
                     hotspot_video_render=fake_video_render)
    value = TestClient(app)
    value.headers.update({"X-Org-Id": ORG, "X-Actor-Id": ACTOR})
    try:
        yield value, tmp_path
    finally:
        value.close()
        pipeline.close()


def run(value, *, platforms=None, key=None):
    payload = {"query": "AI 新模型"}
    if platforms is not None:
        payload["platforms"] = platforms
    return value.post("/internal/hotspots:run", json=payload,
                      headers={"Idempotency-Key": key or str(uuid4())})


def _multi_colour_png() -> str:
    import base64 as _b64
    import io as _io
    from PIL import Image as _Image
    image = _Image.new("RGB", (96, 120), "#f7efe3")
    for index, colour in enumerate(("#2563eb", "#112033", "#f4b183", "#67e8f9", "#e11d48", "#0f766e")):
        x = 4 + (index % 3) * 30
        y = 6 + (index // 3) * 56
        image.paste(_Image.new("RGB", (24, 40), colour), (x, y))
    buffer = _io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + _b64.b64encode(buffer.getvalue()).decode()


# A multi-colour PNG data URI with valid magic bytes (solid colour is rejected).
PNG_DATA_URI = _multi_colour_png()


def upload_cover(value, hotspot_id, platform="小红书", *, data_uri=PNG_DATA_URI,
                 source="operator_import", key=None):
    return value.post(f"/internal/hotspots/{hotspot_id}:cover",
                      json={"platform": platform, "data_uri": data_uri, "source": source},
                      headers={"Idempotency-Key": key or str(uuid4())})


def test_run_then_read_back(setup):
    value, _ = setup
    response = run(value, platforms=["小红书"])
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "complete"
    hotspot_id = data["candidate"]["id"]

    listing = value.get("/internal/hotspots")
    assert listing.status_code == 200
    assert listing.json()["data"]["items"][0]["id"] == hotspot_id

    detail = value.get(f"/internal/hotspots/{hotspot_id}")
    assert detail.status_code == 200
    body = detail.json()["data"]
    assert body["hotspot"]["id"] == hotspot_id
    assert body["panel"]["model_disclosure"] == "ai_panel_not_human_experts"
    assert body["score"]["hotspot"]["kind"] == "hotspot"
    assert body["draft"]["draft_id"] == "draft-x1"
    assert {row["speaker"] for row in body["evidence"]} == {"Alice"}


def test_run_requires_idempotency_key(setup):
    value, _ = setup
    response = value.post("/internal/hotspots:run", json={"query": "AI 新模型"})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] in {"INVALID_IDEMPOTENCY_KEY", "IDEMPOTENCY_KEY_REQUIRED"}


def test_unknown_hotspot_is_404(setup):
    value, _ = setup
    response = value.get(f"/internal/hotspots/{uuid4()}")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "HOTSPOT_NOT_FOUND"


def test_publish_prepares_draft_without_clicking(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
    cover = upload_cover(value, hotspot_id)
    assert cover.status_code == 200, cover.text
    response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                          json={"platform": "小红书", "account_key": "default"},
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["job_id"] == "job-1"
    assert data["auto_publish"] is False
    assert data["title"] == "标题"
    assert len(LAUNCH_CALLS) == 1
    assert LAUNCH_CALLS[0]["platform"] == "小红书"
    assert LAUNCH_CALLS[0]["account_key"] == "default"
    assert LAUNCH_CALLS[0]["auto_publish"] is not True
    assert LAUNCH_CALLS[0]["content"]["content_id"] == ""
    assert LAUNCH_CALLS[0]["content"]["hotspot_draft_id"] == "draft-x1"
    assert LAUNCH_CALLS[0]["content"]["cover_data_uri"] == PNG_DATA_URI
    assert LAUNCH_CALLS[0]["content"]["media_assets"][0]["data_uri"] == PNG_DATA_URI


def test_publish_expands_missing_variant_and_renders_douyin_video(setup):
    # The draft was generated for 小红书 only.  Publishing to 抖音 fills in the
    # missing 抖音 copy on demand, renders a vertical video from that copy, and
    # launches video mode.
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
    response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                          json={"platform": "抖音", "account_key": "default"},
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 200, response.text
    detail = value.get(f"/internal/hotspots/{hotspot_id}").json()["data"]
    assert "抖音" in detail["draft"]["platforms"]
    assert {v["platform"] for v in detail["draft"]["variants"]} == {"小红书", "抖音"}
    assert VIDEO_RENDER_CALLS and VIDEO_RENDER_CALLS[-1]["platform"] == "抖音"
    content = LAUNCH_CALLS[-1]["content"]
    assert content["content_mode"] == "video"
    assert content["video_path"].endswith(".mp4")
    assert content["video"]["video_path"] == content["video_path"]
    assert content["video"]["output_path"].endswith(".mp4")
    assert len(content["title"]) <= 30


def test_expand_route_adds_missing_platform_variant(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
    response = value.post(f"/internal/hotspots/{hotspot_id}:expand",
                          json={"platforms": ["抖音"]},
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["added"] == ["抖音"]
    assert {v["platform"] for v in data["draft"]["variants"]} == {"小红书", "抖音"}
    assert data["draft"]["draft_id"]
    # Existing variant is kept, not regenerated.
    xhs = next(v for v in data["draft"]["variants"] if v["platform"] == "小红书")
    assert xhs["body"] == "足够长的正文内容"


def test_publish_to_douyin_renders_video_from_draft(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["抖音"]).json()["data"]["candidate"]["id"]
    response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                          json={"platform": "抖音", "account_key": "default"},
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 200, response.text
    assert LAUNCH_CALLS and LAUNCH_CALLS[-1]["platform"] == "抖音"
    content = LAUNCH_CALLS[-1]["content"]
    assert content["content_mode"] == "video"
    assert content["video_path"].endswith(".mp4")
    assert content["title"] and content["body"]
    # The rendered video is stored on the draft, so a second publish reuses it.
    calls_before = len(VIDEO_RENDER_CALLS)
    second = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                        json={"platform": "抖音", "account_key": "default"},
                        headers={"Idempotency-Key": str(uuid4())})
    assert second.status_code == 200, second.text
    assert len(VIDEO_RENDER_CALLS) == calls_before
    assert LAUNCH_CALLS[-1]["content"]["video_path"] == content["video_path"]


def test_publish_is_idempotent_for_a_repeated_key(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
    assert upload_cover(value, hotspot_id).status_code == 200
    key = str(uuid4())
    body = {"platform": "小红书", "account_key": "default"}
    first = value.post(f"/internal/hotspots/{hotspot_id}:publish", json=body,
                       headers={"Idempotency-Key": key})
    second = value.post(f"/internal/hotspots/{hotspot_id}:publish", json=body,
                        headers={"Idempotency-Key": key})
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert second.json()["data"] == first.json()["data"]
    assert len(LAUNCH_CALLS) == 1


def test_publish_reuses_key_for_a_different_platform_is_a_conflict(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书", "抖音"]).json()["data"]["candidate"]["id"]
    assert upload_cover(value, hotspot_id).status_code == 200
    key = str(uuid4())
    first = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                       json={"platform": "小红书", "account_key": "default"},
                       headers={"Idempotency-Key": key})
    assert first.status_code == 200, first.text
    second = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                        json={"platform": "抖音", "account_key": "default"},
                        headers={"Idempotency-Key": key})
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_model_error_is_a_structured_502():
    class FailingPipeline:
        def run(self, **_kwargs):
            raise ModelError("MODEL_UNAVAILABLE", "transport failed")
        candidates = evidence = panels = scores = None
        def close(self):
            pass

    app = create_app(hotspot_pipeline=FailingPipeline(), hotspot_launch=fake_launch)
    value = TestClient(app)
    value.headers.update({"X-Org-Id": ORG, "X-Actor-Id": ACTOR})
    try:
        response = run(value)
    finally:
        value.close()
    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "MODEL_UNAVAILABLE"


def test_browser_launch_error_keeps_its_code(tmp_path):
    def failing_launch(platform, account_key, content, **options):
        raise BrowserLaunchError("BROWSER_VIDEO_REQUIRED", "需要视频文件")

    app = create_app(hotspot_pipeline=build_pipeline(tmp_path),
                     hotspot_launch=failing_launch)
    value = TestClient(app)
    value.headers.update({"X-Org-Id": ORG, "X-Actor-Id": ACTOR})
    try:
        hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
        assert upload_cover(value, hotspot_id).status_code == 200
        response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                              json={"platform": "小红书", "account_key": "default"},
                              headers={"Idempotency-Key": str(uuid4())})
    finally:
        value.close()
        app.state.hotspot_pipeline.close()
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "BROWSER_VIDEO_REQUIRED"


def test_default_dev_pipeline_shares_one_file_backed_database(tmp_path, monkeypatch):
    # No injected pipeline: exercise the composition root's dev default.
    monkeypatch.setenv("WORKFLOW_MODE", "development")
    monkeypatch.delenv("WORKFLOW_AUTH_REQUIRED", raising=False)
    monkeypatch.setattr("apps.api.main.PROJECT_ROOT", tmp_path)
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH",
                        tmp_path / ".local" / "workflow-state.json")
    app = create_app()
    pipeline = app.state.hotspot_pipeline
    try:
        paths = {pipeline.candidates._connection.execute("PRAGMA database_list").fetchone()[2],
                 pipeline.evidence._connection.execute("PRAGMA database_list").fetchone()[2]}
        assert paths == {str(tmp_path / ".local" / "hotspot-desk-dev.sqlite3")}
        # Same file means a row written by one service is visible to the other.
        discovered = pipeline.candidates.discover(
            org_id=ORG, actor_id=ACTOR, trace_id=str(uuid4()),
            idempotency_key=str(uuid4()),
            candidates=[{"title": "共享数据库", "summary": "推理提升 30%",
                         "category": "new_model",
                         "sources": [{"url": "https://f.test/a"}]}],
        )["candidates"][0]
        assert pipeline.candidates.get(org_id=ORG, hotspot_id=discovered["id"])["id"] == discovered["id"]
        assert pipeline.evidence.list(org_id=ORG, hotspot_id=discovered["id"]) == []
    finally:
        pipeline.close()


def test_publish_after_reject_is_a_conflict(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
    reject = value.post(f"/internal/hotspots/{hotspot_id}:reject",
                        json={"reason": "编辑部决定不追这条"},
                        headers={"Idempotency-Key": str(uuid4())})
    assert reject.status_code == 200, reject.text
    response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                          json={"platform": "小红书", "account_key": "default"},
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "CANDIDATE_TERMINAL"
    assert LAUNCH_CALLS == []


def test_same_origin_desk_post_passes_csrf_and_foreign_origin_is_rejected(tmp_path, monkeypatch):
    # The desk is served by the API process, so its mutations carry the API's
    # own Origin (TestClient's `http://testserver`).  CSRF is still enforced
    # independently by the token comparison.
    monkeypatch.setenv("WORKFLOW_MODE", "production")
    monkeypatch.setenv("WORKFLOW_WEB_ORIGIN", "http://127.0.0.1:18766")
    monkeypatch.setattr("apps.api.main.PROJECT_ROOT", tmp_path)
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH",
                        tmp_path / ".local" / "workflow-state.json")
    auth = ConsoleAuthStore(tmp_path / "auth.sqlite3")
    auth.create_user("owner", "synthetic hotspot password", ["owner"])
    pipeline = build_pipeline(tmp_path)
    app = create_app(console_auth_store=auth, hotspot_pipeline=pipeline,
                     hotspot_launch=fake_launch)
    value = TestClient(app)
    try:
        login = value.post("/internal/auth/login",
                           json={"username": "owner",
                                 "password": "synthetic hotspot password"},
                           headers={"Origin": "http://127.0.0.1:18766"})
        assert login.status_code == 200, login.text
        token = login.json()["data"]["csrf_token"]

        allowed = value.post("/internal/hotspots:run", json={"query": "AI 新模型"},
                             headers={"Origin": "http://testserver",
                                      "X-CSRF-Token": token,
                                      "Idempotency-Key": str(uuid4())})
        assert allowed.status_code == 200, allowed.text
        assert allowed.json()["data"]["status"] == "complete"

        hostile = value.post("/internal/hotspots:run", json={"query": "AI 新模型"},
                             headers={"Origin": "http://evil.example",
                                      "X-CSRF-Token": token,
                                      "Idempotency-Key": str(uuid4())})
        assert hostile.status_code == 403
        assert hostile.json()["detail"]["code"] == "CSRF_REJECTED"
    finally:
        value.close()
        pipeline.close()


def test_model_payload_keeps_only_contract_keys():
    from apps.api.main import _model_payload
    result = {"candidates": [], "source": "model", "model_used": True,
              "request_id": "x", "input_tokens": 1, "output_tokens": 1,
              "reported_usage": {}, "provider": "openai", "model": "m",
              "purpose": "hotspot_search"}
    assert _model_payload(result, ["candidates"]) == {"candidates": []}
    # A non-mapping result is passed through so the port keeps its contract.
    assert _model_payload("not-a-mapping", ["candidates"]) == "not-a-mapping"


def test_reject_requires_reason(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
    response = value.post(f"/internal/hotspots/{hotspot_id}:reject", json={},
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_HOTSPOT_COMMAND"


def test_static_desk_page_served(setup):
    if not DIST.exists():
        pytest.skip("apps/hotspot-desk/dist is built by Task 9")
    value, _ = setup
    response = value.get("/hotspot-desk/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "no-store" in response.headers["cache-control"]


def test_static_url_module_served(setup):
    if not (DIST / "url.js").exists():
        pytest.skip("apps/hotspot-desk/dist is built by Task 9")
    value, _ = setup
    response = value.get("/hotspot-desk/url.js")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/javascript")
    assert "safeHttpUrl" in response.text
    assert response.headers["content-security-policy"] == (
        "default-src 'self'; object-src 'none'; base-uri 'none'; "
        "frame-ancestors 'none'; form-action 'self'"
    )


def test_cover_import_rejects_placeholder_svg_and_unknown_source(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
    svg = "data:image/svg+xml;charset=utf-8,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%3E%3C%2Fsvg%3E"
    response = upload_cover(value, hotspot_id, data_uri=svg)
    assert response.status_code == 400
    assert response.json()["detail"]["code"] in {"INVALID_MEDIA", "INVALID_HOTSPOT_COMMAND"}
    response = upload_cover(value, hotspot_id, source="elsewhere")
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_MEDIA"


def test_publish_without_imported_cover_generates_a_topic_illustration(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
    response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                          json={"platform": "小红书", "account_key": "default"},
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 200, response.text
    assert len(LAUNCH_CALLS) == 1
    content = LAUNCH_CALLS[0]["content"]
    assert content["cover_data_uri"].startswith("data:image/png;base64,")
    # The generated illustration is stored on the draft and is not flat.
    detail = value.get(f"/internal/hotspots/{hotspot_id}").json()["data"]
    covers = [a for a in (detail["draft"].get("media_assets") or [])
              if a.get("platform") == "小红书" and a.get("source") != "placeholder_svg"]
    assert covers and covers[0]["source"] == "auto_illustration"
    from modules.hotspot.media import validate_cover_data_uri
    validated = validate_cover_data_uri(covers[0]["data_uri"])
    assert validated["mime_type"] == "image/png"


def test_operation_blocked_from_launch_is_a_structured_conflict(tmp_path):
    from modules.operations.account_health import OperationBlocked

    def blocked_launch(platform, account_key, content, **options):
        raise OperationBlocked("浏览器显示登录页")

    app = create_app(hotspot_pipeline=build_pipeline(tmp_path),
                     hotspot_launch=blocked_launch)
    value = TestClient(app)
    value.headers.update({"X-Org-Id": ORG, "X-Actor-Id": ACTOR})
    try:
        hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
        assert upload_cover(value, hotspot_id).status_code == 200
        response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                              json={"platform": "小红书", "account_key": "default"},
                              headers={"Idempotency-Key": str(uuid4())})
    finally:
        value.close()
        app.state.hotspot_pipeline.close()
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "OPERATION_BLOCKED"
    assert "浏览器显示登录页" in detail["message"]


def test_open_account_window_targets_home_and_never_publishes(setup):
    value, _ = setup
    response = value.post("/internal/hotspots/accounts/default:open",
                          json={"platform": "小红书"},
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 200, response.text
    assert response.json()["data"]["job_id"] == "job-1"
    assert len(LAUNCH_CALLS) == 1
    assert LAUNCH_CALLS[0]["target"] == "home"
    assert LAUNCH_CALLS[0]["auto_publish"] is not True
    assert LAUNCH_CALLS[0]["content"] == {}


def test_publish_body_has_no_appendix_or_source_footer(setup):
    value, _ = setup
    hotspot_id = run(value, platforms=["小红书"]).json()["data"]["candidate"]["id"]
    # The fake draft stores a body carrying an old-style appendix; publish must
    # strip it even if a stored draft still has one.
    detail = value.get(f"/internal/hotspots/{hotspot_id}").json()["data"]
    draft = detail["draft"]
    draft["variants"][0]["body"] = (
        "正文第一段。\n\n"
        "## 专家观点（逐字引用，附原文链接）\n\n"
        "- Alice：这是范式转变\n  原文：https://f.test/q\n\n"
        "## 编辑部圆桌（AI 生成，非真实专家）\n\n共识：值得写\n分歧（critic）：未复现\n\n"
        "来源：OpenAI\nhttps://f.test/a"
    )
    from modules.hotspot.pipeline import HotspotPipeline
    pipeline = value.app.state.hotspot_pipeline
    pipeline.candidates.save_draft(org_id=ORG, hotspot_id=hotspot_id, draft=draft)
    response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                          json={"platform": "小红书", "account_key": "default"},
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 200, response.text
    body = LAUNCH_CALLS[-1]["content"]["body"]
    assert body.startswith("正文第一段。")
    for marker in ("专家观点", "编辑部圆桌", "AI 生成", "非真实专家", "来源：", "原文：", "https://"):
        assert marker not in body
