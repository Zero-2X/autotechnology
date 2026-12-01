"""CSV import in the content workbench against synthetic browser routes."""

import asyncio
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from test_workspace_navigation_ui import console


def test_csv_import_keeps_error_in_dialog_and_shows_source_after_retry():
    async def exercise():
        target = {'content_id': 'content', 'platform': 'X', 'account_id': 'acct', 'account_name': 'Fixture',
                  'post_id': 'post', 'title': 'Synthetic performance',
                  'publication_evidence': {'source': 'browser_receipt', 'job_id': 'x-fixture'}}
        text = 'content_id,platform,account_id,post_id,observed_at,views\ncontent,X,acct,post,2026-11-10T00:00:00Z,0\n'
        submissions = []
        observations = []

        async def service(route):
            path = urlsplit(route.request.url).path
            if path == '/internal/content/performance':
                await route.fulfill(json={'data': {'targets': [target], 'observations': observations}})
            elif path == '/internal/content/performance:import':
                submissions.append(route.request.post_data_json)
                if len(submissions) == 1:
                    await route.fulfill(status=400, json={'detail': {'message': '第 2 行：找不到唯一匹配的已核实作品'}})
                else:
                    observations.append({**target, 'metrics': {'views': 0}, 'observed_at': '2026-11-10T00:00:00Z',
                                         'source': 'operator_csv_import', 'evidence_note': 'Synthetic creator export',
                                         'import_evidence': {'sha256': 'a' * 64}})
                    await route.fulfill(json={'data': {'inserted': 1, 'replayed': 0}})
            else:
                return False
            return True

        async with async_playwright() as runtime:
            async with console(runtime, '#/content', service_route=service,
                               allowed_mutations=('/internal/content/performance:import',)) as (page, _):
                panel = page.locator('#contentPerformancePanel')
                await panel.locator('summary').click()
                await panel.get_by_text('暂无发布效果记录', exact=False).wait_for()
                await panel.get_by_role('button', name='导入 CSV').click()
                await page.get_by_label('CSV 文件').set_input_files({'name': 'fixture.csv', 'mimeType': 'text/csv', 'buffer': text.encode()})
                await page.get_by_label('导出来源说明').fill('Synthetic creator export')
                confirm = page.get_by_role('button', name='导入效果记录')
                await confirm.click()
                await page.locator('[data-performance-import-error]').get_by_text('第 2 行', exact=False).wait_for()
                await confirm.click()
                await panel.get_by_text('CSV 导入', exact=True).wait_for()
                assert await panel.get_by_text('浏览器核实回执', exact=True).is_visible()
                assert await panel.get_by_text('Synthetic creator export · aaaaaaaaaaaa', exact=True).is_visible()
                assert await panel.locator('tbody td').nth(2).inner_text() == '0'
                assert submissions == [{'csv_text': text, 'evidence_note': 'Synthetic creator export'}] * 2

    asyncio.run(exercise())


def test_platform_export_maps_visible_columns_and_keeps_report_window():
    async def exercise():
        target = {'content_id': 'content', 'platform': 'YouTube', 'account_id': 'channel', 'account_name': 'Fixture',
                  'post_id': 'synthetic-video', 'title': 'Synthetic report'}
        csv_text = 'Video ID,Views,Average percentage viewed\nsynthetic-video,1200,19.50\n'
        submissions, observations = [], []

        async def service(route):
            path = urlsplit(route.request.url).path
            if path == '/internal/content/performance':
                await route.fulfill(json={'data': {'targets': [target], 'observations': observations}})
            elif path == '/internal/content/performance:import':
                command = route.request.post_data_json
                submissions.append(command)
                if command.get('preview'):
                    await route.fulfill(json={'data': {'columns': ['Video ID', 'Views', 'Average percentage viewed']}})
                else:
                    config = command['export']
                    observations.append({**target, 'metrics': {'views': 1200}, 'observed_at': config['observed_at'],
                                         'report_window': config['report_window'], 'source': 'operator_csv_import'})
                    await route.fulfill(json={'data': {'inserted': 1, 'replayed': 0}})
            else:
                return False
            return True

        async with async_playwright() as runtime:
            async with console(runtime, '#/content', service_route=service,
                               allowed_mutations=('/internal/content/performance:import',)) as (page, _):
                await page.set_viewport_size({'width': 390, 'height': 844})
                panel = page.locator('#contentPerformancePanel')
                await panel.locator('summary').click()
                await panel.get_by_role('button', name='导入 CSV').click()
                await page.get_by_label('文件格式').select_option('export')
                await page.get_by_label('CSV 文件').set_input_files({'name': 'report.csv', 'mimeType': 'text/csv', 'buffer': csv_text.encode()})
                await page.get_by_role('button', name='读取报表表头').click()
                await page.get_by_label('导出账号').select_option('channel')
                await page.get_by_label('采集时间（本机时区）').fill('2026-11-10T08:30')
                await page.get_by_label('报表范围').select_option('date_range')
                await page.get_by_label('报表起始日期').fill('2026-11-01')
                await page.get_by_label('报表结束日期').fill('2026-11-09')
                await page.get_by_label('作品 ID', exact=True).select_option('Video ID')
                await page.get_by_label('播放', exact=True).select_option('Views')
                await page.get_by_label('导出来源说明').fill('Synthetic report')
                await page.get_by_role('button', name='导入效果记录').click()
                await panel.get_by_text('2026-11-01 至 2026-11-09', exact=True).wait_for()
                assert submissions[0] == {'csv_text': csv_text, 'preview': True}
                assert submissions[1]['csv_text'] == csv_text
                assert submissions[1]['export']['columns'] == {'post_id': 'Video ID', 'views': 'Views'}
                assert submissions[1]['export']['account_id'] == 'channel'
                assert await page.evaluate('document.documentElement.scrollWidth === innerWidth')

    asyncio.run(exercise())


def test_douyin_export_selects_report_line_and_verified_target():
    async def exercise():
        target = {'content_id': 'content', 'platform': '抖音', 'account_id': 'acct', 'account_name': 'Fixture',
                  'post_id': '000123456789012345678', 'title': 'Fixture video'}
        commands, observations = [], []

        async def service(route):
            path = urlsplit(route.request.url).path
            if path == '/internal/content/performance':
                await route.fulfill(json={'data': {'targets': [target], 'observations': observations}})
            elif path == '/internal/content/performance:import':
                command = route.request.post_data_json
                commands.append(command)
                if command.get('preview'):
                    await route.fulfill(json={'data': {'rows': [{'line': 2, 'title': 'Fixture video', 'published_at': '2026-11-01 08:00:00'}]}})
                else:
                    observations.append({**target, 'metrics': {'views': 5}, 'observed_at': command['observed_at'],
                                         'source': 'operator_douyin_xlsx', 'report_window': {'kind': 'platform_export_snapshot'}})
                    await route.fulfill(json={'data': {'inserted': 1, 'replayed': 0}})
            else:
                return False
            return True

        async with async_playwright() as runtime:
            async with console(runtime, '#/content', service_route=service,
                               allowed_mutations=('/internal/content/performance:import',)) as (page, _):
                panel = page.locator('#contentPerformancePanel')
                await panel.locator('summary').click()
                await panel.get_by_role('button', name='导入 CSV / XLSX').click()
                await page.get_by_label('文件格式').select_option('douyin')
                await page.get_by_label('XLSX 文件').set_input_files({'name': 'report.xlsx', 'mimeType': 'application/octet-stream', 'buffer': b'fixture'})
                await page.get_by_role('button', name='读取报表作品').click()
                await page.get_by_label('报表作品行').select_option('2')
                await page.get_by_label('已核实抖音作品').select_option(target['post_id'])
                await page.get_by_label('采集时间（本机时区）').fill('2026-11-10T08:30')
                await page.get_by_label('导出来源说明').fill('Fixture report')
                await page.get_by_role('button', name='导入效果记录').click()
                await panel.get_by_text('抖音 XLSX 导入', exact=True).wait_for()
                assert commands[0] == {'xlsx_base64': 'Zml4dHVyZQ==', 'preview': True}
                assert commands[1]['line'] == 2
                assert commands[1]['post_id'] == target['post_id']
                assert commands[1]['account_id'] == target['account_id']

    asyncio.run(exercise())
