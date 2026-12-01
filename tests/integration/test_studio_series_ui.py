import asyncio
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web-console/src"


def test_editorial_columns_bilingual_series_and_generation_selector_mobile_layout():
    column_id, series_id = str(uuid4()), str(uuid4())
    columns, series_rows, calls = [], [], []
    drafts = [
        {"id": "draft-zh", "title": "中文工程稿", "pillar": "AI 工程", "account": "Synthetic", "accountId": "fixture-account", "status": "review", "version": "v1", "updated": "now", "body": "合成中文技术草稿。"},
        {"id": "draft-en", "title": "English engineering draft", "pillar": "AI 工程", "account": "Synthetic", "accountId": "fixture-account", "status": "review", "version": "v1", "updated": "now", "body": "Synthetic English technical draft."},
    ]

    async def exercise():
        async with async_playwright() as runtime:
            browser = await runtime.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
            state = {"tasks": [], "accounts": [{"id": "fixture-account", "platform": "X", "name": "Synthetic",
                "handle": "@fixture", "owner": "Synthetic", "locale": "en-US", "topics": "AI", "status": "pending",
                "posts": "0", "health": "Synthetic"}], "contents": drafts.copy(), "inbox": [],
                "settings": {"apiBase": "http://fixture.test", "runMode": "manual_export", "toggles": {}}}
            policy = {"automation_controls": {"continuous_publish_enabled": False, "review_mode": "manual"}, "accounts": {}}
            html = (WEB / "index.html").read_text(encoding="utf-8")
            html = re.sub(r"const XHS_ACCOUNT=\{[^;]+;", "const XHS_ACCOUNT=" + json.dumps({
                "id": "fixture-xhs", "platform": "小红书", "name": "Synthetic XHS", "handle": "@xhs",
                "owner": "Synthetic", "locale": "zh-CN", "topics": "AI", "posts": "0",
            }, ensure_ascii=False) + ";", html, count=1)

            def catalog():
                status_by_column = {column["id"]: column["status"] for column in columns}
                return {"columns": list(columns), "series": [dict(row, episodes=list(row["episodes"]),
                    column_status=status_by_column.get(row["column_id"], "archived")) for row in series_rows]}

            async def route(request):
                parsed = urlsplit(request.request.url)
                path, method = parsed.path, request.request.method
                if parsed.hostname == "fixture.test" and path == "/":
                    await request.fulfill(body=html, content_type="text/html"); return
                if parsed.hostname == "fixture.test" and path.startswith("/assets/"):
                    asset = WEB / path.lstrip("/")
                    if asset.is_file(): await request.fulfill(path=str(asset)); return
                post_data = request.request.post_data_json if method == "POST" and request.request.post_data else None
                calls.append((method, path, parsed.hostname, post_data))
                if parsed.hostname not in {"fixture.test", "127.0.0.1", "localhost"}:
                    await request.abort("blockedbyclient"); return
                if path == "/internal/auth/session": data = {"authentication_required": False, "authenticated": False}
                elif path == "/internal/console/state" and method == "PUT":
                    saved = post_data.get("state", post_data) if isinstance(post_data, dict) else {}
                    state.clear(); state.update(saved); data = {"revision": "fixture-next"}
                elif path == "/internal/console/state": data = {"state": state, "revision": "fixture-revision"}
                elif path == "/internal/operations/policy": data = policy
                elif path == "/internal/operations/account-health": data = {"accounts": [], "status": "synthetic"}
                elif path == "/internal/operations/browser-recovery": data = {"records": []}
                elif path == "/internal/content/queue": data = {"items": [], "controls": policy["automation_controls"]}
                elif path == "/internal/terminology/glossaries": data = []
                elif path == "/internal/content/studio/editorial" and method == "GET": data = catalog()
                elif path == "/internal/content/studio/editorial/columns" and method == "POST":
                    row = {"id": column_id, "name": post_data["name"], "description": post_data["description"],
                        "status": "active", "revision": 1, "created_at": "2026-11-03T00:00:00Z", "updated_at": "2026-11-03T00:00:00Z"}
                    columns.append(row); data = row
                elif path == f"/internal/content/studio/editorial/columns/{column_id}" and method == "POST":
                    row = columns[0]; row.update({"name": post_data["name"], "description": post_data["description"],
                        "status": post_data["status"], "revision": row["revision"] + 1, "updated_at": "2026-11-03T00:01:00Z"}); data = row
                elif path == "/internal/content/studio/editorial/series" and method == "POST":
                    assert post_data["target_locales"] == ["zh-CN", "en-US"]
                    row = {"id": series_id, "org_id": str(uuid4()), "column_id": post_data["column_id"], "title": post_data["title"],
                        "description": post_data["description"], "audience": post_data["audience"],
                        "planned_episodes": post_data["planned_episodes"], "target_locales": post_data["target_locales"],
                        "status": "planned", "revision": 1, "column_status": "active", "episodes": [],
                        "filled_slots": 0, "planned_slots": post_data["planned_episodes"] * len(post_data["target_locales"]),
                        "coverage_percent": 0, "created_at": "2026-11-03T00:00:00Z", "updated_at": "2026-11-03T00:00:00Z"}
                    series_rows.append(row); data = row
                elif path == f"/internal/content/studio/editorial/series/{series_id}" and method == "POST":
                    row = series_rows[0]; row.update({key: post_data[key] for key in ("title", "description", "audience", "planned_episodes", "target_locales", "status")})
                    row["revision"] += 1; row["updated_at"] = "2026-11-03T00:02:00Z"; data = row
                elif path.startswith(f"/internal/content/studio/editorial/series/{series_id}/episodes") and method == "POST":
                    row = series_rows[0]; current = next((item for item in row["episodes"] if item["episode_no"] == post_data["episode_no"] and item["locale"] == post_data["locale"]), None)
                    episode = {"episode_no": post_data["episode_no"], "locale": post_data["locale"], "draft_id": post_data["draft_id"],
                        "draft_title": post_data["draft_title"], "revision": (current or {}).get("revision", 0) + 1, "updated_at": "2026-11-03T00:00:00Z"}
                    if current: row["episodes"].remove(current)
                    row["episodes"].append(episode); row["episodes"].sort(key=lambda item: (item["episode_no"], item["locale"]))
                    row["filled_slots"] = len(row["episodes"]); row["coverage_percent"] = round(100 * row["filled_slots"] / row["planned_slots"]); data = episode
                else: data = {}
                await request.fulfill(json={"data": data, "status": "ok"})

            await page.route("**/*", route)
            try:
                await page.goto("http://fixture.test/")
                page_errors = []
                page.on("pageerror", lambda error: page_errors.append(str(error)))
                await page.wait_for_function("window.__workspaceNavigation && window.__consoleCan !== undefined && document.querySelector('#view-content')")
                await page.wait_for_function("serverStateLoaded===true && document.querySelector('#studioEditorialPanel')")
                async def accept_dialog(dialog): await dialog.accept()
                page.on("dialog", accept_dialog)
                await page.evaluate("showView('content');renderAll()")

                await page.locator('#newContentBtn').click()
                await page.wait_for_function("document.querySelector('#confirmModal').disabled")
                assert '新建并启用栏目' in await page.locator('#modalBody [data-c10-column-required]').inner_text()
                await page.locator('#cancelModal').click()
                await page.evaluate("openModal('task')")
                assert not await page.locator('#confirmModal').is_disabled()
                await page.locator('#cancelModal').click()

                await page.locator('[data-c10-new-column]').click()
                await page.locator('#c10Name').fill('AI 工程')
                await page.locator('#c10Description').fill('面向工程团队的技术内容')
                await page.locator('#studioEditorialDialog [data-c10-save]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel').innerText.includes('AI 工程')")

                await page.locator('[data-c10-new-series]').click()
                await page.locator('#c10Name').fill('RAG 系统实践')
                await page.locator('#c10Episodes').fill('2')
                await page.locator('#c10Audience').fill('后端工程师')
                await page.locator('#studioEditorialDialog [data-c10-save]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel').innerText.includes('0/4 个语言稿位')")

                await page.locator('#contentGrid [data-content-id="draft-zh"] .content-card-tools>summary').click()
                await page.locator('#contentGrid [data-c10-assign-draft="draft-zh"]').click()
                await page.locator('#c10Slot').select_option(f'{series_id}|1|zh-CN')
                assert 'AI 工程 / RAG 系统实践' in await page.locator('#c10Slot option:checked').inner_text()
                assert await page.locator('#c10Draft').input_value() == 'draft-zh'
                await page.locator('#studioEditorialDialog [data-c10-save]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel').innerText.includes('1/4 个语言稿位')")

                await page.locator('[data-c10-assign-slot][data-episode="1"][data-locale="en-US"]').click()
                await page.locator('#c10Draft').select_option('draft-en')
                await page.locator('#studioEditorialDialog [data-c10-save]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel').innerText.includes('2/4 个语言稿位')")
                assert '中文工程稿' in await page.locator('#studioEditorialPanel').inner_text()
                assert 'English engineering draft' in await page.locator('#studioEditorialPanel').inner_text()

                await page.locator(f'[data-c10-series-edit="{series_id}"]').click()
                await page.locator('#c10Status').select_option('paused')
                await page.locator('#studioEditorialDialog [data-c10-save]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel').innerText.includes('已暂停')")
                assert await page.locator('#studioEditorialPanel [data-c10-remove]').count() == 0
                await page.locator(f'[data-c10-series-edit="{series_id}"]').click()
                await page.locator('#c10Status').select_option('active')
                await page.locator('#studioEditorialDialog [data-c10-save]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel').innerText.includes('进行中')")

                await page.locator(f'[data-c10-column-archive="{column_id}"]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel').innerText.includes('所属栏目已归档')")
                assert await page.locator('#studioEditorialPanel [data-c10-remove]').count() == 0
                assert await page.locator('#studioEditorialPanel [data-c10-assign-slot]').count() == 0
                await page.locator(f'[data-c10-column-archive="{column_id}"]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel [data-c10-remove]')")

                await page.locator(f'[data-c10-series-edit="{series_id}"]').click()
                await page.locator('#c10Status').select_option('archived')
                await page.locator('#studioEditorialDialog [data-c10-save]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel').innerText.includes('已归档')")
                assert '中文工程稿' in await page.locator('#studioEditorialPanel').inner_text()
                await page.locator(f'[data-c10-series-edit="{series_id}"]').click()
                await page.locator('#c10Status').select_option('active')
                await page.locator('#studioEditorialDialog [data-c10-save]').click()
                await page.wait_for_function("document.querySelector('#studioEditorialPanel').innerText.includes('进行中')")

                await page.locator('#newContentBtn').click()
                await page.locator('#modalContentPillar').wait_for()
                assert await page.locator('#modalContentPillar').evaluate("node=>node.tagName==='SELECT'")
                assert await page.locator('#modalContentPillar').locator('option').all_text_contents() == ['AI 工程']
                assert not await page.locator('#confirmModal').is_disabled()
                await page.locator('#cancelModal').click()

                await page.set_viewport_size({"width": 1440, "height": 1000})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                output = ROOT / ".local/quality-pilot/browser-c10"
                output.mkdir(parents=True, exist_ok=True)
                await page.screenshot(path=str(output / "editorial-desktop.png"), full_page=True)
                await page.set_viewport_size({"width": 390, "height": 844})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert await page.locator('#studioEditorialPanel').evaluate("node=>node.scrollWidth<=node.clientWidth")
                await page.screenshot(path=str(output / "editorial-mobile.png"), full_page=True)
                assert all(host in {"fixture.test", "127.0.0.1", "localhost"} for _, _, host, _ in calls)
                assert not any(method == "POST" and ("publish" in path or "reply" in path or "studio:generate" in path) for method, path, _, _ in calls)
                assert all('body' not in json.dumps(payload or {}) for _, _, _, payload in calls)
                assert not page_errors, page_errors
            finally:
                await browser.close()

    asyncio.run(exercise())
