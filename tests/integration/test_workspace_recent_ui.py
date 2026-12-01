"""Recent workspace changes exercised with intercepted synthetic services."""
import asyncio
from pathlib import Path
import subprocess

from playwright.async_api import async_playwright

from test_workspace_navigation_ui import console


def test_component_contract_preserves_renderer_call_and_normalizes_scores():
    script=r"""
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const context={document:{querySelector:()=>null},renderContent:function(...args){return {receiver:this,args}}};
context.window=context;vm.createContext(context);
for(const file of ['content-card.js','workspace-render.js'])vm.runInContext(fs.readFileSync('apps/web-console/src/assets/'+file,'utf8'),context);
const receiver={view:'synthetic'},result=context.renderContent.call(receiver,17,'fixture');
assert.equal(result.receiver,receiver);assert.equal(JSON.stringify(result.args),'[17,"fixture"]');
assert.deepEqual([-3,150,'',null,true,'2.5'].map(context.__contentCard.score),[0,100,null,null,null,2.5]);
const markup=context.__contentCard.render({item:{id:'<id>',title:'<img src=x onerror=bad()>',body:'<script>bad()</script>',status:'draft'},image:'',platforms:[],revisionNo:null,statusLabel:'Draft',primaryAction:'',toolButtons:'',toolsOpen:false});
assert(markup.includes('&lt;img src=x onerror=bad()&gt;'));
assert(!markup.includes('<script>'));assert(markup.includes('data-content-id="&lt;id&gt;"'));
"""
    result=subprocess.run(['node','-e',script],cwd=Path(__file__).resolve().parents[2],capture_output=True,text=True,encoding='utf-8')
    assert result.returncode==0,result.stdout+result.stderr


def test_render_components_run_once_replace_unsubscribe_and_ignore_dom_edits():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime, '#/content') as (page, calls):
                # Initial manifest hydration legitimately renders the content view.
                await page.wait_for_load_state('networkidle')
                result=await page.evaluate("""() => {
                    let old=0,next=0,publish=0;
                    const disposeOld=__workspaceRender.subscribe('content','fixture-counter',()=>old++);
                    const disposeNext=__workspaceRender.subscribe('content','fixture-counter',()=>next++);
                    disposeOld();renderContent();
                    const counts=[old,next];disposeNext();renderContent();counts.push(next);
                    const off=__workspaceRender.subscribe('publishing','fixture-counter',()=>publish++);
                    renderPublish();counts.push(publish);off();
                    return counts;
                }""")
                assert result==[1,2,2,2]
                assert await page.locator('#contentGrid .content-card').count()==5
                assert await page.locator('#contentGrid .editorial-quality').count()==5
                assert await page.locator('#contentGrid [data-c10-assign-draft]').count()==5
                await page.evaluate("window.renderCount=0;__workspaceRender.subscribe('content','fixture-dom',()=>renderCount++);document.querySelector('#contentGrid h3').append(document.createElement('span'))")
                await page.wait_for_timeout(180)
                assert await page.evaluate('renderCount')==1
    asyncio.run(exercise())


def test_quality_uses_structured_scores_status_and_image_provenance():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime, '#/content') as (page, calls):
                await page.evaluate("""() => {
                    const item=state.contents.find(c=>c.id==='content-draft');
                    item.body='已发布 CODEX ImageGen 编辑质量 99/100 发布准备 100/100';
                    item.quality={editorial_score:23,readiness_score:null};
                    item.mediaData='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aZ1EAAAAASUVORK5CYII=';
                    renderContent();
                }""")
                card=page.locator('[data-content-id="content-draft"]')
                assert await card.locator('.editorial-quality-row b').all_text_contents()==['23','—']
                assert '已留发布记录' not in await card.locator('.editorial-signals').inner_text()
                assert await card.locator('.content-card-media-badge').inner_text()=='已绑定视觉素材'
                assert await card.locator('.calm-type-cover').count()==0
                assert await card.locator('.content-title-open').count()==1
                await card.locator('.content-card-tools>summary').click()
                assert '23/100' in await card.locator('.studio-quality>span').inner_text()
                assert '发布准备 待评估' in await card.locator('.studio-quality>small').inner_text()
                shots=Path('.local/quality-pilot/browser-u09');shots.mkdir(parents=True,exist_ok=True)
                await page.screenshot(path=str(shots/'content-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(shots/'content-mobile.png'),full_page=True)
    asyncio.run(exercise())


def test_generator_modal_completes_components_synchronously_and_reopens_cleanly():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime, '#/content') as (page, calls):
                for _ in range(2):
                    data=await page.evaluate("""() => {
                        openModal('content');
                        return {studio:document.querySelectorAll('#studioOptions').length,
                            source:document.querySelectorAll('#sourceLibraryPicker').length,
                            visual:document.querySelectorAll('[data-visual-options]').length,
                            label:document.querySelector('#confirmModal').textContent};
                    }""")
                    assert data=={'studio':1,'source':1,'visual':1,'label':'生成并保存'}
                    await page.locator('#modalContentTitle').fill('Synthetic engineering topic')
                    await page.evaluate('__workspaceRender.notifyModal()')
                    assert await page.locator('#modalContentTitle').input_value()=='Synthetic engineering topic'
                    assert await page.locator('#modalContentTitle').evaluate('e=>document.activeElement===e')
                    await page.locator('#cancelModal').click()
                await page.evaluate("openModal('task')")
                assert not await page.locator('#confirmModal').is_disabled()
                assert await page.locator('#sourceLibraryPicker').count()==0
    asyncio.run(exercise())


def test_publish_action_component_preserves_nodes_listeners_and_state():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime, '#/publishing') as (page, calls):
                result=await page.evaluate("""() => {
                    const before=JSON.stringify(state),row=document.createElement('div');
                    row.className='task-row';row.innerHTML='<div class="task-side"><div class="row-actions"><button class="tiny-btn">First</button><button class="tiny-btn">Second</button><button class="tiny-btn">Third</button><button class="tiny-btn">Fourth</button></div></div>';
                    document.querySelector('#publishList').append(row);
                    const second=row.querySelectorAll('button')[1];let clicks=0;
                    second.addEventListener('click',()=>clicks++);
                    renderPublishActionGroups();renderPublishActionGroups();second.click();
                    const result={groups:row.querySelectorAll('.publish-action-group').length,extras:row.querySelectorAll('.publish-action-group button').length,same:second===row.querySelector('.publish-action-group button'),clicks,unchanged:before===JSON.stringify(state)};
                    row.remove();return result;
                }""")
                assert result=={'groups':1,'extras':3,'same':True,'clicks':1,'unchanged':True}
    asyncio.run(exercise())


def test_account_table_selection_filters_and_metadata_guards():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime, '#/accounts') as (page, calls):
                errors=[]
                page.on('pageerror', lambda error: errors.append(str(error)))
                await page.wait_for_selector('#accountTableViewport')
                await page.evaluate("""() => {
                    state.accounts.push({...state.accounts.find(a=>a.platform==='X'),id:'fixture-second',name:'Second',owner:'Other'},
                        {...state.accounts[0],id:'fixture-demo',platform:'演示平台',status:'demo'});
                    renderAccounts();
                }""")
                await page.locator('#matrixStatusFilter').select_option('demo')
                assert await page.locator('[data-account-table-row]').count()==1
                assert await page.locator('[data-account-select="fixture-demo"]').is_disabled()
                await page.locator('#matrixStatusFilter').select_option('all')
                await page.locator('#matrixPlatformFilter').select_option('X')
                await page.locator('#matrixOwnerFilter').select_option('Other')
                assert await page.locator('[data-account-table-row]').count()==1
                await page.locator('#matrixOwnerFilter').select_option('all')
                await page.locator('#matrixAccountSearch').fill('Second')
                assert await page.locator('[data-account-table-row]').count()==1
                await page.locator('#matrixAccountSearch').fill('')
                await page.locator('[data-account-sort="owner"]').click()
                assert await page.locator('th[aria-sort="ascending"] [data-account-sort="owner"]').count()==1
                box=page.locator('[data-account-select="fixture-account"]')
                await box.check()
                assert await box.evaluate('e=>document.activeElement===e')
                await page.locator('[data-account-select-visible]').check()
                await page.locator('[data-account-bulk-edit]').click()
                await page.locator('#bulkAccountOwner').fill('Updated owner')
                before=await page.evaluate('JSON.stringify(state.accounts)')
                await page.evaluate('serverStateLoaded=false')
                await page.locator('#confirmModal').click()
                assert await page.evaluate('JSON.stringify(state.accounts)')==before
                await page.evaluate('serverStateLoaded=true')
                await page.evaluate('stateSyncConflict=true')
                await page.locator('#confirmModal').click()
                assert await page.evaluate('JSON.stringify(state.accounts)')==before
                await page.evaluate('stateSyncConflict=false; window.__consoleCan=()=>false')
                await page.locator('#confirmModal').click()
                assert await page.evaluate('JSON.stringify(state.accounts)')==before
                await page.evaluate('window.__consoleCan=()=>true')
                await page.locator('#confirmModal').click()
                accounts=await page.evaluate("state.accounts.filter(a=>a.platform==='X')")
                assert len(accounts)==2 and all(a['owner']=='Updated owner' and a['status']=='pending' and a['locale']=='en-US' for a in accounts)
                await page.locator('[data-account-bulk-edit]').click()
                await page.locator('#bulkAccountLocale').fill('zh-CN')
                await page.locator('#bulkAccountTopics').fill('Synthetic systems')
                await page.locator('#confirmModal').click()
                assert await page.evaluate("state.accounts.filter(a=>a.platform==='X').every(a=>a.locale==='zh-CN'&&a.topics==='Synthetic systems'&&a.owner==='Updated owner'&&a.status==='pending'&&a.handle==='@fixture')")
                for selector in ['[data-account-open]','[data-platform-browser-open]','[data-account-inbox]','[data-account-action="edit"]']:
                    assert await page.locator('[data-account-table-row="fixture-account"] '+selector).count()==1
                await page.locator('[data-account-view="cards"]').click()
                assert not await page.locator('#accountTableViewport').is_visible()
                assert await page.locator('#accountGrid .account-card:visible').count()==2
                await page.locator('[data-account-view="table"]').click()
                shots=Path('.local/quality-pilot/project-audit');shots.mkdir(parents=True,exist_ok=True)
                await page.screenshot(path=str(shots/'accounts-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(shots/'accounts-mobile.png'),full_page=True)
                await page.locator('[data-account-selection-clear]').click()
                assert not await page.locator('#accountBulkTools').is_visible()
                assert not errors
    asyncio.run(exercise())


def test_content_library_filters_body_search_and_empty_reset():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime, '#/content') as (page, calls):
                await page.locator('#contentSearch').fill('Synthetic navigation content.')
                await page.wait_for_timeout(150)
                assert await page.locator('#contentGrid .content-card:visible').count()==5
                await page.locator('[data-content-layout="list"]').click()
                await page.locator('#workspaceContentType').select_option('video')
                await page.locator('#workspaceContentEmpty').wait_for(state='visible')
                assert await page.locator('#contentGrid .content-card:visible').count()==0
                await page.locator('[data-content-library-clear]').click()
                await page.wait_for_timeout(150)
                assert await page.locator('#contentGrid .content-card:visible').count()==5
                assert await page.locator('#workspaceContentType').input_value()=='all'
    asyncio.run(exercise())


def test_content_editor_save_and_dirty_navigation():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime, '#/content/ready') as (page, calls):
                await page.locator('[data-content-editor-open="content-ready"]').click()
                await page.locator('[data-edit-field="body"]').fill('Edited synthetic engineering content.')
                await page.locator('#editPillar').fill('Engineering')
                page.once('dialog', lambda dialog: dialog.dismiss())
                await page.locator('.workspace-primary-nav [data-view="accounts"]').click()
                assert await page.locator('#contentEditorPage').is_visible()
                await page.locator('[data-editor-save]').click()
                await page.wait_for_function("!window.__contentEditorPage.active")
                saved=await page.evaluate("state.contents.find(c=>c.id==='content-ready')")
                assert saved['body']=='Edited synthetic engineering content.'
                assert saved['status']=='review' and not saved.get('approval')
    asyncio.run(exercise())


def test_queue_filters_have_one_owner_and_require_all_platforms_complete():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime, '#/publishing') as (page, calls):
                assert await page.locator('#workspacePublishTools').count()==0
                await page.evaluate("""() => {
                    const item=state.contents.find(c=>c.id==='content-submitted');
                    item.variants.push({platform:'YouTube',title:'Synthetic video'});
                    item.deliveries={X:{status:'verified'},YouTube:{status:'dispatching'}};
                    renderPublish();
                }""")
                await page.locator('[data-publish-state]').select_option('completed')
                await page.wait_for_timeout(150)
                assert not await page.locator('[data-publish-content="content-submitted"]').is_visible()
                assert await page.locator('[data-publish-content="content-published"]').is_visible()
                await page.locator('[data-publish-state]').select_option('waiting')
                assert await page.locator('[data-publish-content="content-submitted"]').is_visible()
                await page.locator('[data-publish-search]').fill('no-such-work')
                assert await page.locator('#publishQueueEmpty').is_visible()
                await page.locator('[data-publish-filter-clear]').click()
                assert await page.locator('[data-publish-content="content-submitted"]').is_visible(),await page.evaluate("({filter:document.querySelector('[data-publish-state]').value,search:document.querySelector('[data-publish-search]').value,hostHidden:document.querySelector('#publishList').hidden,rows:[...document.querySelectorAll('[data-publish-content]')].map(e=>[e.dataset.publishContent,e.hidden])})")
    asyncio.run(exercise())


def test_manual_inbox_three_columns_identity_empty_state_and_mobile():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime, '#/inbox/manual') as (page, calls):
                await page.evaluate("""() => {
                    state.inbox=[{id:'thread-a',account:'fixture-account',name:'First customer',channel:'comment',message:'Synthetic question',risk:'low',status:'open',external_id:'message-a'},
                        {id:'thread-b',account:'missing-account',name:'Second customer',channel:'comment',message:'Another synthetic question',risk:'high',status:'escalated',humanHandoff:{owner:'Synthetic operator'}}];
                    currentThread='thread-a';renderInbox();
                }""")
                assert await page.locator('#inboxThreadInfo').is_visible()
                assert 'message-a' in await page.locator('#inboxThreadInfo').inner_text()
                assert await page.locator('#inboxThreadInfo #replyRiskSelect').input_value()=='low'
                assert await page.locator('.inbox-workspace').evaluate("e=>getComputedStyle(e).gridTemplateColumns.split(' ').length")==3
                assert await page.locator('#replyText').evaluate('e=>e.getBoundingClientRect().width/e.parentElement.getBoundingClientRect().width')>0.8
                await page.locator('#replyText').fill('Synthetic unsaved reply')
                await page.evaluate("document.dispatchEvent(new CustomEvent('workspace:navigate',{detail:{view:'inbox',route:'inbox/manual'}}))")
                assert await page.locator('#replyText').input_value()=='Synthetic unsaved reply'
                assert await page.locator('#replyText').evaluate('e=>document.activeElement===e')
                await page.locator('[data-thread-id="thread-b"]').click()
                assert 'message-a' not in await page.locator('#inboxThreadInfo').inner_text()
                assert 'Synthetic operator' in await page.locator('#inboxThreadInfo').inner_text()
                assert await page.locator('#replyRiskSelect').input_value()=='high'
                assert await page.locator('#draftReplyBtn').is_disabled()
                shots=Path('.local/quality-pilot/project-audit');shots.mkdir(parents=True,exist_ok=True)
                await page.screenshot(path=str(shots/'inbox-desktop.png'),full_page=True)
                for width in [1100,390]:
                    await page.set_viewport_size({'width':width,'height':844})
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(shots/'inbox-mobile.png'),full_page=True)
                await page.evaluate('state.inbox=[];currentThread=null;renderInbox()')
                assert await page.locator('#replyRiskSelect').is_disabled()
                assert await page.locator('#inboxThreadInfo dl>div').count()==1
    asyncio.run(exercise())
