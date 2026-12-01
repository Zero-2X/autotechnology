import asyncio
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web-console/src"


def test_experiment_workspace_form_history_and_mobile_layout():
    brief_id = "00000000-0000-4000-8000-000000000901"
    workspace_id = "00000000-0000-4000-8000-000000000902"
    image_digest = "a" * 64
    versions = []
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
                "grounding_content_hash": "b" * 64, "locales": ["en-US"],
                "claim_specs": [{"claim_key": "claim-1", "statement": "A synthetic bounded claim."}],
                "grounding_snapshot": {"claims": [{"claim_key": "claim-1"}], "evidence": []}}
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
                    if asset.is_file():
                        await request.fulfill(path=str(asset)); return
                post_data = request.request.post_data_json if method == "POST" and request.request.post_data else None
                calls.append((method, path, parsed.hostname, post_data))
                if parsed.hostname not in {"fixture.test", "127.0.0.1", "localhost"}:
                    await request.abort("blockedbyclient"); return
                if path == "/internal/auth/session":
                    data = {"authentication_required": False, "authenticated": False}
                elif path == "/internal/console/state" and method == "PUT":
                    saved = post_data.get("state", post_data) if isinstance(post_data, dict) else {}
                    state.clear(); state.update(saved); data = {"revision": "fixture-next-revision"}
                elif path == "/internal/console/state":
                    data = {"state": state, "revision": "fixture-revision"}
                elif path == "/internal/operations/policy": data = policy
                elif path == "/internal/operations/account-health": data = {"accounts": [], "status": "synthetic"}
                elif path == "/internal/operations/browser-recovery": data = {"records": []}
                elif path == "/internal/content/queue": data = {"items": [], "controls": policy["automation_controls"]}
                elif path == "/internal/terminology/glossaries": data = []
                elif path == f"/internal/topic-briefs/{brief_id}": data = {"brief": brief}
                elif path == "/internal/content/studio/experiments" and method == "GET":
                    data = {"versions": list(versions), "runs": [], "runner_configured": False,
                            "runner_image_digest": image_digest}
                elif path == "/internal/content/studio:experiments" and method == "POST":
                    assert post_data["draft_id"] == "draft-c09"
                    assert post_data["topic_brief_id"] == brief_id
                    assert post_data["claim_keys"] == ["claim-1"]
                    assert post_data["commands"] == [["python", "main.py"]]
                    assert "main.py" in post_data["workspace_files"] and "requirements.lock" in post_data["workspace_files"]
                    row = {"workspace_id": workspace_id, "org_id": "fixture-org", "draft_id": "draft-c09",
                        "topic_brief_id": brief_id, "version": 1, "manifest_hash": "c" * 64,
                        "input_hash": "d" * 64, "grounding_content_hash": "b" * 64,
                        "claim_keys": ["claim-1"], "hypothesis": post_data["hypothesis"],
                        "method_summary": post_data["method_summary"], "seed": post_data["seed"],
                        "image_digest": image_digest, "dependency_lock_hash": "e" * 64,
                        "commands": post_data["commands"], "files": [{"path": "main.py", "sha256": "f" * 64, "size": 1}],
                        "cpu_ms": post_data["cpu_ms"], "memory_mb": post_data["memory_mb"],
                        "timeout_ms": post_data["timeout_ms"], "recorded_by": "fixture-actor",
                        "recorded_at": "2026-11-03T00:00:00Z", "trace_id": "fixture-trace"}
                    versions.append(row); data = row
                else: data = {}
                await request.fulfill(json={"data": data, "status": "ok"})

            await page.route("**/*", route)
            try:
                await page.goto("http://fixture.test/")
                page_errors = []
                page.on("pageerror", lambda error: page_errors.append(str(error)))
                await page.wait_for_function("window.__workspaceNavigation && window.__consoleCan !== undefined && document.querySelector('#view-content')")
                await page.wait_for_function("serverStateLoaded===true")
                await page.evaluate("""({briefId}) => {
                  state.contents.unshift({id:'draft-c09',title:'Synthetic experiment draft',pillar:'Engineering',
                    account:'Synthetic',accountId:'fixture-account',status:'review',version:'v1',updated:'now',
                    body:'A synthetic technical draft.',generation:{topic_brief_id:briefId,language:'en-US'},
                    variants:[{platform:'X',title:'Synthetic title',body:'A synthetic technical draft.',hashtags:[],cta:''}]});
                  showView('content');renderAll();
                }""", {"briefId": brief_id})
                card = page.locator('[data-content-id="draft-c09"]')
                await card.locator('.content-card-tools summary').click()
                await card.locator('[data-content-experiment]').click()
                await page.locator('#experimentHypothesis').wait_for()
                assert "运行环境未配置，未执行" in await page.locator('#studioExperimentLayer').inner_text()
                await page.locator('#experimentHypothesis').fill('A fixed seed produces the same output.')
                await page.locator('#experimentMethod').fill('Run the controlled synthetic example.')
                await page.locator('[data-experiment-claim="claim-1"]').check()
                await page.locator('#studioExperimentLayer [data-experiment-save]').click()
                await page.wait_for_function("document.querySelectorAll('#studioExperimentLayer .experiment-version-row').length===1")
                assert len(versions) == 1, f"workspace not saved: calls={calls!r}, page_errors={page_errors!r}"
                assert await page.locator('[data-experiment-run]').is_disabled()
                assert 'review' == await page.evaluate("state.contents.find(item=>item.id==='draft-c09').status")
                await page.set_viewport_size({"width": 390, "height": 844})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert await page.locator('#studioExperimentLayer .modal').evaluate("e=>e.scrollWidth<=e.clientWidth")
                output = ROOT / ".local/quality-pilot/browser-c09/experiment-workspace-mobile.png"
                output.parent.mkdir(parents=True, exist_ok=True)
                await page.screenshot(path=str(output), full_page=True)
                assert not any(host not in {"fixture.test", "127.0.0.1", "localhost"} for _, _, host, _ in calls)
                assert not any(method == "POST" and ("publish" in path or "reply" in path) for method, path, _, _ in calls)
                assert not page_errors, page_errors
            finally:
                await browser.close()

    asyncio.run(exercise())
