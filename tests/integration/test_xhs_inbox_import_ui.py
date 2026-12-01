import asyncio
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps" / "web-console" / "src"


def test_manual_import_defaults_to_unknown_and_same_account_id_is_idempotent():
    account = {
        "id": "fixture-xhs",
        "platform": "小红书",
        "name": "合成账号",
        "handle": "@fixture",
        "owner": "测试运营",
        "locale": "zh-CN",
        "topics": "AI 工程",
        "status": "pending",
        "posts": "0",
        "health": "未观察",
    }
    other_account = {**account, "id": "fixture-xhs-two", "name": "合成账号二", "handle": "@fixture-two"}
    fixture = {
        "tasks": [],
        "accounts": [account, other_account],
        "contents": [],
        "inbox": [],
        "settings": {
            "apiBase": "http://fixture.test",
            "runMode": "manual_export",
            "toggles": {},
        },
    }
    html = (WEB / "index.html").read_text(encoding="utf-8")
    html = re.sub(
        r"const XHS_ACCOUNT=\{[^;]+;",
        "const XHS_ACCOUNT=" + json.dumps(account, ensure_ascii=False) + ";",
        html,
        count=1,
    )

    async def exercise():
        async with async_playwright() as runtime:
            browser = await runtime.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1280, "height": 900})
            external_requests = []

            async def route(route):
                request = route.request
                url = urlsplit(request.url)
                if url.hostname == "fixture.test" and url.path == "/":
                    await route.fulfill(body=html, content_type="text/html")
                    return
                if url.hostname == "fixture.test" and url.path.startswith("/assets/"):
                    asset = WEB / url.path.removeprefix("/")
                    if asset.is_file():
                        await route.fulfill(path=str(asset))
                        return
                if url.hostname not in {"fixture.test", "127.0.0.1", "localhost"}:
                    external_requests.append(request.url)
                if url.path == "/internal/auth/session":
                    data = {"authentication_required": False, "authenticated": False}
                elif url.path == "/internal/console/state" and request.method == "GET":
                    data = {"state": fixture, "revision": "fixture-r1"}
                elif url.path == "/internal/console/state" and request.method == "PUT":
                    data = {"state": request.post_data_json["state"], "revision": "fixture-r2"}
                elif url.path == "/internal/xhs/accounts/fixture-xhs/session":
                    data = {"account_key": "fixture-xhs", "status": "connected"}
                else:
                    data = {}
                await route.fulfill(json={"data": data, "status": "ok"})

            await page.route("**/*", route)
            await page.goto("http://fixture.test/")
            await page.locator(".workspace-primary-nav .nav-btn[data-view='inbox']").click()
            await page.locator("#simulateMessage").click()
            assert await page.locator("#importRisk").input_value() == "unknown"
            await page.locator("#importName").fill("合成访客")
            await page.locator("#importExternalId").fill("message-1")
            await page.locator("#importMessage").fill("请问如何开始？")
            await page.locator("#confirmModal").click()
            await page.wait_for_function("document.querySelectorAll('#threadList .thread').length === 1")
            assert await page.locator(".thread-list .thread").count() == 1
            assert await page.evaluate("window.__xhsInboxImports.findDuplicate(state.inbox, document.querySelector('#importAccount').value, 'message-1')?.id || null") == await page.locator(".thread-list .thread").get_attribute("data-thread-id")

            await page.locator("#simulateMessage").click()
            assert await page.locator("#importRisk").input_value() == "unknown"
            await page.locator("#importName").fill("重复消息")
            assert await page.locator(".thread-list .thread").count() == 1
            await page.locator("#importExternalId").fill("message-1")
            await page.locator("#importMessage").fill("相同平台消息 ID 不应创建第二条会话")
            assert await page.evaluate("window.__xhsInboxImports.findDuplicate(state.inbox, document.querySelector('#importAccount').value, 'message-1')?.id || null") is not None
            await page.locator("#confirmModal").click()
            assert await page.locator(".thread-list .thread").count() == 1
            assert "该账号下的平台消息 ID 已导入" in await page.locator("#toast").inner_text()

            await page.locator("#simulateMessage").click()
            await page.locator("#importAccount").select_option("fixture-xhs-two")
            await page.locator("#importName").fill("另一个账号的访客")
            await page.locator("#importExternalId").fill("message-1")
            await page.locator("#importMessage").fill("另一账号下的同一 ID 应可独立导入")
            await page.locator("#confirmModal").click()
            assert await page.locator("#threadList .thread").count() == 1
            assert await page.evaluate("state.inbox.length") == 2
            imported_accounts = await page.evaluate("state.inbox.map(thread=>thread.account)")
            assert imported_accounts == ["fixture-xhs-two", "fixture-xhs"]
            assert external_requests == []
            await browser.close()

    asyncio.run(exercise())
