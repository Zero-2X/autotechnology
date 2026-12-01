import asyncio
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from test_workspace_navigation_ui import console


def test_paired_experiment_creates_controlled_draft_and_registers_on_mobile():
    async def exercise():
        endpoint = '/internal/content/publishing-experiments'
        conclusion = endpoint + '/experiment-id/conclude'
        commands, drafts, plans = [], [], []
        ready = False

        async def state_route(route, state):
            if route.request.method == 'GET':
                draft = state['contents'][0]
                draft['variants'][0]['body'] = 'Opening A\n\nCommon body'
                draft['approval'] = {'old': True}
                draft['generation'] = {'source': 'fixture', 'job_id': 'old-job'}
            else:
                drafts.extend(row for row in route.request.post_data_json['state']['contents'] if row['id'].startswith('experiment-'))
            return False

        async def service(route):
            path = urlsplit(route.request.url).path
            if path == endpoint and route.request.method == 'POST':
                body = route.request.post_data_json
                commands.append(body)
                assert route.request.headers['idempotency-key']
                plans.append({**body, 'id': 'experiment-id', 'status': 'planned', 'version': 1, 'platform': 'X', 'pairs': [
                    {'a': {'title': 'A fixture'}, 'b': {'title': 'B fixture'}}]})
                await route.fulfill(json={'data': plans[-1]})
            elif path == endpoint:
                await route.fulfill(json={'data': {'experiments': plans}})
            elif path == endpoint + '/experiment-id':
                result = {'ready': ready, 'complete_pairs': int(ready), 'median_difference': 5 if ready else None,
                          'evidence_hash': 'f' * 64, 'pairs': [
                    {'a': {'status': 'observed', 'value': 0, 'post_id': 'post-a'},
                     'b': {'status': 'observed', 'value': 5, 'post_id': 'post-b'}} if ready else
                    {'a': {'status': 'observation_missing'}, 'b': {'status': 'receipt_missing'}}]}
                await route.fulfill(json={'data': {**plans[-1], 'result': result}})
            elif path == conclusion:
                commands.append(route.request.post_data_json)
                plans[-1].update(status='concluded', version=2, note=commands[-1]['note'])
                await route.fulfill(json={'data': plans[-1]})
            else:
                return False
            return True

        async with async_playwright() as runtime:
            async with console(runtime, '#/content', state_route=state_route, service_route=service,
                               allowed_mutations=(endpoint, conclusion)) as (page, _):
                await page.set_viewport_size({'width': 390, 'height': 844})
                panel = page.locator('#publishingExperimentPanel')
                await panel.locator(':scope > summary').click()
                await panel.get_by_text('登记新实验', exact=True).click()
                await panel.get_by_label('实验账号').select_option('fixture-account')
                await panel.get_by_label('A 组稿件').select_option('content-draft')
                await panel.get_by_text('从 A 稿准备 B 稿', exact=True).click()
                await panel.get_by_label('替换后的标题或首段').fill('Opening B')
                await panel.get_by_role('button', name='保存为 B 稿').click()
                await panel.get_by_text('B 稿已保存为待审核。').wait_for()
                cloned, = drafts
                assert cloned['variants'][0]['body'] == 'Opening B\n\nCommon body'
                assert cloned['status'] == 'review' and 'approval' not in cloned and 'job_id' not in cloned['generation']
                await panel.get_by_label('实验名称').fill('Synthetic controlled draft')
                await panel.get_by_label('假设').fill('Opening B may improve views')
                await panel.get_by_label('平台报表原指标列').fill('Views')
                await panel.get_by_label('报表开始日期（UTC）').fill('2026-11-10')
                await panel.get_by_label('报表结束日期（UTC）').fill('2026-11-11')
                await panel.get_by_role('button', name='登记实验', exact=True).click()
                await panel.get_by_text('等待符合计划的已核实回执', exact=False).wait_for()
                assert commands[0]['pairs'] == [{'a': 'content-draft', 'b': cloned['id']}]
                assert await panel.get_by_role('button', name='保存观察结果').is_disabled()
                assert await page.evaluate('document.documentElement.scrollWidth === innerWidth')
                ready = True
                await panel.get_by_role('button', name='刷新实验').click()
                await panel.get_by_text('配对差值中位数 5', exact=False).wait_for()
                await panel.get_by_label('结束说明').fill('Fixture report reviewed')
                await panel.get_by_role('button', name='保存观察结果').click()
                await panel.get_by_text('Fixture report reviewed', exact=True).wait_for()
                assert commands[1] == {'expected_version': 1, 'note': 'Fixture report reviewed', 'evidence_hash': 'f' * 64}

    asyncio.run(exercise())
