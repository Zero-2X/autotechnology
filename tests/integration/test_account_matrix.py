import subprocess
from pathlib import Path

import pytest

from apps.api.main import _approved_publish_inputs
from modules.platforms.delivery import DeliveryError


def test_matrix_tasks_are_independent_idempotent_and_do_not_reuse_submission():
    script = Path('apps/web-console/src/assets/account-matrix.js').read_text(encoding='utf-8').split('window.createMatrixTasks')[0]
    check = r'''
const assert = require('node:assert/strict');
const snapshot={accounts:[{id:'a',name:'same',platform:'X'},{id:'b',name:'same',platform:'X'}],contents:[{id:'source',status:'submitted',deliveries:{X:{status:'submitted'}},approval:{reviewedAt:'old'},variants:[{platform:'X',title:'Title',body:'Body'}],mediaAssets:[]}]};
const tasks=createMatrixTasks(snapshot,'source',['a','b']);
assert.equal(tasks.length,2);assert.notEqual(tasks[0].id,tasks[1].id);
assert.equal(tasks[0].accountId,'a');assert.equal(tasks[1].accountId,'b');
assert.equal(tasks[0].deliveries,undefined);assert.equal(tasks[0].approval,undefined);
tasks[0].deliveries={X:{status:'submitted'}};
assert.equal(tasks[1].deliveries,undefined);
assert.equal(createMatrixTasks(snapshot,'source',['a'])[0],tasks[0]);
assert.equal(snapshot.contents.length,3);
assert.throws(()=>createMatrixTasks(snapshot,'source',['unknown']));
assert.equal(snapshot.contents.length,3);
snapshot.contents.find(c=>c.id==='source').generation={job_id:'gen-root',request_id:'model-proof'};
const more={...snapshot,contents:[snapshot.contents.find(c=>c.id==='source')]};
const child=createMatrixTasks(more,'source',['a'])[0];
assert.equal(child.generation.job_id,undefined);assert.equal(child.generation.source_job_id,'gen-root');
assert.equal(child.generation.request_id,'model-proof');
'''
    result = subprocess.run(['node', '-e', script + check], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_matrix_publish_rejects_other_account_even_with_same_name(monkeypatch):
    monkeypatch.setenv('WORKFLOW_DEV_DIRECT_PUBLISH', '1')
    state={'accounts':[{'id':'a','name':'same','platform':'X'}, {'id':'b','name':'same','platform':'X'}],
           'contents':[{'id':'task-a','status':'review','accountId':'a','matrixAccountId':'a','variants':[{'platform':'X','body':'Test'}]}]}
    with pytest.raises(DeliveryError) as caught:
        _approved_publish_inputs(state, content_id='task-a', platform='X', requested_account={'id':'b'})
    assert caught.value.code == 'PUBLISH_ACCOUNT_MISMATCH'
    _, account, _ = _approved_publish_inputs(state, content_id='task-a', platform='X', requested_account={'id':'a'})
    assert account['id'] == 'a'
