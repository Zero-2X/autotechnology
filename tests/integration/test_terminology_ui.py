import asyncio
from pathlib import Path
import runpy
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]


def test_terminology_workbench_creates_reads_checks_and_fits_mobile():
    helper = runpy.run_path(str(ROOT / "tests/integration/test_workspace_navigation_ui.py"))
    glossary_id, memory_id = str(uuid4()), str(uuid4())
    versions = []
    memory = {"id": memory_id, "locale": "en-US", "source_hash": "a" * 64,
              "target_text": "Acme Pro latency budget is 25 ms.", "status": "approved"}
    calls = []

    async def exercise():
        async with async_playwright() as runtime:
            async with helper["console"](runtime) as (page, other_calls):
                async def terminology(route):
                    request = route.request
                    path = urlsplit(request.url).path
                    body = request.post_data_json if request.method == "POST" else None
                    calls.append((request.method, path, body, dict(request.headers)))
                    if path == "/internal/terminology/glossaries" and request.method == "GET":
                        data = [row for row in versions if row["locale"] == "en-US"]
                    elif path == "/internal/terminology/glossaries":
                        assert body["locale"] == "en-US"
                        assert body["entries"] == [{"source": "latency", "target": "latency budget"}]
                        row = {"id": glossary_id, "locale": "en-US", "version_no": 1,
                               "entries": body["entries"], "locked_product_names": body["locked_product_names"],
                               "content_hash": "b" * 64}
                        versions.insert(0, row)
                        data = row
                    elif path == "/internal/terminology/memory":
                        assert body == {"locale": "en-US", "source_text": "Acme Pro latency is 25 ms.",
                                        "target_text": "Acme Pro latency budget is 25 ms."}
                        data = memory
                    elif path == "/internal/terminology/memory:suggest":
                        data = [memory] if body["source_text"] == "Acme Pro latency is 25 ms." else []
                    elif path == "/internal/terminology/check":
                        data = [{"code": "PREFERRED_TERM_MISSING", "token": "latency budget", "count": "1"}]
                    else:
                        await route.fulfill(status=404, json={"detail": {"message": "Unexpected terminology path"}})
                        return
                    await route.fulfill(json={"data": data, "status": "ok"})

                await page.route("**/internal/terminology/**", terminology)
                await page.evaluate("showView('settings')")
                await page.locator("#terminologyWorkbench").wait_for()
                await page.locator("[data-terminology-locale]").select_option("en-US")
                await page.locator("[data-terminology-refresh]").click()
                await page.wait_for_function("document.querySelector('[data-terminology-status]').textContent.includes('0 个')")

                form = page.locator("[data-terminology-create-glossary]")
                await form.locator("[name=entries]").fill("latency => latency budget")
                await form.locator("[name=locked_product_names]").fill("Acme Pro")
                await form.locator("[type=submit]").click()
                await page.wait_for_function("document.querySelector('[data-terminology-versions]').textContent.includes('v1')")
                assert "latency → latency budget" in await page.locator("[data-terminology-versions]").inner_text()
                assert "Acme Pro" in await page.locator("[data-terminology-versions]").inner_text()

                memory_form = page.locator("[data-terminology-create-memory]")
                await memory_form.locator("[name=source_text]").fill("Acme Pro latency is 25 ms.")
                await memory_form.locator("[name=target_text]").fill("Acme Pro latency budget is 25 ms.")
                await memory_form.locator("[type=submit]").click()
                await page.wait_for_function("document.querySelector('[data-terminology-status]').textContent.includes('已保存')")

                suggestion_form = page.locator("[data-terminology-suggest]")
                await suggestion_form.locator("[name=source_text]").fill("Acme Pro latency is 25 ms.")
                await suggestion_form.locator("[type=submit]").click()
                await page.wait_for_function("document.querySelector('[data-terminology-suggestions]').textContent.includes('latency budget')")
                check_form = page.locator("[data-terminology-check]")
                await check_form.locator("[name=source_text]").fill("Acme Pro latency is 25 ms.")
                await check_form.locator("[name=target_text]").fill("Acme Pro response is fast.")
                await check_form.locator("[type=submit]").click()
                await page.wait_for_function("document.querySelector('[data-terminology-check-result]').textContent.includes('PREFERRED_TERM_MISSING')")

                for method, path, body, headers in calls:
                    assert path.startswith("/internal/terminology/")
                    if method == "POST" and path in {"/internal/terminology/glossaries", "/internal/terminology/memory"}:
                        assert headers.get("idempotency-key")
                assert not any("publish" in path or "delivery" in path for _, path, _, _ in calls)
                await page.set_viewport_size({"width": 1440, "height": 1000})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                await page.screenshot(path=str(ROOT / ".local/quality-pilot/browser-c06/terminology-desktop.png"), full_page=True)
                await page.set_viewport_size({"width": 390, "height": 844})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert await page.locator("#terminologyWorkbench").evaluate("e=>e.scrollWidth<=e.clientWidth")
                await page.screenshot(path=str(ROOT / ".local/quality-pilot/browser-c06/terminology-mobile.png"), full_page=True)
                assert all(host in {"fixture.test", "127.0.0.1", "localhost"} for _, _, host in other_calls)

    (ROOT / ".local/quality-pilot/browser-c06").mkdir(parents=True, exist_ok=True)
    asyncio.run(exercise())
