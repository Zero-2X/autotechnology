import asyncio
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web-console/src"


def test_draft_revision_timeline_is_readable_on_desktop_and_mobile():
    calls = []
    state = {
        "tasks": [], "accounts": [{"id": "account-x", "platform": "X", "name": "Synthetic",
            "handle": "@fixture", "owner": "Synthetic", "locale": "en-US", "topics": "AI",
            "status": "pending", "posts": "0", "health": "Synthetic"}],
        "contents": [{"id": "draft-c11-ui", "status": "review", "title": "Updated title", "body": "Current body",
            "account": "Synthetic", "accountId": "account-x", "pillar": "AI Engineering", "version": "v1",
            "updated": "now", "variants": [{"platform": "X", "title": "Updated title", "body": "Current variant"}],
            "editorialRevision": {"revisionNo": 2, "snapshotHash": "b" * 64, "revisionHash": "c" * 64}}],
        "inbox": [], "settings": {"apiBase": "http://fixture.test", "runMode": "manual_export", "toggles": {}},
    }
    history = {"draftId": "draft-c11-ui", "revisions": [
        {"draftId": "draft-c11-ui", "revisionNo": 2, "event": "edited", "createdAt": "2026-11-03T02:00:00Z",
         "actorId": "editor-1", "snapshotHash": "b" * 64, "previousRevisionHash": "a" * 64, "revisionHash": "c" * 64,
         "snapshot": {"title": "Updated title", "body": "Current body"},
         "changes": [{"path": "title", "before_exists": True, "after_exists": True, "before": "Original title", "after": "Updated title"},
                     {"path": "body", "before_exists": True, "after_exists": True, "before": "Old body", "after": "Current body"}]},
        {"draftId": "draft-c11-ui", "revisionNo": 1, "event": "created", "createdAt": "2026-11-03T01:00:00Z",
         "actorId": "editor-1", "snapshotHash": "a" * 64, "previousRevisionHash": None, "revisionHash": "a" * 64,
         "snapshot": {"title": "Original title", "body": "Old body"},
         "changes": [{"path": "title", "before_exists": False, "after_exists": True, "before": None, "after": "Original title"}]},
    ]}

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
                elif path == "/internal/content/drafts/draft-c11-ui/revisions": data = history
                elif path == "/internal/operations/policy": data = {"automation_controls": {"continuous_publish_enabled": False, "review_mode": "manual"}, "accounts": {}}
                elif path == "/internal/operations/account-health": data = {"accounts": [], "status": "synthetic"}
                elif path == "/internal/operations/browser-recovery": data = {"records": []}
                elif path == "/internal/content/queue": data = {"items": [], "controls": {"continuous_publish_enabled": False, "review_mode": "manual"}}
                elif path == "/internal/terminology/glossaries": data = []
                else: data = {}
                await request.fulfill(json={"data": data, "status": "ok"})

            await page.route("**/*", route)
            try:
                page_errors = []
                page.on("pageerror", lambda error: page_errors.append(str(error)))
                await page.goto("http://fixture.test/")
                await page.wait_for_function("window.__workspaceNavigation && document.querySelector('#view-content')")
                await page.wait_for_function("serverStateLoaded===true")
                await page.evaluate("showView('content');renderAll()")
                await page.wait_for_function("document.querySelector('#contentGrid')?.children.length>0", timeout=5000)
                assert await page.locator('#contentGrid .content-card').count() == 1, await page.locator('#contentGrid').inner_html()
                await page.locator('#contentGrid .content-card-tools summary').click()
                await page.locator('[data-content-revisions="draft-c11-ui"]').click()
                await page.locator('#studioRevisionLayer .studio-revision-entry').first.wait_for()
                text = await page.locator('#studioRevisionLayer').inner_text()
                assert "v2" in text and "v1" in text
                assert "Original title" in text and "Updated title" in text
                assert "Old body" in text and "Current body" in text
                assert await page.locator('#studioRevisionLayer .studio-revision-entry').count() == 2

                await page.set_viewport_size({"width": 390, "height": 844})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert await page.locator('.studio-revision-dialog').evaluate("node=>node.scrollWidth<=node.clientWidth")
                assert all(host in {"fixture.test", "127.0.0.1", "localhost"} for _, _, host in calls)
                assert not any(method == "POST" and ("publish" in path or "reply" in path) for method, path, _ in calls)
                assert not page_errors, page_errors
            finally:
                await browser.close()

    asyncio.run(exercise())
