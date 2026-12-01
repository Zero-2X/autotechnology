"""Production bootstrap pins every endpoint candidate despite stale UI state."""
from pathlib import Path
import shutil
import subprocess

import pytest


def test_bootstrapped_api_never_falls_back_to_development_port():
    node = shutil.which('node')
    if not node:
        pytest.skip('Node required')
    root = Path(__file__).resolve().parents[2]
    script = r"""
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const html=fs.readFileSync('apps/web-console/src/index.html','utf8');
assert(html.indexOf('<script src="assets/runtime-config.js">') < html.indexOf('<script>'));
const apiBase='http://127.0.0.1:18001';
const sandbox={window:{__workflowRuntimeConfig:{apiBase,mode:'production'}},state:{settings:{apiBase:'http://127.0.0.1:8000'}},location:{protocol:'http:',hostname:'127.0.0.1'},cacheState(){},$:()=>null,serverStateLoaded:false};
vm.createContext(sandbox);
for(const name of ['apiBaseCandidates','adoptApiBase']){
  const line=html.split('\n').find(row=>row.includes(`function ${name}(`));
  vm.runInContext(line,sandbox);
}
assert.deepEqual([...sandbox.apiBaseCandidates()],[apiBase]);
sandbox.adoptApiBase('http://127.0.0.1:8000');
assert.equal(sandbox.state.settings.apiBase,apiBase);
// Startup, server hydration and backup import all pass through migrate().
sandbox.seed={settings:{}};sandbox.XHS_ACCOUNT={id:'synthetic'};
vm.runInContext(html.slice(html.indexOf('function migrate(value)'),html.indexOf('function save()')),sandbox);
assert.equal(sandbox.migrate({settings:{apiBase:'http://127.0.0.1:8000'}}).settings.apiBase,apiBase);
const input={};sandbox.$=()=>input;sandbox.$$=()=>[];sandbox.state.settings.apiBase=apiBase;
vm.runInContext(html.slice(html.indexOf('function loadSettings()'),html.indexOf('async function health()')),sandbox);
sandbox.loadSettings();assert.equal(input.readOnly,true);assert(input.title.length>0);
sandbox.state.settings.apiBase='https://stale.invalid';
assert.deepEqual([...sandbox.apiBaseCandidates()],[apiBase]);
delete sandbox.window.__workflowRuntimeConfig;
sandbox.state.settings.apiBase='http://127.0.0.1:65534';
assert.deepEqual([...sandbox.apiBaseCandidates()],['http://127.0.0.1:65534','http://127.0.0.1:8000']);
"""
    result = subprocess.run([node, '-e', script], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert result.returncode == 0, result.stdout + result.stderr
