import asyncio
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from test_workspace_navigation_ui import console


def test_cost_panel_preserves_idempotency_key_on_retry_and_formats_minor_units():
    async def exercise():
        path = '/internal/content/costs/content-draft'
        attempts = []

        async def costs(route):
            if urlsplit(route.request.url).path != path:
                return False
            if route.request.method == 'POST':
                attempts.append(route.request.post_data_json)
                if len(attempts) == 1:
                    await route.fulfill(status=503, json={'detail': {'message': '临时账本错误'}})
                else:
                    await route.fulfill(json={'data': attempts[-1]})
            else:
                entries = [{**attempts[-1], 'created_at': '2026-11-10T09:00:00Z'}] if len(attempts) > 1 else []
                await route.fulfill(json={'data': {'entries': entries, 'amounts_minor': {'CNY': 1501} if entries else {},
                                                   'labor_minutes': 35 if entries else None, 'model': {'attempts': None}}})
            return True

        async with async_playwright() as runtime:
            async with console(runtime, '#/content', service_route=costs, allowed_mutations=(path,)) as (page, _):
                await page.set_viewport_size({'width': 390, 'height': 844})
                panel = page.locator('#contentCostPanel')
                await panel.locator('summary').click()
                await panel.get_by_label('稿件').select_option('content-draft')
                await panel.get_by_label('费用类型').select_option('labor')
                await panel.get_by_label('金额').fill('15.01')
                await panel.get_by_label('人工分钟').fill('35')
                await panel.get_by_label('来源说明').fill('Synthetic labor record')
                await panel.get_by_role('button', name='保存费用').click()
                await panel.get_by_text('临时账本错误', exact=True).wait_for()
                assert await panel.get_by_label('金额').input_value() == '15.01'
                await panel.get_by_role('button', name='保存费用').click()
                await panel.get_by_text('Synthetic labor record', exact=False).wait_for()
                assert attempts[0] == attempts[1]
                assert (attempts[0]['amount_minor'], attempts[0]['labor_minutes'], attempts[0]['currency']) == (1501, 35, 'CNY')
                assert await page.evaluate('document.documentElement.scrollWidth === innerWidth')

    asyncio.run(exercise())
