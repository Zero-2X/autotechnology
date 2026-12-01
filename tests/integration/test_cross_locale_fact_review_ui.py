import asyncio
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web-console/src"


def test_fact_review_selection_display_failure_and_mobile_layout():
    brief_id = "00000000-0000-4000-8000-000000000701"
    source_quote = "Synthetic source quote that must not be shown in the model result."
    review = {
        "review_id": "00000000-0000-4000-8000-000000000702", "status": "needs_human_review",
        "brief_id": brief_id, "brief_content_hash": "a" * 64, "review_input_hash": "b" * 64,
        "needs_human_review": True, "decision": "review_only", "approved": False, "published": False,
        "variants": [{"platform": "X", "locale": "en-US", "claims": [{
            "claim_key": "claim-1", "status": "qualified", "explanation": "Scope is narrower in this copy.",
            "variant_excerpt": "The test shows a failure boundary.",
        }], "unmapped_assertions": [{"assertion": "results arrive instantly", "reason": "This timing assertion is not in the approved Claim pack."}]}],
    }
    calls = []

    async def exercise():
        async with async_playwright() as runtime:
            browser = await runtime.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
            policy = {"automation_controls": {"continuous_publish_enabled": False, "review_mode": "manual"}, "accounts": {}}
            state = {"tasks": [], "accounts": [{"id": "fixture-account", "platform": "X", "name": "Synthetic",
                "handle": "@fixture", "owner": "Synthetic", "locale": "en-US", "topics": "AI", "status": "pending",
                "posts": "0", "health": "Synthetic"}], "contents": [], "inbox": [],
                "settings": {"apiBase": "http://fixture.test", "runMode": "manual_export", "toggles": {}}}
            html = (WEB / "index.html").read_text(encoding="utf-8")
            html = re.sub(r"const XHS_ACCOUNT=\{[^;]+;", "const XHS_ACCOUNT=" + json.dumps({
                "id": "fixture-xhs", "platform": "小红书", "name": "Synthetic XHS", "handle": "@xhs",
                "owner": "Synthetic", "locale": "zh-CN", "topics": "AI", "posts": "0",
            }, ensure_ascii=False) + ";", html, count=1)

            async def route(request):
                parsed = urlsplit(request.request.url)
                path = parsed.path
                method = request.request.method
                if parsed.hostname == "fixture.test" and path == "/":
                    await request.fulfill(body=html, content_type="text/html")
                    return
                if parsed.hostname == "fixture.test" and path.startswith("/assets/"):
                    asset = WEB / path.lstrip("/")
                    if asset.is_file():
                        await request.fulfill(path=str(asset))
                        return
                calls.append((method, path, parsed.hostname, request.request.post_data_json if method == "POST" and request.request.post_data else None))
                if parsed.hostname not in {"fixture.test", "127.0.0.1", "localhost"}:
                    await request.abort("blockedbyclient")
                    return
                if path == "/internal/auth/session":
                    data = {"authentication_required": False, "authenticated": False}
                elif path == "/internal/console/state" and method == "PUT":
                    saved = request.request.post_data_json.get("state", {})
                    state.clear()
                    state.update(saved)
                    data = {"state": state, "revision": "fixture-next"}
                elif path == "/internal/console/state":
                    data = {"state": state, "revision": "fixture-revision"}
                elif path == "/internal/operations/policy":
                    data = policy
                elif path == "/internal/operations/account-health":
                    data = {"accounts": [], "status": "synthetic"}
                elif path == "/internal/operations/browser-recovery":
                    data = {"records": []}
                elif path == "/internal/content/queue":
                    data = {"items": [], "controls": policy["automation_controls"]}
                elif path == "/internal/topic-briefs":
                    data = {"items": [{"id": brief_id, "status": "approved", "grounding_content_hash": "a" * 64,
                        "grounding_snapshot": {"claims": [{"claim_key": "claim-1"}]},
                        "claim_specs": [{"statement": "The test shows a failure boundary."}], "locales": ["en-US"]}],
                        "total": 1, "offset": 0, "limit": 100}
                elif path == "/internal/content/studio:fact-review" and method == "POST":
                    if getattr(route, "fail_review", False):
                        await request.fulfill(status=503, json={"detail": {"message": "复核模型暂不可用"}})
                        return
                    assert request.request.post_data_json["topic_brief_id"] == brief_id
                    data = review
                else:
                    data = {}
                await request.fulfill(json={"data": data, "status": "ok"})

            await page.route("**/*", route)
            try:
                await page.goto("http://fixture.test/")
                await page.wait_for_function("window.__workspaceNavigation && window.__consoleCan !== undefined && document.querySelector('#view-content')")
                await page.evaluate("document.querySelector('#newContentBtn').click()")
                await page.locator("#studioFactBrief").wait_for()
                await page.wait_for_function("document.querySelector('#studioFactBrief').options.length===2")
                await page.locator("#studioFactBrief").select_option(brief_id)
                await page.set_viewport_size({"width": 390, "height": 844})
                await page.locator("#studioFactBrief").scroll_into_view_if_needed()
                await page.screenshot(path=str(ROOT / ".local/quality-pilot/browser-c07/fact-review-modal-mobile.png"), full_page=True)
                await page.set_viewport_size({"width": 1440, "height": 1000})
                result = await page.evaluate("""async ({briefId}) => window.reviewStudioFacts({
                    topic_brief_id: briefId, language: 'en-US', variants: [{platform:'X', locale:'en-US', title:'Test',
                    body:'The test shows a failure boundary.', hashtags:[], cta:''}]
                })""", {"briefId": brief_id})
                assert result["decision"] == "review_only"
                assert result["approved"] is False
                assert not any(source_quote in json.dumps(item) for item in result.values())
                await page.locator("#closeModal").click()
                await page.evaluate("""review => {
                    state.contents.unshift({id:'fact-review-card',title:'Synthetic fact review',status:'review',
                      account:'Synthetic',accountId:'fixture-account',body:'Synthetic draft.',
                      variants:[{platform:'X',locale:'en-US',title:'Test',body:'The test shows a failure boundary.'},
                        {platform:'YouTube',locale:'en-US',title:'Test video',body:'A synthetic video description.'}],
                      factConsistencyReview:review});
                    showView('content');renderAll();
                }""", result)
                card = page.locator('[data-content-id="fact-review-card"]')
                await card.locator('.content-card-tools>summary').click()
                await card.locator('.terminology-card-review>summary').filter(has_text='事实一致性').click()
                assert "事实一致性 · 2 项待查看" in await card.inner_text()
                assert "AI 辅助对照不代表事实已证实" in await card.inner_text()
                assert "results arrive instantly" in await card.inner_text()
                assert source_quote not in await card.inner_text()
                await card.locator("[data-video-assets]").evaluate("element=>element.click()")
                await page.locator('[data-video-field="path"]').fill("D:\\synthetic\\c07-clip.mp4")
                await page.locator("#confirmModal").click()
                await page.wait_for_function("state.contents.find(item=>item.id==='fact-review-card').factConsistencyReview.status==='stale'")
                assert "事实一致性 · 结果已过期" in await card.inner_text()

                before = await page.evaluate("JSON.stringify(state.contents)")
                route.fail_review = True
                await page.evaluate("""async ({briefId}) => {
                    try { await window.reviewStudioFacts({topic_brief_id: briefId, language:'en-US', variants:[
                      {platform:'X',locale:'en-US',title:'Test',body:'Draft remains available.',hashtags:[],cta:''}
                    ]}); } catch (_) {}
                }""", {"briefId": brief_id})
                assert await page.evaluate("JSON.stringify(state.contents)") == before
                await page.set_viewport_size({"width": 390, "height": 844})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert await card.evaluate("e=>e.scrollWidth<=e.clientWidth")
                await page.screenshot(path=str(ROOT / ".local/quality-pilot/browser-c07/fact-review-content-mobile.png"), full_page=True)
                assert not any(host not in {"fixture.test", "127.0.0.1", "localhost"} for _, _, host, _ in calls)
                assert not any(method == "POST" and ("publish" in path or "reply" in path or "translate" in path) for method, path, _, _ in calls)
            finally:
                await browser.close()

    (ROOT / ".local/quality-pilot/browser-c07").mkdir(parents=True, exist_ok=True)
    asyncio.run(exercise())
