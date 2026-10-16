"""Read-only creator-workbench evidence for a submitted title (no resubmission)."""
from __future__ import annotations
import argparse
import asyncio
import importlib.util
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adapters.platform_browser.operator import session_dir
from playwright.async_api import async_playwright

spec = importlib.util.spec_from_file_location('platform_runner', ROOT / 'scripts/open-platform-session.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


async def run(args):
    xhs = args.platform == '小红书'
    profile = runner.profile_for(args.platform) if not xhs else None
    output = ROOT / '.local' / 'publish-checks' / args.check_id
    output.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as runtime:
        directory = ROOT / '.local/browser-accounts' / args.account if xhs else session_dir(args.platform, args.account, ROOT)
        context = await runtime.chromium.launch_persistent_context(str(directory),
            headless=False, executable_path=runner._installed_chromium(), viewport={'width':1440,'height':960})
        try:
            page=context.pages[0] if context.pages else await context.new_page()
            await page.goto('https://creator.xiaohongshu.com/' if xhs else profile.home_url,wait_until='domcontentloaded',timeout=45000)
            await page.wait_for_timeout(2000)
            authenticated=False
            if xhs:
                deadline=time.monotonic()+args.wait_login
                while time.monotonic()<deadline:
                    text=await page.locator('body').inner_text()
                    if '/login' not in page.url and not any(label in text for label in ('扫码登录','验证码登录','手机号登录')) and any(label in text for label in ('笔记管理','发布笔记')):
                        authenticated=True
                        break
                    if args.wait_login>15 and not (output/'waiting-login.json').exists():
                        (output/'waiting-login.json').write_text(json.dumps({'status':'login_required','url':page.url,'account_id':args.account}),encoding='utf-8')
                        print('Waiting for account owner to log in in the dedicated Xiaohongshu window',flush=True)
                    await page.wait_for_timeout(1000)
            else:
                authenticated=bool(await runner._wait_for_login(page,profile,seconds=args.wait_login))
            if not authenticated:
                result={'status':'login_required','account_id':args.account}
            else:
                await runner._click_first(page,("text=笔记管理",) if xhs else ("text=内容管理",))
                await page.wait_for_timeout(1500)
                if not xhs:
                    await runner._click_first(page,("text=作品管理", "text=视频管理"))
                search=page.get_by_placeholder('搜索作品' if not xhs else '搜索已发布的笔记')
                try:
                    await search.first.wait_for(state='visible',timeout=30000)
                except Exception:
                    pass
                if await search.count() and await search.first.is_visible():
                    await search.first.fill(args.title);await search.first.press('Enter');await page.wait_for_timeout(5000)
                deadline=time.monotonic()+60
                while time.monotonic()<deadline:
                    text=await page.locator('body').inner_text()
                    if args.title in text or (not any(word in text for word in ('加载中','loading')) and any(word in text for word in ('没有找到','暂无作品','暂无视频','无相关作品','已发布','审核中','未通过'))):
                        break
                    await page.wait_for_timeout(2000)
                diagnostics=await runner._write_page_diagnostics(page,output,stage='management')
                text=await page.locator('body').inner_text()
                links=await page.locator('a[href]').evaluate_all("els=>els.map(e=>({text:e.innerText,href:e.href})).filter(x=>x.text||/video|note|manage/.test(x.href)).slice(0,100)")
                if args.inspect_controls:
                    controls=await page.locator('button,a,[role="button"],span,div').evaluate_all("els=>els.filter(e=>e.children.length<3 && /评论|Jev如何/.test(e.innerText||'') && (e.innerText||'').length<350).map(e=>({tag:e.tagName,text:e.innerText,cls:e.className,attrs:[...e.attributes].filter(a=>/^(data-|role|href)/.test(a.name)).map(a=>[a.name,a.value]),parent:e.parentElement?.outerHTML.slice(0,1800)})).slice(0,30)")
                    (output/'controls.json').write_text(json.dumps(controls,ensure_ascii=False,indent=2),encoding='utf-8')
                result={'status':'needs_verification','account_id':args.account,'title':args.title,'title_found':args.title in text,'url':page.url,'links':links,**diagnostics}
            (output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(result,ensure_ascii=False))
        finally:
            await context.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--platform',required=True);parser.add_argument('--account',required=True);parser.add_argument('--title',required=True);parser.add_argument('--check-id',required=True)
    parser.add_argument('--wait-login',type=int,default=15)
    parser.add_argument('--inspect-controls',action='store_true')
    asyncio.run(run(parser.parse_args()))
