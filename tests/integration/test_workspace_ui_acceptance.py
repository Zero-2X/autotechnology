"""Complete U03-U06 interaction acceptance over synthetic, intercepted services."""
import asyncio
from copy import deepcopy
from pathlib import Path

from playwright.async_api import async_playwright
from test_workspace_navigation_ui import console

SHOTS=Path('.local/quality-pilot/browser-u03-u06')


async def visible_ids(page,selector,attribute):
    return await page.locator(selector+':visible').evaluate_all('(rows,key)=>rows.map(row=>row.getAttribute(key))',attribute)


async def shot(page,name):
    SHOTS.mkdir(parents=True,exist_ok=True)
    await page.screenshot(path=str(SHOTS/(name+'.png')),full_page=True)


def test_home_priority_counts_navigation_and_completed_exclusions():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/overview') as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.evaluate("""() => {
                    state.settings.operationsPolicy={emergency_stop:true,emergency_stop_reason:'Synthetic stop'};
                    state.accounts=[{id:'a',name:'Needs login',platform:'X',status:'login_required'},
                        {id:'b',name:'Ready account',platform:'YouTube',status:'connected'},
                        {id:'demo',name:'Excluded demo',platform:'X',status:'demo'}];
                    state.contents=[{id:'feature',title:'Draft feature',body:'Read the draft',status:'draft'},
                        {id:'review',title:'Review content',status:'review'}, {id:'ready',title:'Ready content',status:'ready'},
                        {id:'results',title:'Results',status:'submitted',deliveries:{X:{status:'failed'},YouTube:{status:'outcome_unknown'},Bilibili:{status:'verification_required'},TikTok:{status:'submitted'}}},
                        {id:'no-receipt',title:'No receipt',status:'submitted'},
                        {id:'complete',title:'Complete content',status:'published',deliveries:{X:{status:'verified'}}}];
                    state.inbox=['sent_unverified','reply_submitted','escalated','human_owned','open','open','done','verified'].map((status,i)=>({id:'thread-'+i,status,risk:i===4?'high':'low',messages:[]}));
                    state.tasks=[{id:'todo',title:'Pending',status:'todo',priority:'high'},{id:'doing',title:'Running',status:'doing'}, {id:'done',title:'Done',status:'done'}];
                    renderAll();
                }""")
                rows=page.locator('.work-attention-row')
                assert await rows.locator('strong').all_text_contents()==['全局自动操作已停止','发布结果需要跟进','账号连接待处理','评论与私信待处理','内容等待审核','内容已就绪','运营任务未完成']
                assert await rows.locator('b').all_text_contents()==['1','5','1','6','1','1','2']
                assert '1 项失败 · 2 项结果未知/需核实 · 2 项等待平台回执' in await rows.nth(1).inner_text()
                assert '2 项发送结果待核实 · 3 项转人工 · 1 项普通待处理' in await rows.nth(3).inner_text()
                assert await page.locator('.work-attention-count').inner_text()=='17 项'
                assert '未指定账号' in await page.locator('.work-feature-copy').inner_text()
                await shot(page,'home-attention-desktop')
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await shot(page,'home-attention-mobile')
                before=await page.evaluate('workspaceFingerprint(state)')
                targets=await rows.evaluate_all('rows=>rows.map(row=>row.dataset.workNav)')
                boundary=len(calls)
                for target in targets:
                    await page.locator(f'.work-attention-row[data-work-nav="{target}"]').click()
                    await page.wait_for_function('(route)=>__workspaceNavigation.current===route',arg=target)
                    await page.evaluate("__workspaceNavigation.go('overview')")
                assert await page.evaluate('workspaceFingerprint(state)')==before
                assert all(method in {'GET','HEAD'} for method,_,_ in calls[boundary:])
    asyncio.run(exercise())


def test_home_loading_empty_creation_and_recent_preview():
    async def exercise():
        gate=asyncio.Event()
        async def delayed(request,state):
            if request.request.method=='GET':
                await gate.wait();await request.fulfill(json={'data':{'state':deepcopy(state),'revision':'fixture'}});return True
            return False
        async with async_playwright() as runtime:
            async with console(runtime,'#/overview',state_route=delayed,wait_loaded=False) as (page,calls):
                await page.wait_for_function('window.__workspaceStateView')
                assert await page.locator('#view-overview .workspace-view-state').is_visible()
                assert not await page.locator('.work-attention-row').count()
                gate.set();await page.wait_for_function('serverStateLoaded')
                await page.wait_for_load_state('networkidle')
                await page.evaluate("state.settings.operationsPolicy={emergency_stop:false};state.accounts=[{id:'a',name:'Ready',platform:'X',status:'connected'}];state.tasks=[{id:'done',status:'done'}];state.inbox=[{id:'done',status:'done'},{id:'verified',status:'verified'}];state.contents=[{id:'complete',title:'Saved publication',body:'Saved body',status:'published',deliveries:{X:{status:'verified'}}}];renderAll()")
                assert await page.locator('.work-clear').is_visible()
                assert await page.locator('[data-work-create]').is_visible()
                await page.locator('[data-work-create]').click()
                assert await page.locator('#modalContentTitle').is_visible()
                await page.locator('#cancelModal').click()
                assert await page.locator('.work-recent-row').count()==1
                await page.locator('.work-recent-row').click()
                assert 'Saved body' in await page.locator('#modalBody').inner_text()
                assert not await page.locator('#modalBody [data-work-edit]').count()
                await page.locator('#cancelModal').click()
                await shot(page,'home-empty-desktop')
    asyncio.run(exercise())


async def library_fixture(page):
    await page.evaluate("""() => {
      state.accounts=[{id:'a',name:'AccountNeedle',platform:'X',status:'connected'},{id:'b',name:'Second account',platform:'YouTube',status:'connected'}];
      const common={status:'review',updated:'Synthetic',pillar:'Engineering'};
      state.contents=[{...common,id:'gamma',title:'Gamma note',body:'Third draft',account:'Unassigned legacy',variants:[{platform:'Bilibili',title:'Third',body:'Third'}]},
        {...common,id:'IDNeedle',title:'AlphaTitle',body:'BodyNeedle',pillar:'PillarNeedle',accountId:'a',account:'AccountNeedle',variants:[{platform:'X',title:'VariantTitleNeedle',body:'VariantBodyNeedle',locale:'en-US'}],mediaData:'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aZ1EAAAAASUVORK5CYII='},
        {...common,id:'beta',title:'Beta video',body:'Second draft',accountId:'b',account:'Second account',variants:[{platform:'YouTube',title:'Video',body:'Video draft',video:{video_path:'synthetic.mp4'}}]}];
      renderContent();
    }""")


def test_library_all_search_fields_combined_filters_and_read_only_views():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/content/review') as (page,calls):
                await page.wait_for_load_state('networkidle');await library_fixture(page)
                before=await page.evaluate('JSON.stringify(state)');boundary=len(calls)
                for term in ['ALPHATITLE','bodyneedle','pillarneedle','accountneedle','idneedle','varianttitleneedle','variantbodyneedle','en-US','X']:
                    await page.locator('#contentSearch').fill(term)
                    assert await visible_ids(page,'#contentGrid .content-card','data-content-id')==['IDNeedle'],term
                    assert await page.locator('#workspaceContentCount').inner_text()=='显示 1 / 3 条'
                await page.locator('#contentSearch').fill('')
                await page.locator('#workspaceContentAccount').select_option('account:b')
                await page.locator('#workspaceContentType').select_option('video')
                assert await visible_ids(page,'#contentGrid .content-card','data-content-id')==['beta']
                await page.locator('#workspaceContentAccount').select_option('all')
                await page.locator('#workspaceContentType').select_option('article')
                assert await visible_ids(page,'#contentGrid .content-card','data-content-id')==['gamma','IDNeedle']
                await page.locator('#workspaceContentType').select_option('all')
                for option,expected in [('title-asc',['IDNeedle','beta','gamma']),('title-desc',['gamma','beta','IDNeedle']),('default',['gamma','IDNeedle','beta'])]:
                    await page.locator('#workspaceContentSort').select_option(option)
                    assert await visible_ids(page,'#contentGrid .content-card','data-content-id')==expected
                image=page.locator('[data-content-id="IDNeedle"] .content-card-media img')
                src=await image.get_attribute('src')
                await page.locator('[data-content-layout="list"]').click()
                assert await page.locator('#contentGrid').evaluate("e=>e.classList.contains('workspace-content-grid-list')")
                await shot(page,'library-list-desktop')
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await shot(page,'library-list-mobile')
                await page.locator('[data-content-layout="gallery"]').click()
                assert await image.get_attribute('src')==src
                assert await page.locator('[data-content-editor-open]').count()==3
                assert await page.evaluate('JSON.stringify(state)')==before
                assert all(method in {'GET','HEAD'} for method,_,_ in calls[boundary:])
    asyncio.run(exercise())


def test_library_real_empty_and_filtered_reset_restore_navigation():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/content/review') as (page,calls):
                await page.wait_for_load_state('networkidle');await library_fixture(page)
                await page.locator('[data-content-layout="list"]').click()
                await page.locator('#workspaceContentSort').select_option('title-desc')
                await page.locator('#workspaceContentAccount').select_option('account:b')
                await page.locator('#contentSearch').fill('No such draft')
                assert '没有符合条件的内容' in await page.locator('#workspaceContentEmpty').inner_text()
                await page.locator('[data-content-library-clear]').click()
                await page.wait_for_function("__workspaceNavigation.current==='content'")
                assert await page.locator('#contentFilter').input_value()=='all'
                assert await page.locator('#workspaceContentSort').input_value()=='default'
                assert await page.locator('#workspaceContentAccount').input_value()=='all'
                assert await page.locator('[data-content-layout="gallery"]').get_attribute('aria-pressed')=='true'
                assert len(await visible_ids(page,'#contentGrid .content-card','data-content-id'))==3
                await page.evaluate('state.contents=[];renderContent()')
                assert '内容库还没有内容' in await page.locator('#workspaceContentEmpty').inner_text()
                assert await page.locator('#workspaceContentCount').inner_text()=='显示 0 / 0 条'
                assert not await page.locator('[data-content-library-clear]').count()
    asyncio.run(exercise())


def test_editor_preview_multiplatform_atomic_validation_and_legacy_save_rules():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/content/ready') as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.evaluate("""() => {
                  const item=state.contents.find(c=>c.id==='content-ready');item.pillar='Engineering';
                  item.variants=[{platform:'X',title:'Original X title',body:'Original X body',hashtags:['#old'],thread:['Old thread']},
                    {platform:'YouTube',title:'Original video title',body:'Original video body',hashtags:['#video']}];
                  item.contributionRecords=[{id:'claim-record',stale:false,contribution_kind:'experiment'}];renderContent();
                }""")
                await page.locator('#workspaceContentAccount').select_option('account:fixture-account')
                await page.locator('#workspaceContentSort').select_option('title-desc')
                await page.locator('[data-content-id="content-ready"] .content-title-open').click()
                await page.locator('#modalBody [data-work-edit]').click()
                assert await page.locator('#contentEditorPage').is_visible()
                assert await page.locator('#modalBackdrop').evaluate("e=>!e.classList.contains('open')")
                assert await page.locator('[data-edit-variant]').count()==2
                assert await page.locator('[data-edit-variant="1"] [data-edit-field="body"]').input_value()=='Original video body'
                assert 'Synthetic Engineering' in await page.locator('[data-editor-account]').inner_text()
                assert 'X · YouTube' in await page.locator('[data-editor-platforms]').inner_text()
                assert not await page.locator('#contentEditorPage [data-auto-publish],#contentEditorPage [data-publish-id],#contentEditorPage [data-account-open]').count()
                before=await page.evaluate("JSON.stringify(state.contents.find(c=>c.id==='content-ready'))")
                xbody='🙂'*285+'\n\nSecond paragraph'
                await page.locator('[data-edit-variant="0"] [data-edit-field="body"]').fill(xbody)
                await page.locator('#editPillar').fill('')
                await page.locator('[data-editor-save]').click()
                assert await page.evaluate("JSON.stringify(state.contents.find(c=>c.id==='content-ready'))")==before
                await page.locator('#editPillar').fill('Engineering')
                await page.locator('[data-edit-variant="1"] [data-edit-field="body"]').fill('')
                await page.locator('[data-editor-save]').click()
                assert await page.locator('#contentEditorPage').is_visible()
                assert await page.evaluate("JSON.stringify(state.contents.find(c=>c.id==='content-ready'))")==before
                assert await page.locator('[data-edit-variant="0"] [data-edit-field="body"]').input_value()==xbody
                await page.locator('[data-edit-variant="1"] [data-edit-field="title"]').fill('Updated video title')
                await page.locator('[data-edit-variant="1"] [data-edit-field="body"]').fill('Updated video body')
                await page.locator('[data-edit-variant="1"] [data-edit-field="hashtags"]').fill('#new   #engineering')
                await page.locator('[data-editor-save]').click()
                await page.wait_for_function('!__contentEditorPage.active && !workspaceStateMeta.pending')
                saved=await page.evaluate("state.contents.find(c=>c.id==='content-ready')")
                assert saved['status']=='review' and 'approval' not in saved
                assert saved['body']==xbody and saved['variants'][0]['thread']==['🙂'*280,'🙂'*5,'Second paragraph']
                assert saved['variants'][1]['body']=='Updated video body'
                assert saved['variants'][1]['hashtags']==['#new','#engineering']
                assert saved['contributionRecords'][0]['stale'] and saved['contributionRecords'][0]['stale_reason']=='variant_edited'
                assert await page.locator('#contentFilter').input_value()=='ready'
                assert await page.locator('#workspaceContentAccount').input_value()=='account:fixture-account'
                assert await page.locator('#workspaceContentSort').input_value()=='title-desc'
                assert not await page.locator('[data-content-id="content-ready"]').count()
    asyncio.run(exercise())


def test_editor_single_form_validation_back_navigation_and_published_guards():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/content') as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.evaluate("const c=state.contents.find(c=>c.id==='content-draft');delete c.variants;c.pillar='Engineering';c.hashtags=['#original'];renderContent()")
                await page.locator('[data-content-editor-open="content-draft"]').click()
                await page.wait_for_function("document.activeElement===document.querySelector('[data-editor-heading]')")
                before=await page.evaluate("JSON.stringify(state.contents.find(c=>c.id==='content-draft'))")
                await page.locator('#editTitle').fill('')
                await page.locator('[data-editor-save]').click()
                assert await page.evaluate("JSON.stringify(state.contents.find(c=>c.id==='content-draft'))")==before
                assert await page.locator('#contentEditorPage').is_visible()
                assert await page.evaluate("(()=>{const event=new Event('beforeunload',{cancelable:true});window.dispatchEvent(event);return event.defaultPrevented})()")
                page.once('dialog',lambda dialog:dialog.dismiss());await page.locator('[data-editor-back]').click()
                assert await page.locator('#editTitle').input_value()==''
                page.once('dialog',lambda dialog:dialog.dismiss());await page.locator('.workspace-primary-nav [data-view="accounts"]').click()
                assert await page.locator('#contentEditorPage').is_visible()
                page.once('dialog',lambda dialog:dialog.dismiss());await page.evaluate("location.hash='#/accounts'")
                await page.wait_for_function("__workspaceNavigation.current==='content'")
                assert await page.locator('#contentEditorPage').is_visible()
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await shot(page,'editor-single-mobile')
                page.once('dialog',lambda dialog:dialog.accept());await page.locator('[data-editor-back]').click()
                assert not await page.evaluate('__contentEditorPage.active')
                assert await page.evaluate("JSON.stringify(state.contents.find(c=>c.id==='content-draft'))")==before
                await page.locator('[data-content-editor-open="content-draft"]').click()
                await page.locator('#editTitle').fill('Saved single title')
                await page.locator('#editBody').fill('Saved single body')
                await page.locator('#editHashtags').fill('#new   #single')
                await page.locator('[data-editor-save]').click()
                await page.wait_for_function('!__contentEditorPage.active && !workspaceStateMeta.pending')
                item=await page.evaluate("state.contents.find(c=>c.id==='content-draft')")
                assert item['title']=='Saved single title' and item['body']=='Saved single body' and item['hashtags']==['#new','#single']
                dialogs=[];page.on('dialog',lambda dialog:dialogs.append(dialog.type))
                await page.locator('[data-content-editor-open="content-draft"]').click()
                await page.locator('[data-editor-back]').click()
                assert not dialogs
                for key in ['content-submitted','content-published']:
                    await page.evaluate('(id)=>__contentEditorPage.open(id)',key)
                    assert not await page.evaluate('__contentEditorPage.active')
                    await page.locator(f'[data-content-id="{key}"] .content-title-open').click()
                    assert not await page.locator('#modalBody [data-work-edit]').count()
                    await page.locator('#cancelModal').click()
    asyncio.run(exercise())


def test_editor_browser_history_and_programmatic_navigation_guard():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/accounts') as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.evaluate("__workspaceNavigation.go('content')")
                await page.locator('[data-content-editor-open="content-draft"]').click()
                await page.locator('[data-edit-field="body"]').fill('Keep until confirmed')
                before=await page.evaluate("JSON.stringify(state.contents.find(c=>c.id==='content-draft'))")
                page.once('dialog',lambda dialog:dialog.dismiss())
                assert await page.evaluate("__workspaceNavigation.go('accounts')") is False
                assert await page.evaluate('location.hash')=='#/content'
                page.once('dialog',lambda dialog:dialog.dismiss())
                await page.go_back()
                await page.wait_for_function("location.hash==='#/content' && __workspaceNavigation.current==='content'")
                assert await page.locator('[data-edit-field="body"]').input_value()=='Keep until confirmed'
                assert await page.locator('#view-content').evaluate("e=>e.classList.contains('active')")
                page.once('dialog',lambda dialog:dialog.accept())
                await page.evaluate("location.hash='#/accounts'")
                await page.wait_for_function("__workspaceNavigation.current==='accounts' && !__contentEditorPage.active")
                assert await page.evaluate("JSON.stringify(state.contents.find(c=>c.id==='content-draft'))")==before
    asyncio.run(exercise())


def test_queue_classifications_partition_results_and_combine_all_filters():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/publishing') as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.evaluate("""() => {
                  state.accounts=[{id:'a',name:'Connected',platform:'X',status:'connected'}, {id:'b',name:'Second',platform:'YouTube',status:'login_required'}];
                  const make=(id,status,extra={})=>({id,title:id,body:'Synthetic',status,accountId:'a',account:'Connected',variants:[{platform:'X'}],...extra});
                  const multi=[{platform:'X'},{platform:'YouTube'}];
                  state.contents=[make('clean','ready'),make('login','ready',{accountId:'b',account:'Second',variants:[{platform:'YouTube'}]}),
                    make('legacy','ready',{accountId:undefined,account:'Second',variants:[{platform:'YouTube'}]}),
                    make('missing','ready',{accountId:'deleted'}),make('unbound','ready',{accountId:undefined,account:undefined}),
                    make('waiting','submitted',{variants:multi,deliveries:{X:{status:'verified',accountId:'a'},YouTube:{status:'dispatching',requested_account:'b'}}}),
                    make('verified','submitted',{variants:multi,deliveries:{X:{status:'verified'},YouTube:{status:'verified'}}}),
                    make('partial','published',{variants:multi,deliveries:{X:{status:'verified'}}}),
                    make('running','published',{variants:multi,deliveries:{X:{status:'verified'},YouTube:{status:'dispatching'}}}),
                    make('published','published')];
                  ['failed','outcome_unknown','verification_required','operator_action_required','login_required'].forEach((status,i)=>state.contents.push(make('error-'+i,'submitted',{deliveries:{X:{status,external_id:'external-'+i,failReason:'Synthetic reason'}}})));
                  renderPublish();
                }""")
                before=await page.evaluate('JSON.stringify(state)');boundary=len(calls)
                expected={'action':{'clean'},'attention':{'login','legacy','missing','unbound','partial',*['error-'+str(i) for i in range(5)]},
                    'waiting':{'waiting','running'},'completed':{'verified','published'}}
                observed={}
                for category,ids in expected.items():
                    await page.locator('[data-publish-state]').select_option(category)
                    observed[category]=set(await visible_ids(page,'[data-publish-content]','data-publish-content'))
                    assert observed[category]==ids,(category,observed[category])
                assert sum(map(len,observed.values()))==len(set().union(*observed.values()))==15
                await page.locator('[data-publish-state]').select_option('attention')
                await page.locator('#publishQueueTools [data-publish-platform]').select_option('YouTube')
                await page.locator('[data-publish-account]').select_option('account:b')
                await page.locator('[data-publish-search]').fill('legacy')
                assert await visible_ids(page,'[data-publish-content]','data-publish-content')==['legacy']
                assert await page.locator('[data-publish-count]').inner_text()=='显示 1 / 15 条'
                await page.locator('[data-publish-search]').fill('no matching queue')
                await page.locator('[data-publish-filter-clear]').click()
                assert await page.locator('[data-publish-count]').inner_text()=='显示 15 / 15 条'
                await page.locator('[data-publish-search]').fill('external-0')
                await page.locator('#publishQueueTools [data-publish-platform]').select_option('X')
                await page.locator('[data-publish-account]').select_option('account:a')
                assert await visible_ids(page,'[data-publish-content]','data-publish-content')==['error-0']
                await page.locator('[data-publish-search]').fill('')
                await page.locator('[data-publish-state]').select_option('action')
                row=page.locator('[data-publish-content="clean"]')
                for selector in ['[data-content-export="clean"]','[data-account-open="a"]','[data-publish-record="clean"]']:
                    assert await row.locator(selector).count()==1
                assert await page.evaluate('JSON.stringify(state)')==before
                assert all(method in {'GET','HEAD'} for method,_,_ in calls[boundary:])
    asyncio.run(exercise())


def test_queue_per_platform_details_unknown_receipts_and_small_screen():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/publishing') as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.evaluate("""() => {
                  state.accounts=[{id:'a',name:'Connected',platform:'X',status:'connected'}];
                  state.contents=[{id:'detail',title:'Multiple platform receipts',status:'submitted',accountId:'a',account:'Connected',variants:[{platform:'X'},{platform:'YouTube'}],deliveries:{
                    X:{status:'failed',accountId:'a',jobId:'job-X-'+'z'.repeat(180),externalId:'post-X',partialExternalIds:['partial-X'],submittedAt:'2026-11-03T01:00:00Z',lastCheckedAt:'2026-11-03T02:00:00Z',platformStatus:'platform-review-X',privacyStatus:'unlisted',failReason:'<script>unsafe()</script>'},
                    YouTube:{status:'outcome_unknown',requested_account:'deleted-delivery',job_id:'job-YT',external_id:'post-YT',partial_external_ids:['partial-YT'],submitted_at:'2026-11-03T03:00:00Z',verified_at:'2026-11-03T04:00:00Z',platformStatus:'platform-unknown-YT',privacy_status:'private',error:'Synthetic YT reason'}}},
                    {id:'no-receipt',title:'No receipt yet',status:'ready',accountId:'a',account:'Connected',variants:[{platform:'X'}]},
                    {id:'old-published',title:'Legacy published record',status:'published',accountId:'a',account:'Connected',publishedAt:'2026-11-02',platformPostId:'legacy-post',variants:[{platform:'X'}]}];renderPublish();
                }""")
                before=await page.evaluate('JSON.stringify(state)');boundary=len(calls)
                row=page.locator('[data-publish-content="detail"]')
                await row.locator('[data-publish-status-details]>summary').click()
                sections=row.locator('.publish-detail-platform')
                assert await sections.count()==2
                x=sections.filter(has=page.locator('header>strong',has_text='X'))
                yt=sections.filter(has=page.locator('header>strong',has_text='YouTube'))
                for value in ['post-X','partial-X','2026-11-03T01:00:00Z','2026-11-03T02:00:00Z','platform-review-X','unlisted','<script>unsafe()</script>']:
                    assert value in await x.inner_text()
                assert 'post-YT' not in await x.inner_text()
                for value in ['deleted-delivery','账号状态未知','job-YT','post-YT','partial-YT','2026-11-03T03:00:00Z','2026-11-03T04:00:00Z','private','Synthetic YT reason']:
                    assert value in await yt.inner_text()
                assert 'post-X' not in await yt.inner_text() and 'Connected' not in await yt.inner_text()
                assert not await row.locator('script').count()
                await shot(page,'queue-details-desktop')
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await shot(page,'queue-details-mobile')
                await page.locator('[data-publish-content="no-receipt"] [data-publish-status-details]>summary').click()
                assert '尚无平台回执' in await page.locator('[data-publish-content="no-receipt"] .publish-status-details-body').inner_text()
                await page.locator('[data-publish-content="old-published"] [data-publish-status-details]>summary').click()
                legacy=await page.locator('[data-publish-content="old-published"] .publish-status-details-body').inner_text()
                assert '已登记发布' in legacy and '未单独记录' in legacy and '尚未核实' in legacy
                assert '已核实' not in legacy
                assert await page.evaluate('JSON.stringify(state)')==before
                assert all(method in {'GET','HEAD'} for method,_,_ in calls[boundary:])
                await page.evaluate('state.contents=[];renderPublish()')
                assert '发布队列暂无内容' in await page.locator('#publishQueueEmpty').inner_text()
                assert await page.locator('[data-publish-count]').inner_text()=='显示 0 / 0 条'
    asyncio.run(exercise())
