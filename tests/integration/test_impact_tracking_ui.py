import asyncio
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web-console/src"


def test_impact_tracker_create_case_and_mobile_layout():
    calls = []
    state = {
        "tasks": [], "accounts": [{"id": "account-x", "platform": "X", "name": "Synthetic",
            "handle": "@fixture", "owner": "Synthetic", "locale": "en-US", "topics": "AI",
            "status": "pending", "posts": "0", "health": "Synthetic"}],
        "contents": [{"id": "draft-ui", "status": "review", "title": "Linked synthetic draft", "body": "Draft body",
            "account": "Synthetic", "accountId": "account-x", "pillar": "AI", "version": "v1", "updated": "now"}],
        "inbox": [], "settings": {"apiBase": "http://fixture.test", "runMode": "manual_export", "toggles": {}},
    }
    source = {"source": {"id": "source-ui", "canonical_url": "https://example.test/source"},
        "snapshot": {"id": "snapshot-ui", "status": "revoked", "content_hash": "a" * 64},
        "material": {"title": "Synthetic source", "author": "Synthetic", "language": "en-US"}}
    case = {"id": "case-ui", "source_snapshot_id": "snapshot-ui", "source": {"title": "Synthetic source",
        "snapshot_status": "revoked", "snapshot_hash": "a" * 64}, "issue_type": "correction", "reason": "Synthetic correction notice",
        "created_at": "2026-11-03T02:00:00Z", "created_by": "reviewer-1", "status": "open",
        "latest_scan": {"sequence": 1, "created_at": "2026-11-03T02:00:00Z", "scan_hash": "b" * 64,
            "scanned_content_count": 1, "warnings": [], "complete": True},
        "scan_history": [{"sequence": 1, "created_at": "2026-11-03T02:00:00Z", "scan_hash": "b" * 64, "item_count": 1, "complete": True}],
        "items": [{"item_id": "draft:111111111111111111111111", "item_type": "draft", "content_id": "draft-ui",
            "title": "Linked synthetic draft", "content_status": "review", "match_basis": ["current_source_record"],
            "reference_ids": ["snapshot-ui"], "revision_nos": [], "deliveries": [], "resolution": None,
            "resolution_history": []}]}

    async def exercise():
        async with async_playwright() as runtime:
            browser = await runtime.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
            html = (WEB / "index.html").read_text(encoding="utf-8")
            html = re.sub(r"const XHS_ACCOUNT=\{[^;]+;", "const XHS_ACCOUNT=" + json.dumps({
                "id": "fixture-xhs", "platform": "小红书", "name": "Synthetic XHS", "handle": "@xhs",
                "owner": "Synthetic", "locale": "zh-CN", "topics": "AI", "posts": "0",
            }, ensure_ascii=False) + ";", html, count=1)

            async def route(request):
                parsed = urlsplit(request.request.url)
                path, method = parsed.path, request.request.method
                if parsed.hostname == "fixture.test" and path == "/":
                    await request.fulfill(body=html, content_type="text/html"); return
                if parsed.hostname == "fixture.test" and path.startswith("/assets/"):
                    asset = WEB / path.lstrip("/")
                    if asset.is_file(): await request.fulfill(path=str(asset)); return
                calls.append((method, path, parsed.hostname))
                if parsed.hostname not in {"fixture.test", "127.0.0.1", "localhost"}:
                    await request.abort("blockedbyclient"); return
                if path == "/internal/auth/session": data = {"authentication_required": False, "authenticated": False}
                elif path == "/internal/console/state": data = {"state": state, "revision": "fixture-revision"}
                elif path == "/internal/content/sources": data = {"items": [source], "total": 1}
                elif path == "/internal/content/impact-tracking/cases" and method == "GET": data = {"items": [case] if any(row[0] == "POST" and row[1] == path for row in calls) else []}
                elif path == "/internal/content/impact-tracking/cases" and method == "POST": data = case
                elif path == "/internal/operations/policy": data = {"automation_controls": {"continuous_publish_enabled": False, "review_mode": "manual"}, "accounts": {}}
                elif path == "/internal/operations/account-health": data = {"accounts": [], "status": "synthetic"}
                elif path == "/internal/operations/browser-recovery": data = {"records": []}
                elif path == "/internal/content/queue": data = {"items": [], "controls": {"continuous_publish_enabled": False, "review_mode": "manual"}}
                elif path == "/internal/terminology/glossaries": data = []
                else: data = {}
                await request.fulfill(json={"data": data, "status": "ok"})

            await page.route("**/*", route)
            try:
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                await page.goto("http://fixture.test/")
                await page.wait_for_function("window.__workspaceNavigation && document.querySelector('#view-content')")
                await page.wait_for_function("serverStateLoaded===true")
                await page.evaluate("showView('content');renderAll()")
                await page.locator("#contentImpactPanel").wait_for()
                await page.locator("[data-impact-source-select]").select_option("snapshot-ui")
                await page.locator("[data-impact-create] [name='issue_type']").select_option("correction")
                await page.locator("[data-impact-create] [name='reason']").fill("Synthetic correction notice")
                await page.locator("[data-impact-create] [type='submit']").click()
                await page.locator("[data-impact-detail] h3").wait_for()
                assert "Synthetic source" in await page.locator("[data-impact-detail]").inner_text()
                assert "Linked synthetic draft" in await page.locator("[data-impact-detail]").inner_text()

                await page.evaluate("showView('sources')")
                await page.locator("[data-source-track-impact]").wait_for()
                await page.locator("[data-source-track-impact]").click()
                await page.wait_for_function("document.querySelector('#view-content')?.classList.contains('active')")
                assert await page.locator("#contentImpactPanel [name='source_snapshot_id']").input_value()=="snapshot-ui"

                await page.set_viewport_size({"width": 390, "height": 844})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert await page.locator("#contentImpactPanel").evaluate("node=>node.scrollWidth<=node.clientWidth")
                assert not any(method == "POST" and ("/publish" in path or "reply" in path) for method, path, _ in calls)
                assert not errors, errors
            finally:
                await browser.close()

    asyncio.run(exercise())
