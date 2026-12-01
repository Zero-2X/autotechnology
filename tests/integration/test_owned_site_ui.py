import asyncio
import json
import mimetypes
from urllib.parse import urlsplit
from zipfile import ZipFile

from playwright.async_api import async_playwright

from test_owned_site_api import SITE, _client, _drafts
from test_workspace_navigation_ui import console


def test_workbench_exports_bilingual_site_and_mobile_reader_switches_language(tmp_path, monkeypatch):
    service_client = _client(tmp_path, monkeypatch)
    saved = service_client.put('/internal/console/state', json={'state': _drafts({'kind': 'original_brief', 'rights_status': 'not_applicable'})})
    assert saved.status_code == 200
    draft_state = saved.json()['data']['state']
    expected_origin = 'https://notes.fixture.test'

    async def exercise():
        async def workbench_state(route, state):
            if route.request.method == 'GET':
                await route.fulfill(json={'data': {'state': {**state, 'contents': draft_state['contents']}, 'revision': 'fixture-revision'}})
                return True
            return False

        async def service(route):
            request = route.request
            path = urlsplit(request.url).path
            if not path.startswith(SITE):
                return False
            kwargs = {}
            if request.method == 'POST':
                kwargs = {'json': request.post_data_json, 'headers': {'Idempotency-Key': request.headers.get('idempotency-key', '')}}
            response = await asyncio.to_thread(service_client.request, request.method, path, **kwargs)
            await route.fulfill(status=response.status_code, body=response.content, headers=dict(response.headers))
            return True

        download_path = tmp_path / 'public-release.zip'
        async with async_playwright() as runtime:
            async with console(runtime, '#/content', state_route=workbench_state, service_route=service,
                               allowed_mutations=(SITE + '/trace/approve', SITE + '/export')) as (page, _):
                await page.set_viewport_size({'width': 390, 'height': 844})
                panel = page.locator('#ownedSitePanel')
                await panel.locator(':scope > summary').click()
                await panel.get_by_text('审批站点文章', exact=True).click()
                await panel.get_by_label('文章地址标识').fill('trace')
                await panel.get_by_label('公开署名').fill('Engineering Team')
                await panel.get_by_label('中文审核稿').select_option(json.dumps({'content_id': 'zh', 'platform': '小红书'}, ensure_ascii=False, separators=(',', ':')))
                await panel.get_by_label('英文审核稿').select_option('{"content_id":"en","platform":"X"}')
                await panel.get_by_label('收录审核说明').fill('Fixture text reviewed')
                await panel.get_by_label('我已核对两篇文章可公开全文及其中的敏感内容').check()
                await panel.get_by_role('button', name='批准收录').click()
                await panel.get_by_text('中英文文章已批准收录。').wait_for()
                await panel.get_by_label('站点访问地址').fill(expected_origin)
                async with page.expect_download() as ready:
                    await panel.get_by_role('button', name='下载完整站点 ZIP').click()
                download = await ready.value
                assert download.suggested_filename == 'knowledge-site.zip'
                await download.save_as(str(download_path))
                assert await page.evaluate('document.documentElement.scrollWidth === innerWidth')

            with ZipFile(download_path) as archive:
                browser = await runtime.chromium.launch(headless=True)
                try:
                    reader = await browser.new_page(viewport={'width': 390, 'height': 844})
                    errors = []
                    reader.on('pageerror', lambda error: errors.append(str(error)))

                    async def static(route):
                        path = urlsplit(route.request.url).path.lstrip('/')
                        if not path or path.endswith('/'):
                            path += 'index.html'
                        if path not in archive.namelist():
                            await route.fulfill(status=404, body='Not found')
                            return
                        mime = mimetypes.guess_type(path)[0] or 'application/octet-stream'
                        await route.fulfill(body=archive.read(path), content_type=mime + '; charset=utf-8')

                    await reader.route(expected_origin + '/**', static)
                    await reader.goto(expected_origin + '/')
                    await reader.get_by_role('heading', name='技术知识站').wait_for()
                    await reader.get_by_role('link', name='可追溯的 <标题>').click()
                    await reader.get_by_role('heading', name='可追溯的 <标题>').wait_for()
                    await reader.get_by_role('link', name='查看英文版').click()
                    await reader.get_by_role('heading', name='Traceable engineering').wait_for()
                    assert reader.url == expected_origin + '/en/articles/trace.html'
                    assert await reader.get_by_role('link', name='RSS', exact=True).get_attribute('href') == '/en/rss.xml'
                    assert await reader.get_by_role('link', name='Atom', exact=True).get_attribute('href') == '/en/atom.xml'
                    assert await reader.evaluate('document.documentElement.scrollWidth === innerWidth')
                    assert await reader.locator('body').evaluate('node => getComputedStyle(node).backgroundColor') == 'rgb(252, 251, 248)'
                    assert not errors
                finally:
                    await browser.close()

    asyncio.run(exercise())
