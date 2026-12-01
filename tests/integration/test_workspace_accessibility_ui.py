"""Keyboard and responsive checks with every request intercepted by synthetic services."""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright
from test_workspace_navigation_ui import console

SHOTS=Path('.local/quality-pilot/browser-u10')


def test_primary_views_reflow_control_names_and_target_sizes():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime) as (page,calls):
                await page.evaluate('__workspaceAccessibility.ready')
                await page.wait_for_load_state('networkidle')
                SHOTS.mkdir(parents=True,exist_ok=True)
                for width in [320,390,768,1024,1440]:
                    await page.set_viewport_size({'width':width,'height':900})
                    for route in ['overview','content','publishing','inbox/manual','accounts','settings','tasks','pilot','sources']:
                        await page.evaluate('(route)=>__workspaceNavigation.go(route,{focus:false})',route)
                        await page.wait_for_timeout(60)
                        result=await page.evaluate("""() => {
                          const root=document.querySelector('.view.active'),visible=e=>e.checkVisibility()&&e.getClientRects().length;
                          const named=e=>e.getAttribute('aria-label')||e.getAttribute('title')||(e.getAttribute('aria-labelledby')||'').split(' ').some(id=>document.getElementById(id)?.textContent.trim())||[...e.labels||[]].some(l=>l.textContent.trim());
                          const controls=[...root.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(visible);
                          return {overflow:document.documentElement.scrollWidth>innerWidth,
                            unnamed:controls.filter(e=>!named(e)).map(e=>e.outerHTML),
                            small:[...root.querySelectorAll('button,summary')].filter(visible).filter(e=>e.getBoundingClientRect().height<(innerWidth<=760?43.5:35.5)).map(e=>e.outerHTML),
                            smallText:controls.filter(e=>!['checkbox','radio','file'].includes(e.type)&&innerWidth<=760&&parseFloat(getComputedStyle(e).fontSize)<16).map(e=>e.outerHTML)};
                        }""")
                        assert result=={'overflow':False,'unnamed':[],'small':[],'smallText':[]},(width,route,result)
                        if (width,route) in [(320,'content'),(390,'accounts'),(768,'settings')]:await page.screenshot(path=str(SHOTS/f'{route}-{width}.png'),full_page=True)
    asyncio.run(exercise())


def test_skip_link_common_modal_keyboard_and_focus_return():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/accounts') as (page,calls):
                await page.evaluate('__workspaceAccessibility.ready')
                original=await page.evaluate('location.hash')
                await page.locator('.workspace-skip-link').focus()
                await page.keyboard.press('Enter')
                assert await page.evaluate("document.activeElement.id==='workspaceMain' && location.hash") == original
                await page.locator('#addAccountBtn').click()
                await page.wait_for_function("document.querySelector('#modalBackdrop .modal').contains(document.activeElement)")
                assert await page.locator('.shell').evaluate('e=>e.inert')
                assert await page.evaluate("getComputedStyle(document.documentElement).overflowY==='hidden'")
                dialog=page.get_by_role('dialog',name='登记账号',exact=True)
                assert await dialog.count()==1
                await page.locator('#confirmModal').focus()
                await page.keyboard.press('Tab')
                assert await page.locator('#closeModal').evaluate('e=>document.activeElement===e')
                assert await page.locator('#closeModal').evaluate("e=>getComputedStyle(e).outlineStyle==='solid'&&parseFloat(getComputedStyle(e).outlineWidth)>=2")
                await page.keyboard.press('Shift+Tab')
                assert await page.locator('#confirmModal').evaluate('e=>document.activeElement===e')
                await page.keyboard.press('Escape')
                await page.wait_for_function("!document.querySelector('.shell').inert")
                assert await page.locator('#addAccountBtn').evaluate('e=>document.activeElement===e')
                await page.set_viewport_size({'width':390,'height':700})
                await page.locator('#addAccountBtn').click()
                await page.wait_for_function("document.querySelector('#modalBackdrop .modal').contains(document.activeElement)")
                assert await page.locator('#modalBackdrop .modal').evaluate('e=>e.getBoundingClientRect().width<=innerWidth-20')
                SHOTS.mkdir(parents=True,exist_ok=True)
                await page.screenshot(path=str(SHOTS/'account-dialog-390.png'),full_page=True)
                await page.locator('#addAccountBtn').evaluate('e=>e.disabled=true')
                await page.keyboard.press('Escape')
                await page.wait_for_function("document.activeElement===document.querySelector('#view-accounts h1')")
    asyncio.run(exercise())


def test_generation_and_editor_forms_have_names_and_one_main_landmark():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/content') as (page,calls):
                await page.evaluate('__workspaceAccessibility.ready')
                await page.set_viewport_size({'width':320,'height':700})
                await page.locator('#newContentBtn').click()
                await page.wait_for_function("document.querySelector('#modalBackdrop .modal').contains(document.activeElement)")
                await page.get_by_label('选题 / 内容要求',exact=True).fill('Synthetic accessibility topic')
                await page.evaluate("document.querySelectorAll('#modalBody details').forEach(d=>d.open=true)")
                result=await page.locator('#modalBody').evaluate("""root=>[...root.querySelectorAll('input:not([type=hidden]),textarea,select')].filter(e=>e.checkVisibility()&&e.getClientRects().length).filter(e=>!e.getAttribute('aria-label')&&!e.getAttribute('aria-labelledby')&&!e.labels?.length).map(e=>e.outerHTML)""")
                assert result==[],result
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.keyboard.press('Escape')
                await page.wait_for_function("!document.querySelector('#modalBackdrop').classList.contains('open')")
                await page.locator('[data-content-editor-open="content-draft"]').click()
                assert await page.get_by_role('main').count()==1
                assert await page.locator('#contentEditorPage').is_visible()
                result=await page.locator('#contentEditorPage').evaluate("root=>[...root.querySelectorAll('input,textarea,select')].filter(e=>!e.labels?.length&&!e.getAttribute('aria-label')).map(e=>e.outerHTML)")
                assert result==[],result
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    asyncio.run(exercise())


def test_dynamic_nested_native_dialogs_and_auth_inert_ownership():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/accounts') as (page,calls):
                await page.evaluate('__workspaceAccessibility.ready')
                await page.locator('#addAccountBtn').click()
                await page.wait_for_function("document.querySelector('#modalBackdrop .modal').contains(document.activeElement)")
                parent_focus=await page.evaluate('document.activeElement.id')
                await page.evaluate("""() => {
                  const layer=document.createElement('div');layer.id='nested-fixture';layer.className='modal-backdrop open';layer.style.zIndex=2000;
                  layer.innerHTML='<section class="modal" role="dialog" aria-modal="true"><h2>Nested synthetic dialog</h2><label>Nested field<input id="nested-field"></label><button aria-label="关闭">Close</button></section>';
                  layer.querySelector('button').onclick=()=>layer.remove();document.body.append(layer);
                }""")
                await page.wait_for_function("document.activeElement.id==='nested-field'")
                assert await page.get_by_role('dialog',name='Nested synthetic dialog').count()==1
                await page.keyboard.press('Escape')
                await page.wait_for_function('(id)=>document.activeElement.id===id',arg=parent_focus)
                await page.keyboard.press('Escape')
                await page.wait_for_function("document.activeElement.id==='addAccountBtn'")
                await page.locator('#workspaceSidebarTools').click()
                await page.wait_for_function("document.querySelector('#workspaceNavigationDialog').open")
                await page.evaluate("""() => {
                  document.documentElement.classList.add('console-auth-locked');document.querySelector('.console-auth-overlay').hidden=false;
                }""")
                await page.wait_for_function("document.querySelector('.console-auth-overlay').contains(document.activeElement)")
                assert not await page.locator('#workspaceNavigationDialog').evaluate('e=>e.open')
                await page.keyboard.press('Escape')
                assert await page.locator('.console-auth-overlay').is_visible()
                await page.evaluate('closeModal()')
                assert await page.locator('.shell').evaluate('e=>e.inert')
                await page.evaluate("document.documentElement.classList.remove('console-auth-locked');document.querySelector('.console-auth-overlay').hidden=true")
                await page.wait_for_function("!document.querySelector('.shell').inert")
    asyncio.run(exercise())


def test_scroll_region_live_status_reduced_motion_and_semantic_contrast():
    def luminance(hex_color):
        rgb=[int(hex_color.strip().lstrip('#')[i:i+2],16)/255 for i in (0,2,4)]
        return sum(weight*(v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4) for weight,v in zip((0.2126,0.7152,0.0722),rgb))
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/accounts') as (page,calls):
                await page.evaluate('__workspaceAccessibility.ready')
                await page.set_viewport_size({'width':320,'height':700})
                region=page.get_by_role('region',name='账号表格',exact=True)
                await region.focus();await page.keyboard.press('ArrowRight');await page.wait_for_timeout(180)
                assert await region.evaluate('e=>e.scrollLeft>0')
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                assert await page.locator('#toast').get_attribute('aria-live')=='polite'
                assert await page.locator('#toast').get_attribute('role')=='status'
                assert await page.locator('#addAccountBtn').evaluate("e=>getComputedStyle(e).transitionDuration.split(',').every(v=>parseFloat(v)===0)")
                colors=await page.evaluate("""() => {
                  const s=getComputedStyle(document.documentElement),pairs=[['text','page'],['text-muted','surface'],['success','success-soft'],['warning','warning-soft'],['danger','danger-soft'],['info','info-soft']];
                  return pairs.map(p=>p.map(n=>s.getPropertyValue('--color-'+n).trim()));
                }""")
                for foreground,background in colors:
                    light,dark=sorted([luminance(foreground),luminance(background)],reverse=True)
                    assert (light+0.05)/(dark+0.05)>=4.5,(foreground,background)
                await page.set_viewport_size({'width':1024,'height':900})
                session=await page.context.new_cdp_session(page)
                await session.send('Emulation.setTouchEmulationEnabled',{'enabled':True,'maxTouchPoints':1})
                assert await page.evaluate("matchMedia('(pointer:coarse)').matches")
                assert await page.locator('#addAccountBtn').evaluate('e=>e.getBoundingClientRect().height>=44')
    asyncio.run(exercise())
