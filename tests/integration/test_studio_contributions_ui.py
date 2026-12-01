import asyncio
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web-console/src"


def test_contribution_record_form_history_edit_stale_and_mobile_layout():
    brief_id = "00000000-0000-4000-8000-000000000801"
    source_id = "00000000-0000-4000-8000-000000000802"
    records = []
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
            brief = {"id": brief_id, "org_id": "fixture-org", "status": "approved", "version_no": 2,
                "grounding_content_hash": "a" * 64, "locales": ["en-US"],
                "claim_specs": [{"claim_key": "claim-1", "statement": "Synthetic bounded claim."}],
                "grounding_snapshot": {"claims": [{"claim_key": "claim-1"}], "evidence": [{
                    "claim_key": "claim-1", "source_snapshot_id": source_id,
                }]}}
            html = (WEB / "index.html").read_text(encoding="utf-8")
            html = re.sub(r"const XHS_ACCOUNT=\{[^;]+;", "const XHS_ACCOUNT=" + json.dumps({
                "id": "fixture-xhs", "platform": "小红书", "name": "Synthetic XHS", "handle": "@xhs",
                "owner": "Synthetic", "locale": "zh-CN", "topics": "AI", "posts": "0",
            }, ensure_ascii=False) + ";", html, count=1)

            async def route(request):
                parsed = urlsplit(request.request.url)
                path, method = parsed.path, request.request.method
                if parsed.hostname == "fixture.test" and path == "/":
                    await request.fulfill(body=html, content_type="text/html")
                    return
                if parsed.hostname == "fixture.test" and path.startswith("/assets/"):
                    asset = WEB / path.lstrip("/")
                    if asset.is_file():
                        await request.fulfill(path=str(asset))
                        return
                data = None
                post_data = request.request.post_data_json if method == "POST" and request.request.post_data else None
                calls.append((method, path, parsed.hostname, post_data))
                if parsed.hostname not in {"fixture.test", "127.0.0.1", "localhost"}:
                    await request.abort("blockedbyclient")
                    return
                if path == "/internal/auth/session":
                    data = {"authentication_required": False, "authenticated": False}
                elif path == "/internal/console/state" and method == "PUT":
                    saved = post_data.get("state", post_data) if isinstance(post_data, dict) else {}
                    state.clear(); state.update(saved)
                    data = {"revision": "fixture-next-revision"}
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
                elif path == f"/internal/topic-briefs/{brief_id}":
                    data = {"brief": brief}
                elif path == "/internal/content/studio/contributions" and method == "GET":
                    data = {"records": list(records)}
                elif path == "/internal/content/studio:contributions" and method == "POST":
                    assert post_data["topic_brief_id"] == brief_id
                    assert post_data["claim_keys"] == ["claim-1"]
                    assert post_data["variant"]["body"] == "A synthetic draft variant."
                    record = {
                        "id": "00000000-0000-4000-8000-000000000803", "org_id": "fixture-org",
                        "draft_id": "draft-c08", "topic_brief_id": brief_id, "brief_version_no": 2,
                        "grounding_content_hash": "a" * 64, "platform": "X", "locale": "en-US",
                        "variant_hash": "b" * 64, "contribution_kind": post_data["contribution_kind"],
                        "authoring_mode": post_data["authoring_mode"], "description": post_data["description"],
                        "method_summary": post_data["method_summary"], "claim_keys": post_data["claim_keys"],
                        "source_snapshot_ids": [source_id], "recorded_by": "fixture-actor",
                        "recorded_at": "2026-11-03T00:00:00Z", "trace_id": "fixture-trace",
                        "attribution_basis": "author_declaration", "verification_status": "self_reported_unverified",
                        "independently_verified": False,
                    }
                    records.append(record)
                    data = record
                else:
                    data = {}
                await request.fulfill(json={"data": data, "status": "ok"})

            await page.route("**/*", route)
            try:
                await page.goto("http://fixture.test/")
                page_errors = []
                page.on("pageerror", lambda error: page_errors.append(str(error)))
                await page.wait_for_function("window.__workspaceNavigation && window.__consoleCan !== undefined && document.querySelector('#view-content')")
                await page.wait_for_function("serverStateLoaded===true")
                await page.evaluate("""({briefId}) => {
                  state.contents.unshift({id:'draft-c08',title:'Synthetic contribution draft',pillar:'Engineering',
                    account:'Synthetic',accountId:'fixture-account',status:'review',version:'v1',updated:'now',
                    body:'A synthetic draft variant.',generation:{topic_brief_id:briefId,language:'en-US'},
                    variants:[{platform:'X',title:'Synthetic title',body:'A synthetic draft variant.',hashtags:['#test'],cta:''}]});
                  showView('content');renderAll();
                }""", {"briefId": brief_id})
                card = page.locator('[data-content-id="draft-c08"]')
                await card.locator('.content-card-tools summary').click()
                await card.locator('[data-content-contribution]').click()
                if not await page.locator('#contributionDescription').count():
                    raise AssertionError(await page.evaluate("""() => JSON.stringify({errors:window.__studioContributionErrors||[],button:!!document.querySelector('[data-content-contribution]'),canRead:window.__consoleCan?.('resource:read'),canWrite:window.__consoleCan?.('resource:write'),modal:document.querySelector('#studioContributionLayer')?.outerHTML,state:state.contents.find(item=>item.id==='draft-c08')})""") + str(page_errors))
                await page.locator('#contributionDescription').wait_for()
                await page.locator('#contributionDescription').fill('Added a bounded comparison and analysis.')
                await page.locator('#contributionMethod').fill('Compared two synthetic cases.')
                await page.locator('[data-contribution-claim="claim-1"]').check()
                await page.locator('#studioContributionLayer [data-contribution-save]').click()
                await page.wait_for_timeout(500)
                assert records, f"POST did not record: calls={calls!r}, page_errors={page_errors!r}"
                assert await page.evaluate("state.contents.some(item=>item.id==='draft-c08')")
                await page.wait_for_function("state.contents.find(item=>item.id==='draft-c08')?.contributionRecords?.length===1", timeout=5000)
                assert records and records[0]["independently_verified"] is False
                assert "未经独立核验" in await page.locator('#studioContributionLayer').inner_text()

                await page.locator('#studioContributionLayer [data-contribution-close]').first.click()
                await card.locator('[data-content-editor-open]').click()
                await page.locator('[data-edit-field="body"]').fill('Edited after the contribution record.')
                await page.locator('[data-editor-save]').click()
                await page.wait_for_function("state.contents.find(item=>item.id==='draft-c08').contributionRecords[0].stale===true")
                await card.locator('[data-content-contribution]').click()
                await page.get_by_text('对应旧版本').wait_for()
                assert 'review' == await page.evaluate("state.contents.find(item=>item.id==='draft-c08').status")

                await page.set_viewport_size({"width": 390, "height": 844})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert await page.locator('#studioContributionLayer .modal').evaluate("e=>e.scrollWidth<=e.clientWidth")
                output = ROOT / ".local/quality-pilot/browser-c08/contribution-history-mobile.png"
                output.parent.mkdir(parents=True, exist_ok=True)
                await page.screenshot(path=str(output), full_page=True)
                assert not any(host not in {"fixture.test", "127.0.0.1", "localhost"} for _, _, host, _ in calls)
                assert not any(method == "POST" and ("publish" in path or "reply" in path or "translate" in path)
                               for method, path, _, _ in calls)
            finally:
                await browser.close()

    asyncio.run(exercise())
