"""Read the comment workbench reached from an explicitly selected owned video."""
from __future__ import annotations
import asyncio
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playwright.async_api import async_playwright
from adapters.platform_browser.operator import session_dir

spec=importlib.util.spec_from_file_location('runner',ROOT/'scripts/open-platform-session.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)


async def main():
    out=ROOT/'.local/douyin-comments-inspect';out.mkdir(parents=True,exist_ok=True)
    captured=[]
    async with async_playwright() as runtime:
        ctx=await runtime.chromium.launch_persistent_context(str(session_dir('抖音','acct-抖音-1790808829864',ROOT)),headless=False,executable_path=runner._installed_chromium(),viewport={'width':1440,'height':960})
        try:
            page=ctx.pages[0] if ctx.pages else await ctx.new_page()
            async def capture(response):
                if 'comment' not in response.url.lower():return
                try:
                    doc=await response.json()
                    def walk(value):
                        if isinstance(value,dict):
                            if value.get('cid') and ('text' in value or 'content' in value):
                                user=value.get('user') or {}
                                captured.append({'id':str(value['cid']),'text':value.get('text') or value.get('content'),'video_id':str(value.get('aweme_id') or ''),'author':user.get('nickname'),'author_id':str(user.get('uid') or ''),'reply_count':value.get('reply_comment_total')})
                            for child in value.values():walk(child)
                        elif isinstance(value,list):
                            for child in value:walk(child)
                    walk(doc)
                except Exception:pass
            page.on('response',capture)
            ctx.on('page',lambda new_page:new_page.on('response',capture))
            await page.goto(runner.profile_for('抖音').home_url,wait_until='domcontentloaded')
            if not await runner._wait_for_login(page,runner.profile_for('抖音'),seconds=900):return
            (out/'home.txt').write_text(await page.locator('body').inner_text(),encoding='utf-8')
            await runner._click_first(page,('text=内容管理',))
            card=page.locator('[class*="video-card-new-"]').filter(has_text='Jev如何做结构化决策')
            await card.wait_for(state='visible',timeout=60000)
            await card.locator('[data-comment-entry-guide-target="true"]').click()
            await page.wait_for_timeout(6000)
            print('Open surfaces',[(p.url) for p in ctx.pages],flush=True)
            if len(ctx.pages)>1:
                page=ctx.pages[-1]
                await page.wait_for_load_state('domcontentloaded')
                await page.wait_for_timeout(5000)
            await runner._write_page_diagnostics(page,out,stage='comments')
            controls=await page.locator('input,textarea,[contenteditable="true"],button,[role="button"],span,div').evaluate_all("els=>els.filter(e=>(e.children.length<3)&&/回复|评论|Jev|什么|区别/.test(e.innerText||e.getAttribute('placeholder')||'')&&(e.innerText||'').length<400).map(e=>({tag:e.tagName,text:e.innerText,cls:e.className,placeholder:e.getAttribute('placeholder'),attrs:[...e.attributes].filter(a=>/^(data-|role|href)/.test(a.name)).map(a=>[a.name,a.value]),parent:e.parentElement?.outerHTML.slice(0,1400)})).slice(0,60)")
            (out/'controls.json').write_text(json.dumps(controls,ensure_ascii=False,indent=2),encoding='utf-8')
            (out/'comments.json').write_text(json.dumps(captured,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps({'url':page.url,'comments':captured},ensure_ascii=False))
            buttons=page.get_by_role('button',name='回复',exact=True)
            if await buttons.count()==1:
                ancestors=await buttons.evaluate("e=>{let rows=[];for(let p=e.parentElement,i=0;p&&i<5;p=p.parentElement,i++){let c=p.cloneNode(true);c.querySelectorAll('svg').forEach(s=>s.remove());rows.push({cls:p.className,html:c.outerHTML.slice(0,16000)})};return rows}")
                (out/'row.json').write_text(json.dumps(ancestors,ensure_ascii=False,indent=2),encoding='utf-8')
                await buttons.click()
                await page.wait_for_timeout(1500)
                await runner._write_page_diagnostics(page,out,stage='reply-editor')
                editors=await page.locator('input,textarea,[contenteditable="true"]').evaluate_all("els=>els.map(e=>({tag:e.tagName,cls:e.className,placeholder:e.getAttribute('placeholder')||e.getAttribute('data-placeholder'),html:e.parentElement?.parentElement?.outerHTML.slice(0,14000)}))")
                (out/'editors.json').write_text(json.dumps(editors,ensure_ascii=False,indent=2),encoding='utf-8')
                print(json.dumps({'editor_controls':[{k:v for k,v in e.items() if k!='html'} for e in editors]},ensure_ascii=False),flush=True)
        finally:await ctx.close()

if __name__=='__main__':asyncio.run(main())
