"""Home switches persist through the normal policy endpoint with synthetic accounts."""
import asyncio
from playwright.async_api import async_playwright, expect
from modules.operations.policy import default_policy
from test_workspace_navigation_ui import console


def test_home_publish_toggle_survives_reload_and_opens_next_draft():
    async def exercise():
        policy = default_policy()
        policy['automation_controls'] = {'continuous_publish_enabled': False}

        async def service(route):
            path = route.request.url
            if path.endswith('/studio:generate'):
                assert route.request.post_data_json['platforms'] == ['X']
                data = {'variants': [{'platform':'X','title':'改写标题','body':'改写正文','hashtags':[]}]}
            elif path.endswith('/operations/policy'):
                if route.request.method == 'PUT':
                    policy.update(route.request.post_data_json)
                data = policy
            elif path.endswith('/content/queue'):
                data = {'controls': policy['automation_controls'], 'items': [
                    {'content_id': 'content-draft', 'platform': 'X', 'status': 'queued'}]}
            else:
                return False
            await route.fulfill(json={'data': data})
            return True

        async def two_platforms(route, state):
            if route.request.method == 'GET':
                draft = next(item for item in state['contents'] if item['id']=='content-draft')
                if len(draft['variants']) == 1:
                    draft['variants'].append({'platform':'YouTube','title':'视频标题','body':'保留的视频文案'})
            return False

        async with async_playwright() as runtime:
            async with console(runtime, service_route=service, state_route=two_platforms,
                               allowed_mutations=('/internal/operations/policy','/internal/content/studio:generate')) as (page, _):
                home = page.locator('#automationHome')
                await expect(home).to_be_visible()
                await expect(home).to_contain_text('工程草稿', timeout=10000)
                await home.get_by_role('button', name='启动自动发布').click()
                await expect(home.get_by_role('button', name='暂停自动发布')).to_be_enabled()
                await page.reload()
                await home.get_by_role('button', name='暂停自动发布').click()
                await expect(home.get_by_role('button', name='启动自动发布')).to_be_enabled()
                assert policy['automation_controls']['continuous_publish_enabled'] is False
                await home.get_by_role('button', name='编辑待发稿件').click()
                await expect(page.locator('#contentEditorPage')).to_be_visible()
                await page.locator('[data-edit-variant="0"]').get_by_role('button', name='重新生成这版文案').click()
                await expect(page.locator('[data-edit-variant="0"] [data-edit-field="body"]')).to_have_value('改写正文')
                await expect(page.locator('[data-edit-variant="1"] [data-edit-field="body"]')).to_have_value('保留的视频文案')
                await page.locator('#editPillar').fill('工程实践')
                await page.get_by_role('button', name='保存修改', exact=True).click()
                await expect(page.locator('#contentEditorPage')).to_be_hidden()
    asyncio.run(exercise())


def test_home_reply_toggle_preserves_other_accounts_and_publication():
    async def exercise():
        accounts = {'fixture-account': {'enabled': False, 'content_ids': ['video-one']},
                    'second': {'enabled': True, 'content_ids': ['video-two']}}
        policy = {**default_policy(), 'reply_controls': {'accounts': accounts},
                  'automation_controls': {'continuous_publish_enabled': True}}

        async def service(route):
            path = route.request.url
            if path.endswith('/operations/policy'):
                if route.request.method == 'PUT':
                    policy.update(route.request.post_data_json)
                data = policy
            elif path.endswith('/douyin/automation'):
                data = {'controls': policy['reply_controls'], 'comments': [
                    {'account_id':'fixture-account', 'author':'测试读者', 'message':'如何导入？',
                     'reply':'打开素材库', 'status':'verified'}], 'jobs': [],
                    'browser_reply_enabled': True, 'scheduler_enabled': True}
            else:
                return False
            await route.fulfill(json={'data': data})
            return True

        async with async_playwright() as runtime:
            async with console(runtime, service_route=service,
                               allowed_mutations=('/internal/operations/policy',)) as (page, _):
                home = page.locator('#automationHome')
                await expect(home).to_contain_text('打开素材库')
                button = home.locator('button[data-account="fixture-account"]')
                await button.click()
                await expect(button).to_have_attribute('data-enable','false')
                await button.click()
                await expect(button).to_have_attribute('data-enable','true')
                assert policy['reply_controls']['accounts'] == accounts
                assert policy['allow_browser_reply'] is True
                assert policy['automation_controls']['continuous_publish_enabled'] is True
    asyncio.run(exercise())

def test_setup_persists_new_account_with_only_required_fields():
    async def exercise():
        initialized = False

        async def empty_workspace(route, state):
            nonlocal initialized
            if not initialized:
                initialized = True
                await route.fulfill(json={'data':{'state':None,'revision':None}})
                return True
            return False

        async with async_playwright() as runtime:
            async with console(runtime, state_route=empty_workspace) as (page, _):
                home = page.locator('#automationHome')
                await home.get_by_role('button', name='添加第一个账号').click()
                await expect(page.locator('#modalAccountOwner')).to_be_hidden()
                await page.locator('#modalAccountPlatform').fill('X')
                await page.locator('#modalAccountName').fill('测试工程账号')
                async with page.expect_response(lambda r: r.url.endswith('/console/state') and r.request.method=='PUT'):
                    await page.locator('#confirmModal').click()
                await page.reload()
                await home.get_by_role('button', name='连接平台账号').click()
                await expect(page.locator('#accountGrid')).to_contain_text('测试工程账号')
    asyncio.run(exercise())
