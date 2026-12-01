"""Exercise the real console ImageGen import path against local synthetic routes."""
import asyncio
import base64
from copy import deepcopy
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web-console/src"
PNG_FIXTURE = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/XxoAAAAASUVORK5CYII="
)


def _content(content_id, platform="X"):
    variant = {"platform": platform, "title": "Synthetic image import", "body": "Fixture only."}
    if platform in {"抖音", "YouTube", "TikTok"}:
        variant["video"] = {"mime_type": "video/mp4"}
    return {
        "id": content_id,
        "title": "Synthetic image import",
        "account": "Synthetic account",
        "accountId": "account-x" if platform == "X" else "account-xhs",
        "status": "ready",
        "approval": {"reviewedAt": "synthetic-review", "platforms": [platform]},
        "updated": "synthetic",
        "body": "This fixture never reaches a platform.",
        "variants": [variant],
        "imageRequests": [{
            "request_id": f"imgreq-{content_id}",
            "platform": platform,
            "tool": "codex_builtin_imagegen",
            "preferred_model": "gpt-image-2.5-flare",
            "model_confirmed": False,
            "status": "pending",
            "prompt": "Synthetic image import fixture",
        }],
        "mediaAssets": [],
    }


def test_console_image_import_tracks_provenance_and_rolls_back_failures():
    state_store = {
        "state": {
            "tasks": [],
            "accounts": [
                {"id": "account-x", "platform": "X", "name": "Synthetic account", "handle": "@synthetic", "owner": "test", "locale": "en-US", "topics": "testing", "status": "pending", "posts": "0", "health": "synthetic"},
                {"id": "account-xhs", "platform": "小红书", "name": "Synthetic XHS", "handle": "@synthetic-xhs", "owner": "test", "locale": "zh-CN", "topics": "testing", "status": "pending", "posts": "0", "health": "synthetic"},
            ],
            "contents": [_content("content-good"), _content("content-fail"), _content("content-manifest", "小红书"), _content("content-video", "TikTok")],
            "inbox": [],
            "settings": {"apiBase": "http://localhost", "runMode": "manual_export", "toggles": {}},
        },
        "revision": "synthetic-revision-1",
    }
    fail_next_write = {"value": False}
    writes = []
    forbidden = []
    video_calls = []
    html = (WEB / "index.html").read_text(encoding="utf-8")

    async def exercise():
        async with async_playwright() as runtime:
            browser = await runtime.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1365, "height": 900})

            async def route(request):
                parsed = urlsplit(request.request.url)
                host, path = parsed.hostname, unquote(parsed.path)
                if host not in {"localhost", "127.0.0.1"}:
                    forbidden.append(request.request.url)
                    await request.abort("blockedbyclient")
                    return
                if path == "/":
                    await request.fulfill(body=html, content_type="text/html")
                    return
                if path.startswith("/assets/"):
                    local_asset = WEB / path.removeprefix("/")
                    if local_asset.is_file():
                        await request.fulfill(path=str(local_asset))
                        return
                    await request.fulfill(status=404, body="not found")
                    return
                if path.startswith("/internal/platforms/") or path.startswith("/internal/xhs/"):
                    if request.request.method not in {"GET", "HEAD"}:
                        forbidden.append(f"{request.request.method} {path}")
                    await request.fulfill(status=409, json={"detail": {"message": "publishing must not be called"}})
                    return
                if path == "/internal/auth/session":
                    data = {"authentication_required": False, "authenticated": False}
                elif path == "/internal/console/state" and request.request.method == "GET":
                    data = deepcopy(state_store)
                elif path == "/internal/console/state" and request.request.method == "PUT":
                    if fail_next_write["value"]:
                        fail_next_write["value"] = False
                        await request.fulfill(status=503, json={"detail": {"message": "synthetic sync failure"}})
                        return
                    payload = request.request.post_data_json
                    writes.append(deepcopy(payload["state"]))
                    state_store["state"] = deepcopy(payload["state"])
                    state_store["revision"] = f"synthetic-revision-{len(writes) + 1}"
                    data = deepcopy(state_store)
                elif path == "/internal/content/studio:assemble-video" and request.request.method == "POST":
                    video_calls.append(request.request.post_data_json)
                    data = {"output_path": "C:/local/failed-quality-video.mp4", "technical_qa": {
                        "status": "failed", "observed": {"width": 1080, "height": 1920, "frame_rate": 24},
                        "findings": [{"code": "VIDEO_PROFILE_MISMATCH"}],
                    }}
                elif path.startswith("/internal/terminology/glossaries"):
                    data = []
                else:
                    data = {}
                await request.fulfill(json={"data": data, "status": "ok"})

            await page.route("**/*", route)
            page_errors = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            try:
                await page.goto("http://localhost/")
                assert await page.evaluate("window.isSecureContext") is True
                await page.locator(".nav-btn[data-view='content']").click()
                await page.locator('[data-content-id="content-good"]').wait_for()
                assert await page.locator("input[type=file][accept='image/png,image/jpeg,image/webp']").count() == 1

                async def open_manual_import(content_id, filename, mime, raw):
                    card = page.locator(f'[data-content-id="{content_id}"]')
                    details = card.locator(".content-card-tools")
                    if not await details.evaluate("element => element.open"):
                        await details.locator("summary").click()
                        await page.evaluate("document.querySelector('#toast')?.classList.remove('show')")
                    await card.locator("[data-content-media]").click()
                    await page.locator("input[type=file][accept='image/png,image/jpeg,image/webp']").set_input_files({
                        "name": filename, "mimeType": mime, "buffer": raw,
                    })
                    await page.locator("[data-image-provenance='codex_builtin_imagegen']").click()

                await open_manual_import("content-good", "codex-output.png", "image/png", PNG_FIXTURE)
                await page.locator('[data-content-id="content-good"] .studio-note').filter(has_text="已导入 1").wait_for()
                imported = state_store["state"]["contents"][0]
                imported_asset = imported["mediaAssets"][0]
                assert imported["status"] == "review" and "approval" not in imported
                assert imported["imageRequests"][0]["status"] == "imported"
                assert imported["imageRequests"][0]["imported_asset_id"] == imported_asset["asset_id"]
                assert imported_asset["image_request_id"] == "imgreq-content-good"
                assert imported_asset["source"] == "codex_builtin_imagegen"
                assert imported_asset["source_attestation"] == "operator_declared_codex_builtin_imagegen"
                assert imported_asset["source_verified"] is False and imported_asset["model_confirmed"] is False
                assert len(imported_asset["source_sha256"]) == 64 and len(imported_asset["sha256"]) == 64
                first_asset_id = imported_asset["asset_id"]
                writes_after_import = len(writes)

                await open_manual_import("content-good", "fake.png", "image/png", b"not a raster image")
                await page.locator("#toast").get_by_text("仅接受真实 PNG", exact=False).wait_for()
                assert len(writes) == writes_after_import
                assert state_store["state"]["contents"][0]["mediaAssets"][0]["asset_id"] == first_asset_id

                await open_manual_import("content-good", "misdeclared.jpg", "image/jpeg", PNG_FIXTURE)
                await page.locator("#toast").get_by_text("声明格式", exact=False).wait_for()
                assert len(writes) == writes_after_import
                assert state_store["state"]["contents"][0]["mediaAssets"][0]["asset_id"] == first_asset_id

                await open_manual_import("content-good", "too-large.png", "image/png", b"x" * (12 * 1024 * 1024 + 1))
                await page.locator("#toast").get_by_text("超过 12 MB", exact=False).wait_for()
                assert len(writes) == writes_after_import
                assert state_store["state"]["contents"][0]["mediaAssets"][0]["asset_id"] == first_asset_id

                fail_next_write["value"] = True
                await open_manual_import("content-fail", "sync-fail.png", "image/png", PNG_FIXTURE)
                await page.locator("#toast").get_by_text("图片未能同步到后台", exact=False).wait_for()
                page.once('dialog',lambda dialog:dialog.accept())
                await page.reload()
                # U11 preserves pending edits across reloads. Explicitly review
                # and load the backend before asserting the saved rollback.
                await page.wait_for_function('serverStateLoaded || stateSyncConflict')
                if await page.evaluate('stateSyncConflict'):
                    await page.locator('#workspaceStateBanner [data-state-compare]').click()
                    await page.wait_for_function("document.querySelector('[data-review-apply]')?.disabled===false")
                    page.once('dialog',lambda dialog:dialog.accept())
                    await page.locator('[data-review-apply]').click()
                    await page.wait_for_function('serverStateLoaded && !stateSyncConflict')
                await page.locator(".nav-btn[data-view='content']").click()
                await page.locator('[data-content-id="content-fail"]').wait_for()
                failed = next(row for row in state_store["state"]["contents"] if row["id"] == "content-fail")
                assert failed["status"] == "ready" and failed["approval"]["reviewedAt"] == "synthetic-review"
                assert failed["imageRequests"][0]["status"] == "pending" and not failed["mediaAssets"]

                await page.locator('[data-content-id="content-manifest"] .content-card-tools summary').click()
                await page.locator('[data-content-workspace-select="content-manifest"]').click()
                manifest_asset_id = "rag-retrieval-traceability-portrait"
                await page.locator(f'[data-content-workspace-asset-id="{manifest_asset_id}"]').wait_for()
                await page.locator(f'[data-content-workspace-asset-id="{manifest_asset_id}"]').click()
                await page.get_by_text("已核验并导入", exact=False).wait_for()
                manifest_import = next(row for row in state_store["state"]["contents"] if row["id"] == "content-manifest")
                manifest_media = manifest_import["mediaAssets"][0]
                assert manifest_media["manifest_integrity_verified"] is True
                assert manifest_media["manifest_asset_id"] == manifest_asset_id
                assert manifest_media["source_verified"] is False and manifest_media["model_confirmed"] is False
                assert manifest_import["imageRequests"][0]["status"] == "imported"

                video_card = page.locator('[data-content-id="content-video"]')
                tools = video_card.locator(".content-card-tools")
                if not await tools.evaluate("element => element.open"):
                    await tools.locator("summary").click()
                await video_card.locator("[data-video-assets]").click()
                await page.locator("[data-compose-video]").click()
                await page.locator("[data-video-qa-status]").get_by_text("VIDEO_PROFILE_MISMATCH", exact=False).wait_for()
                assert len(video_calls) == 1
                assert await page.locator('[data-video-field="path"]').input_value() == ""
                assert not forbidden
                assert not page_errors, page_errors
            finally:
                await browser.close()

    asyncio.run(exercise())
