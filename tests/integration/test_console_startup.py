"""Exercise script ordering with separate script tags, like a browser."""
import shutil
import subprocess
from pathlib import Path
import sys

import pytest


def test_dashboard_recovers_from_stale_local_api_url_before_loading_state():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed for dashboard execution checks")
    root = Path(__file__).resolve().parents[2]
    script = r"""
const vm = require('node:vm'), fs = require('node:fs'), assert = require('node:assert/strict');
const listeners = {}, calls = [], intervals = [], elements = new Map();
let persisted = JSON.stringify({accounts:[{id:'existing-xhs',platform:'小红书',name:'测试账号'}],settings:{apiBase:'http://127.0.0.1:65534'}});
function element(key) {
    if (!elements.has(key)) elements.set(key, {
      value:'', innerHTML:'', textContent:'', className:'',
      style:{}, children:[], files:[],
      classList:{contains:()=>false,add(){},remove(){},toggle(){}},
      addEventListener(){}, dataset:{}, querySelector:()=>null, querySelectorAll:()=>[],
      appendChild(child){this.children.push(child);return child}, insertBefore(child){this.children.push(child);return child},
      remove(){}, removeAttribute(){}, click(){}
    });
  return elements.get(key);
}
const sandbox = {
  console, structuredClone, AbortController,
  addEventListener(){},
  MutationObserver:class {observe(){}},
  document: {
        querySelector:element, querySelectorAll:()=>[], createElement:tag=>element(`created-${tag}-${elements.size}`),
        body:element('body'),
    addEventListener(type, fn){(listeners[type] ??= []).push(fn)}
  },
  location:{protocol:'http:',hostname:'127.0.0.1'},
  localStorage:{getItem:()=>persisted,setItem(_key,value){persisted=value}},
  setTimeout:()=>1, clearTimeout(){}, setInterval(fn){intervals.push(fn)},
  fetch:async(url, options={})=>{
    calls.push([url,options.method||'GET']);
    if(url.startsWith('http://127.0.0.1:65534')) throw new Error('stale local API URL');
    return {ok:true,json:async()=>({data:url.endsWith('/session')?{status:'connected'}:{state:null}})};
  }
};
sandbox.window=sandbox;
vm.createContext(sandbox);
const html=fs.readFileSync('apps/web-console/src/index.html','utf8');
for(const match of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInContext(match[1],sandbox);
(async()=>{
  for(const fn of listeners.DOMContentLoaded||[]) await fn();
  assert(calls.some(([url])=>url.endsWith('/health/live')));
  assert(calls.some(([url])=>url.startsWith('http://127.0.0.1:65534')));
  assert(calls.some(([url])=>url.startsWith('http://127.0.0.1:8000')));
  assert(calls.some(([url,method])=>url.endsWith('/internal/console/state')&&method==='GET'));
  assert(calls.some(([url,method])=>url.endsWith('/internal/console/state')&&method==='PUT'));
  assert(calls.some(([url])=>url.endsWith('/session')));
  assert.equal(intervals.length,4);
  assert.equal(vm.runInContext('state.settings.apiBase',sandbox),'http://127.0.0.1:8000');
  assert.equal(vm.runInContext('state.accounts[0].status',sandbox),'connected');
  assert.equal(vm.runInContext("migrate({...seed,accounts:[{...XHS_ACCOUNT,name:'已修改名称'}]}).accounts[0].name",sandbox),'已修改名称');
})().catch(error=>{console.error(error);process.exitCode=1});
"""
    result = subprocess.run([node, "-e", script], cwd=root, capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stdout + result.stderr


def test_direct_browser_publish_does_not_stop_at_draft_prepared():
    """The development auto-submit path must keep polling past the fill step."""
    root = Path(__file__).resolve().parents[2]
    html = (root / "apps" / "web-console" / "src" / "index.html").read_text(encoding="utf-8")
    start = html.index("async function browserPublish")
    fragment = html[start:html.index("function decorateBrowserPublishButtons", start)]
    assert "let draftNoticeShown=false" in fragment
    assert "if(!direct){toast" in fragment
    assert "draftNoticeShown=true}continue" in fragment
    assert "if(['publish_submitted','submitted_unknown'].includes(job.status))" in fragment
    assert "async function pollXhsPublishJobs()" in html
    assert "XHS_LAUNCH_NOT_FOUND" in html


def test_generic_browser_runner_is_directly_runnable():
    """The subprocess entry point must import workspace adapters from scripts/."""
    root = Path(__file__).resolve().parents[2]
    runner = root / "scripts" / "open-platform-session.py"
    result = subprocess.run(
        [sys.executable, str(runner), "--help"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "--platform PLATFORM" in result.stdout


def test_browser_dispatch_is_persisted_and_recovered_after_refresh():
    """A refresh must keep polling a direct browser job instead of losing its receipt."""
    root = Path(__file__).resolve().parents[2]
    html = (root / "apps" / "web-console" / "src" / "index.html").read_text(encoding="utf-8")
    start = html.index("async function markBrowserDispatch")
    fragment = html[start:html.index("function decorateBrowserPublishButtons", start)]
    assert "status:'dispatching'" in fragment
    assert "async function pollBrowserJobs()" in fragment
    assert "['dispatching','verification_required'].includes(delivery.status)" in fragment
    assert "pollBrowserJobs()" in fragment
    assert "setInterval(()=>{if(!document.hidden){recoverBrowserDeliveries();pollBrowserSessions();pollBrowserJobs();pollXhsPublishJobs()}}" in html
    assert 'dispatching:"发布中"' in html
    assert "activeBrowserDeliveries" in html
    assert 'dev_direct:"开发直发"' in html


def test_browser_submission_preserves_direct_publish_audit_flag():
    """A browser receipt must retain whether the job used development direct publish."""
    root = Path(__file__).resolve().parents[2]
    html = (root / "apps" / "web-console" / "src" / "index.html").read_text(encoding="utf-8")
    start = html.index("async function markBrowserSubmission")
    fragment = html[start:html.index("function browserPublish", start)]
    assert "directRequested=previous.autoPublish===true||result.auto_publish===true||result.autoPublish===true" in fragment
    assert "autoPublish:directRequested" in fragment
    assert "error.code=payload?.detail?.code||''" in html
    assert "error.code==='BROWSER_JOB_NOT_FOUND'" in fragment
    assert "result.status==='failed'?'failed'" in html


def test_content_studio_exposes_imagegen_asset_shelf_and_visual_pending_slot():
    """ImageGen provenance and pending media state remain visible in the workspace."""
    root = Path(__file__).resolve().parents[2]
    html = (root / "apps" / "web-console" / "src" / "index.html").read_text(encoding="utf-8")
    assert 'id="studioAssetShelf"' in html
    assert "Codex ImageGen 资产库" in html
    assert "data-asset-prompt" in html
    assert "asset-shelf-sidecar" in html
    assert 'id="platformRouteGrid"' in html
    assert "renderPlatformRouteBoard" in html
    assert "navIconStyles" in html
    assert "默认生成六个平台的独立表达" in html
    assert '#contentGrid .content-card:not(:has(>img))::before' in html
    assert "const iconSvgs" in html


def test_operator_guidance_self_check_and_controlled_reply_path_are_visible():
    root = Path(__file__).resolve().parents[2]
    html = (root / "apps" / "web-console" / "src" / "index.html").read_text(encoding="utf-8")
    assert "panel.id = 'nextStepPanel'" in html
    assert "card.id = 'systemSelfCheckCard'" in html
    assert "/internal/system/self-check" in html
    assert "id=\"policyBrowserReply\"" in html
    assert "sendButton.id='sendReplyBrowserBtn'" in html
    assert "id=\"importExternalId\"" in html
    assert "studio-advanced" in html
    assert "当前还没有跨平台实时收件箱授权" in html
    assert "if(false&&composeActions" not in html
