"""Media workbench with intercepted synthetic services and no actual media writes."""
import asyncio
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from test_workspace_navigation_ui import console


ROOT=Path(__file__).resolve().parents[2]


def test_media_download_link_appears_only_after_valid_ticket_response():
    async def exercise():
        issue_path = '/internal/media/assets/fixture-asset:download-ticket'
        download_path = '/internal/media/assets/fixture-asset/ticket-download/' + 'a' * 32
        issues = []

        async def service(route):
            path = urlsplit(route.request.url).path
            if path == '/internal/media/assets':
                row = {'id': 'fixture-asset', 'kind': 'image', 'content_hash': 'a' * 64, 'size_bytes': 128}
                isolated = {**row, 'id': 'quarantined-asset', 'lifecycle_state': 'quarantined'}
                data = {'items': [row, isolated], 'total_assets': 2, 'total_bytes': 256, 'short_download_available': True}
            elif path == issue_path and route.request.method == 'POST':
                issues.append(route.request.post_data_json)
                data = {'path': 'https://example.invalid/' if len(issues) == 1 else download_path, 'expires_in': 60}
            else:
                return False
            await route.fulfill(json={'data': data})
            return True

        async with async_playwright() as runtime:
            async with console(runtime, '#/settings', service_route=service, allowed_mutations=(issue_path,)) as (page, _):
                panel = page.locator('#mediaWorkspace')
                await panel.locator('> summary').click()
                await panel.locator('.media-entry > summary').first.click()
                await panel.locator('.media-entry > summary').last.click()
                quarantined = panel.locator('.media-entry').last
                assert await quarantined.get_by_text('已隔离 · 恢复后可下载').is_visible()
                assert await quarantined.locator('[data-media-ticket]').count() == 0
                button = panel.get_by_role('button', name='生成短时下载链接')
                link = panel.locator('[data-media-ticket-link]')
                assert not await link.is_visible() and await link.get_attribute('href') is None
                await button.click()
                await panel.get_by_text('下载链接响应不完整').wait_for()
                assert await link.get_attribute('href') is None
                await button.click()
                await link.wait_for(state='visible')
                assert urlsplit(await link.get_attribute('href')).path == download_path
                assert issues == [{}, {}]
    asyncio.run(exercise())


def test_workbench_cleanup_preview_refreshes_and_hides_candidates_when_scan_is_incomplete():
    async def exercise():
        asset_path = '/internal/media/assets/fixture-asset'
        checks = []

        async def service(route):
            path = urlsplit(route.request.url).path
            row = {'id': 'fixture-asset', 'kind': 'image', 'content_hash': 'a' * 64, 'size_bytes': 128,
                   'lifecycle_state': 'active', 'lifecycle_revision': 0}
            if path == '/internal/media/assets':
                data = {'items': [row], 'total_assets': 1, 'total_bytes': 128}
            elif path == asset_path + '/lifecycle':
                checks.append(route.request.method)
                reasons = ['history_reference'] if len(checks) == 2 else []
                data = {**row, 'reference_check': 'complete', 'protection_reasons': reasons,
                        'cleanup_preview': {'operation': 'quarantine', 'eligible': not reasons, 'blocking_reasons': reasons}}
                if len(checks) == 3:
                    data.update(reference_check='incomplete', cleanup_preview=None, maintenance_busy=True)
            else:
                return False
            await route.fulfill(json={'data': data})
            return True

        async with async_playwright() as runtime:
            async with console(runtime, '#/settings', service_route=service) as (page, _):
                panel = page.locator('#mediaWorkspace')
                await panel.locator('> summary').click()
                await panel.locator('.media-entry > summary').click()
                inspect = panel.get_by_role('button', name='核对状态与引用')
                await inspect.click()
                await panel.get_by_text('当前检查通过，停机后须重新预览并核对文件。', exact=False).wait_for()
                await inspect.click()
                await panel.get_by_text('当前受阻 · 历史引用', exact=False).wait_for()
                await inspect.click()
                await panel.get_by_text('媒体写入尚未完成，请稍后重新核对。').wait_for()
                assert await panel.get_by_text('隔离预览', exact=True).count() == 0
                assert checks == ['GET', 'GET', 'GET']
    asyncio.run(exercise())


def test_workbench_restore_uses_inspected_revision_and_does_not_retry_stale_request():
    async def exercise():
        asset_path = '/internal/media/assets/fixture-asset'
        revision, state = 7, 'quarantined'
        posts = []

        async def service(route):
            nonlocal revision, state
            path = urlsplit(route.request.url).path
            row = {'id': 'fixture-asset', 'kind': 'image', 'content_hash': 'a' * 64, 'size_bytes': 128,
                   'lifecycle_state': state, 'lifecycle_revision': revision}
            if path == '/internal/media/assets':
                data = {'items': [row], 'total_assets': 1, 'total_bytes': 128, 'short_download_available': True}
            elif path == asset_path + '/lifecycle':
                data = {**row, 'can_restore': state == 'quarantined', 'reference_check': 'complete',
                        'protection_reasons': ['history_reference'], 'purge_available_at': 1794300000,
                        'cleanup_preview': {'operation': 'purge', 'eligible': False,
                                            'blocking_reasons': ['history_reference', 'purge_grace_period']}}
            elif path == asset_path + ':restore' and route.request.method == 'POST':
                posts.append(route.request.post_data_json)
                if len(posts) == 1:
                    revision = 9
                    await route.fulfill(status=409, json={'detail': {'message': '当前隔离版本已变化，请刷新后恢复'}})
                    return True
                state = 'active'
                data = {**row, 'lifecycle_state': state, 'lifecycle_revision': revision + 1}
            else:
                return False
            await route.fulfill(json={'data': data})
            return True

        async with async_playwright() as runtime:
            async with console(runtime, '#/settings', service_route=service,
                               allowed_mutations=(asset_path + ':restore',)) as (page, _):
                panel = page.locator('#mediaWorkspace')
                await panel.locator('> summary').click()
                await panel.locator('.media-entry > summary').click()
                inspect = panel.get_by_role('button', name='核对状态与引用')
                await inspect.click()
                await panel.get_by_text('当前保护：历史引用。', exact=False).wait_for()
                assert await panel.get_by_text('当前受阻 · 历史引用 / 隔离宽限期未满', exact=False).is_visible()
                await panel.get_by_label('恢复说明').fill('fixture reason')
                await panel.get_by_role('button', name='恢复私有副本').click()
                await panel.get_by_text('当前隔离版本已变化，请刷新后恢复').wait_for()
                assert posts == [{'expected_revision': 7, 'reason': 'fixture reason'}]
                await inspect.click()
                await panel.get_by_label('恢复说明').fill('confirmed reason')
                await panel.get_by_role('button', name='恢复私有副本').click()
                await panel.get_by_text('已恢复私有副本，可以重新申请下载链接。').wait_for()
                assert posts[-1] == {'expected_revision': 9, 'reason': 'confirmed reason'}
                await panel.locator('.media-entry > summary').click()
                assert await panel.get_by_role('button', name='生成短时下载链接').is_visible()
    asyncio.run(exercise())


def test_media_workbench_lazy_registration_retention_and_mobile():
    async def exercise():
        writes=[];reads=[];held=[]
        item={'id':'fixture-asset','kind':'image','content_hash':'a'*64,'size_bytes':1024,'provenance':{'origin_verification':'operator_declared'},'parents':[],'holds':held,'protection_reasons':['history_reference']}
        async def service(route):
            path=urlsplit(route.request.url).path
            if not path.startswith('/internal/media/'):return False
            if route.request.method=='GET':
                reads.append(path)
                await route.fulfill(json={'data':{'items':[item],'total_assets':1,'total_bytes':1024,'reference_check':'complete'}})
            else:
                body=route.request.post_data_json;writes.append((path,body))
                if path.endswith(':register'):data={'registered':[item],'errors':[]}
                elif path.endswith(':retain'):held.append({'reason':body['reason'],'system':False});data=item
                else:held.clear();data=item
                await route.fulfill(json={'data':data})
            return True
        allowed=('/internal/media/drafts/content-draft:register','/internal/media/assets/fixture-asset:retain','/internal/media/assets/fixture-asset:release-retention')
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings',service_route=service,allowed_mutations=allowed) as (page,calls):
                panel=page.locator('#mediaWorkspace')
                assert not await panel.evaluate('e=>e.open') and not reads
                await panel.locator('> summary').click()
                await panel.locator('.media-entry').wait_for()
                assert len(reads)==1
                await page.locator('#mediaDraftSelect').select_option('content-draft')
                await panel.get_by_role('button',name='登记稿件素材',exact=True).click()
                await page.wait_for_function("document.querySelector('[data-media-status]').textContent.includes('已登记 1 个素材')")
                assert writes[0]==(allowed[0],{'expected_revision':'fixture-revision'})
                entry=panel.locator('.media-entry');await entry.locator('> summary').click()
                assert '操作者声明（未独立核实）' in await entry.inner_text()
                await entry.locator('input[name=reason]').fill('<img src=x onerror=bad()>')
                await entry.get_by_role('button',name='保留此素材',exact=True).click()
                await page.wait_for_function("document.querySelector('[data-media-status]').textContent==='已保存保留说明。'")
                assert writes[-1][1]['reason']=='<img src=x onerror=bad()>'
                assert not await panel.locator('img[src=x]').count()
                await panel.locator('.media-entry > summary').click()
                await panel.get_by_role('button',name='解除我的人工保留',exact=True).click()
                await page.wait_for_function("document.querySelector('[data-media-status]').textContent.includes('已解除本人的人工保留')")
                assert len(writes)==3 and not held
                await panel.locator('.media-entry > summary').click()
                screenshots=ROOT/'.local/quality-pilot/browser-g03-catalog-20261104';screenshots.mkdir(parents=True,exist_ok=True)
                await page.screenshot(path=str(screenshots/'media-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                await panel.scroll_into_view_if_needed()
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'media-mobile.png'),full_page=True)
    asyncio.run(exercise())


def test_media_registration_conflict_is_visible_and_not_retried():
    async def exercise():
        writes=[]
        async def service(route):
            if '/internal/media/' not in route.request.url:return False
            if route.request.method=='GET':await route.fulfill(json={'data':{'items':[],'total_assets':0,'total_bytes':0,'reference_check':'not_required'}})
            else:
                writes.append(route.request.post_data_json)
                await route.fulfill(status=409,json={'detail':{'message':'稿件版本已变化，请刷新后登记'}})
            return True
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings',service_route=service,allowed_mutations=('/internal/media/drafts/content-draft:register',)) as (page,calls):
                await page.locator('#mediaWorkspace > summary').click()
                await page.locator('#mediaDraftSelect').select_option('content-draft')
                button=page.get_by_role('button',name='登记稿件素材',exact=True)
                await button.click()
                await page.wait_for_function("document.querySelector('[data-media-status]').textContent.includes('稿件版本已变化')")
                assert len(writes)==1 and not await button.is_disabled()
    asyncio.run(exercise())


def test_media_paging_uses_server_cursor_and_returns_to_first_page():
    async def exercise():
        requests=[]
        async def service(route):
            url=urlsplit(route.request.url)
            if url.path!='/internal/media/assets':return False
            requests.append(url.query)
            second=url.query=='before=first-anchor'
            item={'id':'second-asset' if second else 'first-anchor','kind':'image','content_hash':'a'*64,'size_bytes':10,'provenance':{},'parents':[],'holds':[],'protection_reasons':[]}
            await route.fulfill(json={'data':{'items':[item],'total_assets':101,'total_bytes':1010,'reference_check':'complete','next_before':None if second else 'first-anchor'}})
            return True
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings',service_route=service) as (page,calls):
                panel=page.locator('#mediaWorkspace');await panel.locator('> summary').click()
                await panel.get_by_text('第 1 页，当前 1 个',exact=False).wait_for()
                await panel.get_by_role('button',name='下一页').click()
                await panel.get_by_text('第 2 页，当前 1 个',exact=False).wait_for()
                assert await panel.get_by_role('button',name='下一页').is_disabled()
                await panel.get_by_role('button',name='上一页').click()
                await panel.get_by_text('第 1 页，当前 1 个',exact=False).wait_for()
                assert requests==['','before=first-anchor','']
    asyncio.run(exercise())


def test_reference_preview_is_explicitly_read_only_and_displays_unmatched_items():
    async def exercise():
        requests=[]
        async def service(route):
            url=urlsplit(route.request.url)
            if url.path=='/internal/media/assets':
                data={'items':[],'total_assets':2,'total_bytes':2048,'reference_check':'complete'}
            elif url.path=='/internal/media/reference-preview':
                requests.append(route.request.method)
                data={'items':[{'id':'unmatched-fixture','kind':'image','size_bytes':1024,'protection_reasons':[]},
                               {'id':'protected-fixture','kind':'video','size_bytes':1024,'protection_reasons':['retained']}],
                      'protected':1,'observed_unmatched':1,'total_bytes':2048,'cleanup_authorized':False}
            else:return False
            await route.fulfill(json={'data':data});return True
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings',service_route=service) as (page,calls):
                panel=page.locator('#mediaWorkspace');await panel.locator('> summary').click()
                await panel.get_by_role('button',name='查看引用概览').click()
                await panel.get_by_text('此结果仅供核对，不能据此删除素材；生成和发布中的引用可能随后变化。').wait_for()
                assert 'unmatched-fixture' in await panel.locator('[data-media-preview-result]').inner_text()
                assert requests==['GET']
                await panel.get_by_role('button',name='刷新清单').click()
                await page.wait_for_function("!document.querySelector('[data-media-preview-result]').textContent")
    asyncio.run(exercise())


def test_late_preview_is_discarded_when_panel_is_closed_and_reopened():
    async def exercise():
        started=asyncio.Event();release=asyncio.Event();reads=[]
        async def service(route):
            url=urlsplit(route.request.url)
            if url.path=='/internal/media/assets':
                reads.append(url.path)
                await route.fulfill(json={'data':{'items':[],'total_assets':0,'total_bytes':0,'reference_check':'not_required'}})
                return True
            if url.path=='/internal/media/reference-preview':
                started.set();await release.wait()
                await route.fulfill(json={'data':{'items':[],'protected':0,'observed_unmatched':0,'total_bytes':0,'cleanup_authorized':False}})
                return True
            return False
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings',service_route=service) as (page,calls):
                panel=page.locator('#mediaWorkspace');summary=panel.locator('> summary')
                await summary.click();await panel.get_by_role('button',name='查看引用概览').click()
                await asyncio.wait_for(started.wait(),timeout=5)
                await summary.click();await summary.click();release.set()
                await page.wait_for_function("!document.querySelector('[data-media-preview-result]').textContent && !document.querySelector('[data-media-preview]').disabled")
                assert len(reads)>=2
    asyncio.run(exercise())
