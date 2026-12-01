from pathlib import Path
import shutil
import subprocess

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]


def test_recovery_panel_refreshes_original_job_and_records_only_manual_evidence(tmp_path):
    calls=[]
    record={'content_id':'content','platform':'X','account_id':'<img src=x onerror=bad()>','job_id':'job-original','status':'submitted_unknown','recovery_action':'check_previous_submission','external_id':None,'verification_source':None,'confirmation':None}
    with sync_playwright() as runtime:
        browser=runtime.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1280,'height':800})
        def route(handler):
            request=handler.request
            path=request.url.split('127.0.0.1:18766')[-1]
            if path.endswith('.css') or path.endswith('.js'):
                file=ROOT/'apps/web-console/src/assets'/path.rsplit('/',1)[1]
                handler.fulfill(body=file.read_text(encoding='utf-8'),content_type='text/css' if file.suffix=='.css' else 'text/javascript')
            elif path.startswith('/internal/'):
                calls.append((request.method,path))
                assert '/browser:open' not in path and '/publish' not in path
                if request.method=='POST':
                    assert path=='/internal/operations/browser-recovery/job-original:confirm'
                    assert request.post_data_json=={'external_id':'post-1','note':'已在对应账号作品页核对正文和 ID'}
                    record.update(status='verified',external_id='post-1',verification_source='operator_confirmation',recovery_action='confirmed',confirmation={'actor_id':'synthetic-operator','confirmed_at':'2026-11-02T10:00:00Z'})
                    handler.fulfill(json={'data':record})
                else: handler.fulfill(json={'data':{'records':[record]}})
            else:
                handler.fulfill(body='''<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/browser-recovery.css"></head><body><main id="view-publishing"></main><script>window.__workflowRuntimeConfig={apiBase:'http://127.0.0.1:18766'};window.__consoleCan=()=>true;</script><script src="/browser-recovery.js"></script></body></html>''',content_type='text/html')
        page.route('**/*',route)
        page.goto('http://127.0.0.1:18766/')
        page.get_by_text('请到对应账号的平台页面核实',exact=True).wait_for()
        assert page.locator('.browser-recovery img').count()==0
        page.screenshot(path=str(tmp_path/'recovery-desktop.png'))
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.screenshot(path=str(tmp_path/'recovery-mobile.png'))
        page.evaluate('window.__consoleCan=()=>false')
        page.get_by_role('button',name='查询原任务').click()
        page.locator('form[data-recovery-confirm]').wait_for(state='detached')
        page.evaluate('window.__consoleCan=()=>true')
        page.get_by_role('button',name='查询原任务').click()
        page.get_by_label('作品 ID',exact=True).fill('post-1')
        page.get_by_label('核实说明',exact=True).fill('已在对应账号作品页核对正文和 ID')
        page.get_by_role('button',name='确认已发布').click()
        page.get_by_text('已由运营人员核实 · 作品 ID：post-1').wait_for()
        assert page.get_by_role('button',name='确认已发布').count()==0
        assert sum(method=='POST' for method,_ in calls)==1
        browser.close()


def test_canonical_manual_receipt_updates_console_delivery_and_content_status():
    script=r'''
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('apps/web-console/src/index.html','utf8');
const start=html.indexOf('let recoveringBrowserDeliveries=false;');
const end=html.indexOf('async function pollBrowserJobs()',start);
const sandbox={window:{},state:{accounts:[{id:'acct',platform:'X'}],contents:[{id:'content',status:'submitted',variants:[{platform:'X'}],deliveries:{X:{status:'outcome_unknown',jobId:'job-original'}}}]},serverStateLoaded:true,stateSyncConflict:false,browserBase:()=>'',save(){},renderAll(){},
fetch:async()=>({ok:true,json:async()=>({data:{records:[{content_id:'content',account_id:'acct',platform:'X',job_id:'job-original',result:{status:'verified',external_id:'post-1',verification_source:'operator_confirmation',confirmation:{confirmed_at:'2026-11-02T10:00:00Z'}}}]}})})};
vm.createContext(sandbox);vm.runInContext(html.slice(start,end),sandbox);
(async()=>{await sandbox.window.__recoverBrowserDeliveries();const item=sandbox.state.contents[0];assert.equal(item.status,'published');assert.equal(item.deliveries.X.verificationSource,'operator_confirmation');assert.equal(item.deliveries.X.externalId,'post-1');assert.equal(item.publishedAt,'2026-11-02T10:00:00Z')})().catch(error=>{console.error(error);process.exitCode=1});
'''
    result=subprocess.run([shutil.which('node') or 'node','-e',script],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    assert result.returncode==0,result.stdout+result.stderr
