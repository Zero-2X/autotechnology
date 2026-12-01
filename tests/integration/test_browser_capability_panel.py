"""Execute the actual panel with a fake DOM; no browser or platform actions."""
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from modules.operations.capabilities import capability_report
from modules.operations.policy import default_policy


def test_panel_filters_escapes_and_clears_stale_policy_on_failure(tmp_path):
    node = shutil.which('node')
    if not node:
        pytest.skip('Node required for console execution')
    root = Path(__file__).resolve().parents[2]
    policy = {**default_policy(), 'manual_only_platforms': ['X']}
    report = capability_report(root, policy=policy, development_direct=True)
    report['platforms'][0]['limitations'].append('<img src=x onerror=bad()>')
    fixture = tmp_path / 'report.json'
    fixture.write_text(json.dumps(report, ensure_ascii=False), encoding='utf-8')
    script = r'''
const fs=require('fs'), vm=require('vm'), assert=require('assert/strict');
const nodes=new Map();
function element(key){
  if(!nodes.has(key))nodes.set(key,{value:'',innerHTML:'',textContent:'',handlers:{},disabled:false,
    querySelector:element,appendChild(){},addEventListener(type,fn){this.handlers[type]=fn}});
  return nodes.get(key);
}
const fixture=JSON.parse(fs.readFileSync(process.argv[1],'utf8'));
let fail=false,calls=0;
const sandbox={document:{querySelector:element,createElement:element},state:{settings:{}},
  AbortController,setTimeout:()=>1,clearTimeout(){},fetch:async(url,options)=>{
    calls++; assert(url.endsWith('/internal/operations/capabilities'));assert(!options.method);
    if(fail)throw Error('offline');return {ok:true,json:async()=>({data:fixture})};
  }};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync('apps/web-console/src/assets/platform-capabilities.js','utf8'),sandbox);
(async()=>{
  const refresh=element('[data-capability-refresh]'),rows=element('[data-capability-rows]');
  await refresh.handlers.click();
  assert(rows.innerHTML.includes('当前规则阻止自动操作'));
  assert(rows.innerHTML.includes('仍需账号与任务检查'));
  assert(rows.innerHTML.includes('&lt;img src=x onerror=bad()&gt;'));
  assert(!rows.innerHTML.includes('<img src=x'));
  const select=element('[data-capability-filter]');select.value='X';select.handlers.change();
  assert(rows.innerHTML.includes('<h3>X</h3>'));assert(!rows.innerHTML.includes('<h3>抖音</h3>'));
  fail=true;await refresh.handlers.click();
  assert.equal(rows.innerHTML,'');assert(element('[data-capability-status]').textContent.includes('读取失败'));
  assert.equal(refresh.disabled,false);
  fail=false;await refresh.handlers.click();assert(rows.innerHTML.includes('<h3>X</h3>'));
  assert.equal(calls,3);
})().catch(error=>{console.error(error);process.exitCode=1});
'''
    result = subprocess.run([node, '-e', script, str(fixture)], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert result.returncode == 0, result.stdout + result.stderr
