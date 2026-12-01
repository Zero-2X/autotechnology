import shutil
import subprocess
from pathlib import Path

import pytest


def test_actual_video_save_handler_revokes_approval_after_visibility_change():
    node = shutil.which('node')
    if not node:
        pytest.skip('Node required for console execution')
    root = Path(__file__).resolve().parents[2]
    script = r'''
const vm=require('vm'),fs=require('fs'),assert=require('assert/strict');
let visibility='PUBLIC', audience='false',saved=0,handler;
const panel={querySelector(selector){return {value:selector.includes('youtube-visibility')?visibility:selector.includes('youtube-audience')?audience:selector.includes('path')?'D:/fixture.mp4':selector.includes('mime')?'video/mp4':''}}};
const item={id:'content',status:'ready',approval:{reviewedAt:'old'},deliveries:{X:{status:'verified'}},variants:[{platform:'YouTube',youtube_options:{visibility:'PRIVATE',made_for_kids:false},video:{video_path:'D:/fixture.mp4',mime_type:'video/mp4'}}]};
const sandbox={window:{__videoContentId:'content'},state:{contents:[item]},modalMode:'studio-video-assets',
 document:{addEventListener(type,fn){handler=fn}},$:()=>panel,save(){saved++},closeModal(){},renderAll(){},toast(){}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync('apps/web-console/src/assets/youtube-publish-controls.js','utf8'),sandbox);
assert(sandbox.window.browserVisibilitySummary(item.variants[0]).includes('私享'));
assert(sandbox.window.browserVisibilitySummary({platform:'YouTube'}).includes('未正确填写'));
assert(sandbox.window.browserVisibilitySummary({platform:'YouTube',youtube_options:{visibility:['PRIVATE'],made_for_kids:false}}).includes('未正确填写'));
assert(sandbox.window.browserVisibilitySummary({platform:'TikTok'}).includes('尚未核实'));
assert(sandbox.window.browserVisibilitySummary({platform:'X',privacy_status:'private'}).includes('不受支持'));
const html=fs.readFileSync('apps/web-console/src/index.html','utf8');
const start=html.indexOf("document.addEventListener('click',event=>{if(event.target.id!=='confirmModal'||modalMode!=='studio-video-assets')return;");
const end=html.indexOf('function ensureBridgeCard()',start);assert(start>=0&&end>start);
vm.runInContext(html.slice(start,end),sandbox);
const event={target:{id:'confirmModal'},preventDefault(){},stopImmediatePropagation(){}};
handler(event);
assert.equal(saved,1);assert.equal(item.variants[0].youtube_options.visibility,'PUBLIC');
assert.equal(item.status,'review');assert.equal(item.approval,undefined);assert.equal(item.deliveries.X.status,'verified');
visibility='INVALID';handler(event);
assert.equal(saved,1);assert.equal(item.variants[0].youtube_options.visibility,'PUBLIC');
visibility='PRIVATE';audience='';handler(event);assert.equal(saved,1);
visibility='';audience='';handler(event);assert.equal(saved,2);
assert.deepEqual(JSON.parse(JSON.stringify(item.variants[0].youtube_options)),{});
'''
    result = subprocess.run([node, '-e', script], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert result.returncode == 0, result.stdout + result.stderr
