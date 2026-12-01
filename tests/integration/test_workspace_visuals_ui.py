"""Visual-gate failure injection and the editor scroll regression it exposed."""
import asyncio
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright
from test_workspace_navigation_ui import console

ROOT=Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location('workspace_visuals',ROOT/'scripts/check_workspace_visuals.py')
visuals=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(visuals)


def test_visual_gate_is_read_only_and_refuses_missing_or_changed_environment(tmp_path):
    baseline=tmp_path/'baseline';actual=tmp_path/'actual';baseline.mkdir();actual.mkdir()
    manifest={'format_version':1,'environment':{'system':'synthetic','browser':'fixture'},'threshold':visuals.THRESHOLD,
        'scenes':[{'name':'fixture','file':'fixture.png','viewport':{'width':100,'height':100}}]}
    assert visuals.assess(baseline,actual,manifest)['reason']=='missing_manifest'
    assert not list(baseline.iterdir())
    (baseline/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    assert visuals.assess(baseline,actual,manifest)['scenes'][0]['reason']=='missing_image'
    Image.new('RGB',(100,100),'white').save(baseline/'fixture.png')
    Image.new('RGB',(100,100),'white').save(actual/'fixture.png')
    before={p.name:sha256(p.read_bytes()).hexdigest() for p in baseline.iterdir()}
    assert visuals.assess(baseline,actual,manifest)['passed']
    changed=deepcopy(manifest);changed['environment']['browser']='another'
    assert visuals.assess(baseline,actual,changed)['reason']=='environment_mismatch'
    Image.new('RGB',(110,100),'white').save(actual/'fixture.png')
    assert visuals.assess(baseline,actual,manifest)['scenes'][0]['reason']=='size_mismatch'
    assert (actual/'diff/fixture.png').is_file()
    assert before=={p.name:sha256(p.read_bytes()).hexdigest() for p in baseline.iterdir()}


def test_real_layout_shift_fails_the_visual_comparison(tmp_path,monkeypatch):
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/accounts',init_script=visuals.FIXED_DATE) as (page,calls):
                await page.wait_for_load_state('networkidle');await page.evaluate('document.fonts.ready')
                await page.locator('#toast.show').wait_for(state='hidden')
                expected=tmp_path/'expected.png';actual=tmp_path/'actual.png';diff=tmp_path/'diff.png'
                await page.screenshot(path=str(expected),animations='disabled',caret='hide')
                digest=sha256(expected.read_bytes()).hexdigest()
                await page.add_style_tag(content='#view-accounts .page-head{padding-top:40px!important}')
                await page.screenshot(path=str(actual),animations='disabled',caret='hide')
                result=visuals.compare_images(expected,actual,diff)
                assert not result['passed'] and result['changed_ratio']>visuals.THRESHOLD['max_changed_ratio']
                assert result['bounds'] and diff.is_file()
                assert sha256(expected.read_bytes()).hexdigest()==digest
    asyncio.run(exercise())
    baseline=tmp_path/'baseline';output=tmp_path/'output';baseline.mkdir()
    manifest={'format_version':1,'environment':{'system':'synthetic'},'threshold':visuals.THRESHOLD,
        'scenes':[{'name':'shifted-account-page','file':'fixture.png','viewport':{'width':1440,'height':1000}}]}
    (baseline/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    (baseline/'fixture.png').write_bytes((tmp_path/'expected.png').read_bytes())
    digest=sha256((baseline/'fixture.png').read_bytes()).hexdigest()
    async def changed_capture(target):
        target.mkdir(parents=True,exist_ok=True)
        (target/'fixture.png').write_bytes((tmp_path/'actual.png').read_bytes())
        return manifest
    monkeypatch.setattr(visuals,'capture',changed_capture)
    monkeypatch.setattr('sys.argv',['check_workspace_visuals.py','--baseline-dir',str(baseline),'--output-dir',str(output)])
    assert visuals.main()==1
    report=json.loads((output/'report.json').read_text(encoding='utf-8'))
    assert not report['passed'] and report['scenes'][0]['bounds']
    assert (output/'diff/fixture.png').is_file()
    assert sha256((baseline/'fixture.png').read_bytes()).hexdigest()==digest


def test_mobile_editor_opens_at_heading_after_scrolled_library_entry():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/content') as (page,calls):
                await page.set_viewport_size({'width':390,'height':844})
                await page.wait_for_load_state('networkidle')
                button=page.locator('[data-content-editor-open="content-draft"]')
                await button.scroll_into_view_if_needed()
                assert await page.evaluate('scrollY')>100
                await button.click()
                await page.wait_for_function("scrollY===0 && document.activeElement===document.querySelector('[data-editor-heading]')")
                assert await page.locator('[data-editor-heading]').is_visible()
                assert await page.locator('[data-editor-back]').is_visible()
                assert await page.evaluate("state.contents.find(c=>c.id==='content-draft').title")=='工程草稿'
    asyncio.run(exercise())
