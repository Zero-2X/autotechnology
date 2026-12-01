import asyncio
from urllib.parse import parse_qs, urlsplit

from playwright.async_api import async_playwright

from test_workspace_navigation_ui import console


def test_column_comparison_mobile_switches_scopes_and_keeps_missing_distinct_from_zero():
    async def exercise():
        requests = []

        async def service(route):
            url = urlsplit(route.request.url)
            if url.path != '/internal/content/studio/editorial/performance':
                return False
            requests.append((route.request.method, parse_qs(url.query)))
            if len(requests) == 1:
                await route.fulfill(status=503, json={'detail': {'message': '暂时无法读取栏目或效果记录'}})
                return True
            cohort = {'source': 'operator_csv_import', 'kind': 'date_range', 'source_column': '观看次数',
                      'first_observed_at': '2026-11-09T01:00:00+00:00', 'last_observed_at': '2026-11-09T03:00:00+00:00',
                      'start': '2026-11-01', 'end': '2026-11-07', 'columns': {
                          'a': {'observed_posts': 1, 'metric_posts': 0, 'median': None, 'total': None},
                          'b': {'observed_posts': 1, 'metric_posts': 1, 'median': 0, 'total': 0},
                      }}
            await route.fulfill(json={'data': {'account_id': 'fixture-account', 'platform': 'X', 'metric': 'views',
                'columns': [{'id': 'a', 'name': '研发栏目', 'status': 'archived', 'verified_posts': 2},
                            {'id': 'b', 'name': '运营栏目', 'status': 'active', 'verified_posts': 1}],
                'cohorts': [cohort, {**cohort, 'kind': 'lifetime', 'start': None, 'end': None}],
                'excluded': {'unassigned_posts': 1, 'ambiguous_posts': 0, 'missing_scope_posts': 1, 'unmatched_observations': 0},
            }})
            return True

        async with async_playwright() as runtime:
            async with console(runtime, '#/content', service_route=service) as (page, _):
                await page.set_viewport_size({'width': 390, 'height': 844})
                panel = page.locator('#columnPerformancePanel')
                await panel.locator('summary').click()
                await panel.get_by_label('比较账号').select_option('fixture-account')
                await panel.get_by_label('采集开始日期').fill('2026-11-01')
                await panel.get_by_label('采集结束日期').fill('2026-11-10')
                compare = panel.get_by_role('button', name='比较栏目')
                await compare.click()
                await panel.get_by_text('暂时无法读取栏目或效果记录').wait_for()
                await compare.click()
                await panel.get_by_role('table').wait_for()
                assert await panel.get_by_text('未归属作品 1', exact=False).is_visible()
                first = panel.get_by_role('row', name='研发栏目', exact=False)
                second = panel.get_by_role('row', name='运营栏目', exact=False)
                assert await first.locator('td').nth(3).inner_text() == '—'
                assert await second.locator('td').nth(3).inner_text() == '0'
                await panel.get_by_label('统计口径').select_option('1')
                await panel.get_by_text('累计及导出快照受作品发布先后', exact=False).wait_for()
                assert requests == [('GET', {'account_id': ['fixture-account'], 'from_date': ['2026-11-01'],
                                              'through_date': ['2026-11-10'], 'metric': ['views']})] * 2
                assert await page.evaluate('document.documentElement.scrollWidth === innerWidth')
                await panel.get_by_label('效果指标').select_option('likes')
                assert not await panel.get_by_role('table').count()

    asyncio.run(exercise())
