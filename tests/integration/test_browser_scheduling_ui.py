import asyncio
from copy import deepcopy
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from modules.operations.policy import default_policy
from test_workspace_navigation_ui import console


class Service:
    def __init__(self):
        self.policy=default_policy();self.policy['revision']=1
        self.row={'id':'resource-fixture','platform':'X','account_id':'fixture-account','worker_id':'local',
            'request_key':'fixture','state':'bound','job_id':'fixture-job','handoff_complete':1,'handoff_abandoned':False,'result':{'status':'submitted_unknown'}}
        self.active=[self.row];self.events=[];self.posts=[];self.fail=False

    def snapshot(self):
        return {'config':deepcopy(self.policy['browser_scheduling']),'policy_revision':self.policy['revision'],'worker_id':'local',
            'active':deepcopy(self.active),'events':deepcopy(self.events),
            'counts':{'total':len(self.active),'worker':len(self.active),'platforms':{'X':len(self.active)}}}

    async def route(self,route):
        path=urlsplit(route.request.url).path;method=route.request.method
        if path=='/internal/content/queue':data={'items':[],'controls':{},'scheduling':self.snapshot()}
        elif path=='/internal/operations/browser-scheduling':data=self.snapshot()
        elif path=='/internal/operations/policy':
            if method=='PUT':
                body=route.request.post_data_json;self.posts.append((path,body))
                if body['revision']!=self.policy['revision']:
                    await route.fulfill(status=409,json={'detail':{'message':'版本冲突'}});return True
                self.policy=deepcopy(body);self.policy['revision']+=1
            data={'policy':deepcopy(self.policy)}
        elif path=='/internal/operations/browser-scheduling/resource-fixture:release':
            body=route.request.post_data_json;self.posts.append((path,body))
            if self.fail:
                await route.fulfill(status=503,json={'detail':{'message':'Synthetic resource save outage'}});return True
            assert body['job_id']==self.row['job_id'] and body['window_closed'] is True and len(body['reason'])>=5
            self.active=[];self.events=[{'actor_id':'fixture-operator','occurred_at':1,'details':{'reason':body['reason']}}]
            data=self.snapshot()
        else:return False
        await route.fulfill(json={'data':data});return True


def test_capacity_config_conflict_and_narrow_layout(tmp_path):
    async def exercise():
        service=Service()
        async with async_playwright() as runtime:
            async with console(runtime,'#/publishing',service_route=service.route,allowed_mutations=('/internal/operations/policy',)) as (page,calls):
                panel=page.locator('.browser-scheduling');await panel.wait_for(state='visible')
                await panel.locator('summary').click()
                await page.get_by_label('同时运行上限',exact=True).fill('5')
                service.policy['revision']=2
                await page.get_by_role('button',name='保存任务容量',exact=True).click()
                await panel.get_by_text('运营规则已变化，请刷新任务容量后再保存').wait_for()
                assert not service.posts
                assert await page.get_by_label('同时运行上限',exact=True).input_value()=='5'
                await page.get_by_role('button',name='刷新任务容量',exact=True).click()
                await page.wait_for_function("document.querySelector('#browserCapacityTotal').value==='2'")
                await page.get_by_label('同时运行上限',exact=True).fill('3')
                await page.get_by_role('button',name='保存任务容量',exact=True).click()
                await panel.get_by_text('任务容量已保存；已有任务继续运行，后续领取使用新容量。').wait_for()
                assert len(service.posts)==1
                assert service.posts[0][1]['browser_scheduling']['total_active']==3
                assert 'X' not in service.posts[0][1]['browser_scheduling']['platforms']
                await panel.screenshot(path=str(tmp_path/'scheduling-desktop.png'))
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await panel.screenshot(path=str(tmp_path/'scheduling-mobile.png'))
                await page.set_viewport_size({'width':320,'height':780})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    asyncio.run(exercise())


def test_window_confirmation_survives_poll_and_failed_save(tmp_path):
    async def exercise():
        service=Service();service.fail=True
        path='/internal/operations/browser-scheduling/resource-fixture:release'
        async with async_playwright() as runtime:
            async with console(runtime,'#/publishing',service_route=service.route,allowed_mutations=(path,)) as (page,calls):
                panel=page.locator('.browser-scheduling');await panel.wait_for(state='visible');await panel.locator('summary').click()
                await page.get_by_role('button',name='登记窗口已关闭',exact=True).click()
                note=page.get_by_label('窗口核对说明',exact=True);await note.fill('已核对账号与任务，原浏览器窗口已关闭')
                await page.get_by_label('我已关闭原任务窗口',exact=True).check()
                await page.evaluate("data=>document.dispatchEvent(new CustomEvent('browser-scheduling:update',{detail:data}))",service.snapshot())
                assert await note.input_value()=='已核对账号与任务，原浏览器窗口已关闭'
                await page.get_by_role('button',name='确认释放容量',exact=True).click()
                await panel.get_by_text('Synthetic resource save outage').wait_for()
                assert await note.input_value()=='已核对账号与任务，原浏览器窗口已关闭'
                service.fail=False
                await page.get_by_role('button',name='确认释放容量',exact=True).click()
                await panel.get_by_text('容量已释放；原发布任务和回查记录继续保留。').wait_for()
                assert len(service.posts)==2 and service.active==[]
                assert await panel.locator('[data-resource-close]').count()==0
                assert await panel.locator('img').count()==0
                await panel.screenshot(path=str(tmp_path/'scheduling-released.png'))
    asyncio.run(exercise())


def test_readonly_permissions_and_handoff_do_not_offer_release():
    async def exercise():
        service=Service();service.row['handoff_complete']=0
        async with async_playwright() as runtime:
            async with console(runtime,'#/publishing',service_route=service.route) as (page,calls):
                panel=page.locator('.browser-scheduling');await panel.wait_for(state='visible');await panel.locator('summary').click()
                assert await panel.get_by_role('button',name='登记窗口已关闭',exact=True).count()==0
                service.row['handoff_complete']=1
                await page.evaluate("data=>{window.__consoleCan=()=>false;document.dispatchEvent(new CustomEvent('browser-scheduling:update',{detail:data}))}",service.snapshot())
                assert await panel.get_by_role('button',name='登记窗口已关闭',exact=True).count()==0
                assert await page.get_by_role('button',name='保存任务容量',exact=True).is_disabled()
                assert not service.posts
    asyncio.run(exercise())


def test_legacy_unbound_window_confirmation_sends_no_invented_job_id():
    async def exercise():
        service=Service();service.row.update(job_id=None,legacy_unbound=True,request_key='legacy-unbound:old-content')
        path='/internal/operations/browser-scheduling/resource-fixture:release'
        async with async_playwright() as runtime:
            async with console(runtime,'#/publishing',service_route=service.route,allowed_mutations=(path,)) as (page,calls):
                panel=page.locator('.browser-scheduling');await panel.wait_for(state='visible');await panel.locator('summary').click()
                await panel.get_by_text('原记录未绑定任务 · 内容 old-content').wait_for()
                await page.get_by_role('button',name='登记窗口已关闭',exact=True).click()
                await page.get_by_label('窗口核对说明',exact=True).fill('已确认旧记录对应的原账号窗口全部关闭')
                await page.get_by_label('我已关闭原任务窗口',exact=True).check()
                await page.get_by_role('button',name='确认释放容量',exact=True).click()
                await panel.get_by_text('容量已释放；原发布任务和回查记录继续保留。').wait_for()
                assert service.posts[0][1]['job_id'] is None
    asyncio.run(exercise())
