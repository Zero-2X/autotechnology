from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[3]


def test_scan_import_requires_stable_id_and_deduplicates_per_account():
    source = ROOT / "apps" / "web-console" / "src" / "assets" / "xhs-inbox-controls.js"
    script = r'''
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const sandbox={window:{}};vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),sandbox);
const controls=sandbox.window.__xhsInboxImports;
const existing=[
  {id:'thread-existing',account:'acct-a',external_id:'same-id'},
  {id:'thread-other-account',account:'acct-b',external_id:'shared-id'},
];
assert.equal(controls.findDuplicate(existing,'acct-a','same-id').id,'thread-existing');
assert.equal(controls.findDuplicate(existing,'acct-b','same-id'),null);
const plan=controls.planScanImport([
  {external_id:'same-id',text:'already imported'},
  {external_id:'shared-id',text:'belongs to a different account'},
  {external_id:'fresh-id',text:'new message'},
  {external_id:'fresh-id',text:'duplicate in this scan'},
  {external_id:null,text:'no stable platform id'},
  {external_id:'bad id',text:'malformed platform id'},
  {external_id:'blank-text',text:'   '},
],existing,'acct-a');
assert.equal(plan.scanned,7);
assert.equal(plan.items.length,2);
assert.equal(JSON.stringify(plan.items.map(item=>item.external_id)),JSON.stringify(['shared-id','fresh-id']));
assert.equal(plan.duplicates,2);
assert.equal(plan.skipped,3);
const scoped=[
 {id:'x',accountId:'a',platform:'X',external_id:'same'},
 {id:'xhs',accountId:'a',platform:'小红书',external_id:'same'},
 {id:'conflict',accountId:'a',account_id:'b',platform:'小红书',external_id:'conflict'},
 {id:'history',accountId:'a',platform:'小红书',messages:[{external_message_id:'old'}]},
];
assert.equal(controls.findDuplicate(scoped,'a','same','X').id,'x');
assert.equal(controls.findDuplicate(scoped,'a','same','小红书').id,'xhs');
assert.equal(controls.findDuplicate(scoped,'a','old','小红书').id,'history');
assert.equal(controls.findDuplicate(scoped,'a','conflict','小红书'),null);
assert.throws(()=>controls.findDuplicate([...scoped,{...scoped[1],id:'second'}],'a','same','小红书'),/多个会话/);
const scopedPlan=controls.planScanImport([{external_id:'same',text:'known'},{external_id:'conflict',text:'new'}],scoped,'a');
assert.equal(scopedPlan.duplicates,1);assert.equal(scopedPlan.items.length,1);
assert.equal(controls.planScanImport([{external_id:'same',text:'new'}],[scoped[0]],'a').items.length,1);
'''
    result = subprocess.run(
        [shutil.which("node") or "node", "-e", script, str(source)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stdout + result.stderr
