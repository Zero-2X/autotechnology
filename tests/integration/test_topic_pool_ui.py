import asyncio
from pathlib import Path
import runpy
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[2]


def test_topic_pool_curation_desktop_mobile_and_fixed_snapshot_navigation(tmp_path):
    helper=runpy.run_path(str(ROOT/'tests/integration/test_workspace_navigation_ui.py'))
    screenshots=ROOT/'.local/quality-pilot/browser-c03';screenshots.mkdir(parents=True,exist_ok=True)
    source_ids=[str(uuid4()),str(uuid4())]
    snapshots=[str(uuid4()),str(uuid4())]
    options=[
        {'source_id':source_ids[0],'snapshot_id':snapshots[0],'snapshot_hash':'a'*64,'snapshot_status':'captured','source_locale':'zh-CN','source_language':'zh','rights_status':'verified','can_add':True,'title':'Vector cache eviction','author':'Synthetic CN author','source_url':'https://fixture.test/zh','topics':['cache']},
        {'source_id':source_ids[1],'snapshot_id':snapshots[1],'snapshot_hash':'b'*64,'snapshot_status':'usable','source_locale':'en-US','source_language':'en','rights_status':'pending','can_add':True,'title':'Cache invalidation patterns','author':'Synthetic EN author','source_url':'https://fixture.test/en','topics':['cache']},
    ]
    families=[];calls=[]

    async def exercise():
        async with async_playwright() as runtime:
            async with helper['console'](runtime) as (page,other_calls):
                async def bridge(route):
                    request=route.request;url=urlsplit(request.url);path=url.path;calls.append((request.method,path))
                    if path=='/internal/topic-pool/source-options' and request.method=='GET':data={'items':options,'total':len(options),'offset':0,'limit':100}
                    elif path=='/internal/topic-pool/families' and request.method=='GET':data={'items':families.copy(),'total':len(families),'offset':0,'limit':100}
                    elif request.method=='POST' and path=='/internal/topic-pool/families':
                        command=request.post_data_json
                        data={'id':str(uuid4()),'org_id':str(uuid4()),'canonical_topic':command['canonical_topic'],'notes':command.get('notes',''),'status':'active','revision':1,'directions':[],'bidirectional':False,'candidate_count':0,'candidates':[]}
                        families.insert(0,data)
                    elif request.method=='POST' and path.startswith('/internal/topic-pool/families/') and path.endswith('/candidates'):
                        family_id=path.split('/')[-2];family=next(item for item in families if item['id']==family_id);command=request.post_data_json
                        option=next(item for item in options if item['snapshot_id']==command['snapshot_id']);direction='zh_to_en' if option['source_language']=='zh' else 'en_to_zh'
                        candidate={'id':str(uuid4()),'org_id':family['org_id'],'family_id':family_id,'source_id':option['source_id'],'snapshot_id':option['snapshot_id'],'snapshot_hash':option['snapshot_hash'],'source_locale':option['source_locale'],'source_region':command['source_region'],'target_locale':command['target_locale'],'direction':direction,'editorial_angle':command['editorial_angle'],'status':'active','revision':1,'source':{'snapshot_status':option['snapshot_status'],'rights_status':option['rights_status'],'title':option['title'],'author':option['author'],'source_url':option['source_url'],'topics':option['topics']}}
                        family['candidates'].append(candidate);family['candidate_count']=len(family['candidates']);family['directions']=sorted({item['direction'] for item in family['candidates'] if item['status']=='active'});family['bidirectional']=family['directions']==['en_to_zh','zh_to_en'];data=candidate
                    elif request.method=='POST' and '/candidates/' in path and path.endswith(':archive'):
                        candidate_id=path.split('/candidates/')[1].removesuffix(':archive');candidate=next(candidate for family in families for candidate in family['candidates'] if candidate['id']==candidate_id);candidate['status']='archived';candidate['revision']+=1
                        family=next(item for item in families if item['id']==candidate['family_id']);family['directions']=sorted({item['direction'] for item in family['candidates'] if item['status']=='active'});family['bidirectional']=family['directions']==['en_to_zh','zh_to_en'];data=candidate
                    else:
                        await route.fulfill(status=404,json={'detail':{'message':'Unexpected topic pool request'}});return
                    await route.fulfill(json={'data':data})

                async def snapshot(route):
                    snapshot_id=urlsplit(route.request.url).path.rsplit('/',1)[-1]
                    option=next(item for item in options if item['snapshot_id']==snapshot_id)
                    data={'source':{'id':option['source_id'],'canonical_url':option['source_url'],'status':'active'},'snapshot':{'id':snapshot_id,'status':option['snapshot_status'],'content_hash':option['snapshot_hash'],'captured_at':'2026-11-03T00:00:00Z'},
                        'material':{'title':option['title'],'author':option['author'],'language':option['source_locale'],'topics':option['topics'],'excerpt':'Synthetic fixed snapshot excerpt.','collection_basis':'owned','collection_note':'Synthetic source.'},'material_available':True,'rights_record':None,'rights_versions':[],'revision':0,'excerpt_hash':'c'*64}
                    await route.fulfill(json={'data':data})

                await page.route('**/internal/topic-pool/**',bridge)
                await page.route('**/internal/content/sources/snapshots/**',snapshot)
                await page.evaluate("showView('sources')")
                await page.wait_for_function("document.querySelector('#topicPoolPanel [data-topic-family-list]')")
                await page.wait_for_function("document.querySelector('[data-topic-status]')?.textContent.includes('0 个主题系列')")

                await page.locator('[data-topic-new-family]').click()
                await page.locator('[data-topic-family-form] [name=canonical_topic]').fill('缓存一致性与恢复')
                await page.locator('[data-topic-family-form] [name=notes]').fill('合成 UI 测试建立的跨语种主题。')
                await page.locator('[data-topic-family-form] [type=submit]').click()
                await page.get_by_role('button',name='缓存一致性与恢复').wait_for()
                await page.locator('[data-topic-new-candidate]').click()
                form=page.locator('[data-topic-candidate-form]')
                await form.locator('[name=snapshot_id]').select_option(snapshots[0])
                await form.locator('[name=source_region]').select_option('CN')
                await form.locator('[name=target_locale]').select_option('en-US')
                await form.locator('[name=editorial_angle]').fill('解释缓存淘汰如何影响读写放大。')
                await form.locator('[type=submit]').click()
                await page.wait_for_function("document.querySelector('[data-topic-family-detail]')?.textContent.includes('Vector cache eviction')")
                await page.locator('[data-topic-new-candidate]').click()
                form=page.locator('[data-topic-candidate-form]')
                await form.locator('[name=snapshot_id]').select_option(snapshots[1])
                await form.locator('[name=source_region]').select_option('US')
                await form.locator('[name=target_locale]').select_option('zh-CN')
                await form.locator('[name=editorial_angle]').fill('从恢复时间预算重新分析缓存失效。')
                await form.locator('[type=submit]').click()
                await page.wait_for_function("document.querySelector('[data-topic-family-detail]')?.textContent.includes('双向已有来源')")
                detail_text=await page.locator('[data-topic-family-detail]').inner_text()
                assert '有核验记录' in detail_text and '用途待核验' in detail_text

                await page.set_viewport_size({'width':1440,'height':1000})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'topic-pool-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'topic-pool-mobile.png'),full_page=True)

                await page.locator('[data-source-open]').first.click()
                await page.locator('#sourceLibraryDetail h2').get_by_text('Vector cache eviction',exact=True).wait_for()
                assert 'Synthetic fixed snapshot excerpt.' in await page.locator('#sourceLibraryDetail').inner_text()

                await page.locator('[data-topic-archive]').first.click()
                archive=page.locator('[data-topic-archive-form]')
                await archive.locator('[name=reason]').fill('合成测试，验证候选软归档。')
                await archive.locator('[type=submit]').click()
                await page.wait_for_function("document.querySelector('[data-topic-family-detail]')?.textContent.includes('另一方向待补充')")
                assert '另一方向待补充' in await page.locator('[data-topic-family-detail]').inner_text()
                assert all(path.startswith('/internal/topic-pool') or path.startswith('/internal/content/sources/snapshots/') for _,path in calls)
                assert all(host in {'fixture.test','127.0.0.1','localhost'} for _,_,host in other_calls)
    asyncio.run(exercise())
