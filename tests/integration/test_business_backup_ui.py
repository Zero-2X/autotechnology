import asyncio
import json
from pathlib import Path

from playwright.async_api import async_playwright


def test_actual_import_functions_keep_local_state_on_failure_and_detect_new_edits():
    root=Path(__file__).resolve().parents[2]
    html=(root/'apps/web-console/src/index.html').read_text(encoding='utf-8')
    functions=html[html.index('    async function exportState()'):html.index('    function showView(')]
    module=(root/'apps/web-console/src/assets/workflow-backup.js').read_text(encoding='utf-8')
    async def exercise():
        async with async_playwright() as runtime:
            browser=await runtime.chromium.launch(headless=True)
            page=await browser.new_page()
            requests=[];mode={'value':'conflict'}
            async def route(request):
                if request.request.method=='GET':
                    await request.fulfill(body='<input id="stateImport" type="file"><div id="message"></div>',content_type='text/html');return
                body=request.request.post_data_json;requests.append(body)
                if mode['value']=='conflict':await request.fulfill(status=409,json={'detail':{'message':'后台已更新'}})
                elif mode['value']=='network':await request.abort()
                else:
                    if mode['value']=='edit':await page.evaluate("state.contents[0].body='new local edit'")
                    await request.fulfill(json={'data':{'revision':'saved-revision','state':{'tasks':[],'accounts':[],'contents':[{'id':'new','status':'review'}],'inbox':[],'settings':{'apiBase':'http://fixture.test'}}}})
            await page.route('http://fixture.test/**',route)
            await page.goto('http://fixture.test/')
            await page.add_script_tag(content=module)
            await page.add_script_tag(content="""
let state={tasks:[],accounts:[],contents:[{id:'old',body:'keep local'}],inbox:[],settings:{apiBase:'http://fixture.test'}};
let seed={},serverStateLoaded=true,stateSyncConflict=false,backupImportInProgress=false,serverStateRevision='initial',syncQueue=Promise.resolve(),currentThread=null;
let cacheCalls=0,renderCalls=0;window.__consoleCan=()=>true;
const $=s=>document.querySelector(s),migrate=value=>value;
function cacheState(){cacheCalls++}function renderAll(){renderCalls++}function loadSettings(){}
function toast(message){document.querySelector('#message').textContent=message}
"""+functions)
            backup={'format_version':1,'state':{'tasks':[],'accounts':[],'contents':[],'inbox':[],'settings':{}}}
            call="payload=>importState(new File([JSON.stringify(payload)],'backup.json',{type:'application/json'}))"
            before=await page.evaluate('JSON.stringify(state)')
            await page.evaluate(call,backup)
            assert await page.evaluate('JSON.stringify(state)')==before
            assert await page.evaluate('cacheCalls')==0 and len(requests)==1
            mode['value']='network';await page.evaluate(call,backup)
            assert await page.evaluate('JSON.stringify(state)')==before and await page.evaluate('cacheCalls')==0
            await page.evaluate("importState(new File(['{'],'broken.json'))")
            assert len(requests)==2
            mode['value']='edit';await page.evaluate(call,backup)
            assert await page.evaluate('state.contents[0].body')=='new local edit'
            assert await page.evaluate('stateSyncConflict') and await page.evaluate('cacheCalls')==0
            await page.evaluate("stateSyncConflict=false;window.__consoleCan=()=>false")
            count=len(requests);await page.evaluate(call,backup);assert len(requests)==count
            await page.evaluate('window.__consoleCan=()=>true')
            mode['value']='success';await page.evaluate(call,backup)
            assert await page.evaluate('state.contents[0].id')=='new'
            assert await page.evaluate('serverStateRevision')=='saved-revision'
            assert await page.evaluate('cacheCalls')==1 and await page.evaluate('renderCalls')==1
            assert requests[-1]['expected_revision']=='initial'
            count=len(requests)
            await page.evaluate("""()=>{syncQueue=new Promise(resolve=>window.releaseSync=resolve);window.pendingImport=importState(new File(['{}'],'waiting.json'));}""")
            await page.evaluate("state.contents[0].body='edit while waiting for old save';window.releaseSync()")
            await page.evaluate('window.pendingImport')
            assert len(requests)==count
            assert await page.evaluate('state.contents[0].body')=='edit while waiting for old save'
            await browser.close()
    asyncio.run(exercise())
