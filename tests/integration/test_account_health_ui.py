from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]


def test_account_controls_permissions_conflicts_and_global_stop(tmp_path):
    row={'account_id':'acct','name':'<img src=x onerror=bad()>','platform':'X','enabled':True,'health':{'status':'unknown','source':'unknown','observed_at':None,'reason':'','actor_id':None},'actions_blocked':False,'reply_enabled':True,'revision':1}
    report={'revision':1,'emergency_stop':False,'emergency_stop_reason':'','records':[row],'events':[]}
    posts=[];conflict=[False]
    with sync_playwright() as runtime:
        browser=runtime.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1280,'height':800})
        def route(handler):
            request=handler.request;path=request.url.split('127.0.0.1:18766')[-1]
            if path.endswith('.js') or path.endswith('.css'):
                file=ROOT/'apps/web-console/src/assets'/path.rsplit('/',1)[1]
                handler.fulfill(body=file.read_text(encoding='utf-8'),content_type='text/css' if file.suffix=='.css' else 'text/javascript');return
            if path.startswith('/internal/'):
                if request.method=='POST':
                    posts.append((path,request.post_data_json))
                    body=request.post_data_json
                    assert body['expected_revision']==report['revision']
                    report['revision']+=1;row['revision']=report['revision']
                    if conflict[0]:
                        row.update(enabled=False,actions_blocked=True)
                        row['health'].update(status='restricted',source='browser',reason='新观察到的平台风险提示')
                        handler.fulfill(status=409,json={'detail':{'message':'运营规则已变化，请刷新核对'}});return
                    if path.endswith('/pause'):
                        row.update(enabled=False,reply_enabled=False);row['health'].update(status='paused',source='operator',reason=body['reason'],observed_at='2026-11-02T12:00:00Z')
                    elif path.endswith('/resume'):
                        row['enabled']=True;row['health'].update(status='unknown',reason=body['reason'])
                    elif path.endswith('/emergency-stop'):
                        report.update(emergency_stop=body['paused'],emergency_stop_reason=body['reason'])
                    else:raise AssertionError('unexpected mutation '+path)
                    row['actions_blocked']=report['emergency_stop'] or not row['enabled']
                handler.fulfill(json={'data':report});return
            handler.fulfill(body='''<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/account-health.css"></head><body><main id="view-accounts" class="active"></main><script>window.__workflowRuntimeConfig={apiBase:'http://127.0.0.1:18766'};window.fixtureRole='operator';window.__consoleCan=p=>fixtureRole==='owner'||p==='operation:run'&&fixtureRole==='operator';window.__refreshOperationsPolicy=async()=>{window.policyRefreshes=(window.policyRefreshes||0)+1};</script><script src="/account-health.js"></script></body></html>''',content_type='text/html')
        page.route('**/*',route);page.goto('http://127.0.0.1:18766/')
        page.get_by_text('尚未观察 · 按现有规则检查执行').wait_for()
        assert page.locator('.account-health img').count()==0
        page.screenshot(path=str(tmp_path/'health-desktop.png'))
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.screenshot(path=str(tmp_path/'health-mobile.png'))
        page.get_by_label('账号操作原因',exact=True).fill('人工核实账号页面状态')
        page.get_by_role('button',name='暂停账号',exact=True).click()
        page.get_by_text('已停用 · 人工暂停 · 自动动作已停止').wait_for()
        page.get_by_role('button',name='紧急停止',exact=True).click()
        page.get_by_text('全局已停止 · 运营人员启用紧急停止').wait_for()
        assert page.get_by_role('button',name='恢复全局操作',exact=True).is_disabled()
        page.get_by_label('账号操作原因',exact=True).fill('已处理账号页面问题并复核')
        page.get_by_role('button',name='恢复账号',exact=True).click()
        page.get_by_text('尚未观察 · 自动动作已停止').wait_for()
        assert not row['reply_enabled']
        page.evaluate("window.fixtureRole='owner'")
        page.get_by_role('button',name='刷新状态',exact=True).click()
        page.get_by_role('button',name='恢复全局操作',exact=True).wait_for()
        page.get_by_label('全局操作原因',exact=True).fill('已完成全局运营检查')
        page.get_by_role('button',name='恢复全局操作',exact=True).click()
        page.get_by_text('全局停止未启用',exact=True).wait_for()
        conflict[0]=True
        page.get_by_label('账号操作原因',exact=True).fill('准备暂停核实下一轮内容')
        page.get_by_role('button',name='暂停账号',exact=True).click()
        page.get_by_text('运营规则已变化，请刷新核对',exact=True).wait_for()
        assert len(posts)==5
        page.evaluate("window.fixtureRole='viewer'")
        page.get_by_role('button',name='刷新状态',exact=True).click()
        page.locator('form[data-health-account]').wait_for(state='detached')
        assert page.get_by_role('button',name='紧急停止',exact=True).is_disabled()
        assert page.get_by_role('button',name='恢复全局操作',exact=True).is_disabled()
        assert page.evaluate('window.policyRefreshes')==4
        browser.close()
