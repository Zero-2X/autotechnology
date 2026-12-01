"""Opt-in visual gate over intercepted synthetic services; never opens a platform."""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import platform
import sys

from PIL import Image, ImageChops
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests/integration'))
from test_workspace_navigation_ui import console  # noqa: E402

BASELINE = ROOT / 'tests/visual/workspace-baselines'
OUTPUT = ROOT / '.local/quality-pilot/workspace-visuals'
THRESHOLD = {'channel_delta': 16, 'max_changed_ratio': 0.0005}
VIEWPORTS = {'desktop': {'width': 1440, 'height': 1000}, 'mobile': {'width': 390, 'height': 844}}
ROUTES = ['overview', 'content', 'publishing', 'accounts', 'inbox', 'tasks', 'settings']
FIXED_DATE = """(() => {
 const NativeDate=Date, fixed=Date.parse('2026-11-03T04:00:00Z');
 // Capture settled synthetic states, not a periodic health-check animation.
 // Initial checks and real timeouts still run; periodic behavior has UI tests.
 let visualIntervalId=1000000000;
 window.setInterval=()=>++visualIntervalId;
 window.Date=class extends NativeDate {
  constructor(...args){super(...(args.length?args:[fixed]))}
  static now(){return fixed}
 };
})()"""


def compare_images(expected: Path, actual: Path, diff: Path) -> dict:
    """A changed pixel exceeds the fixed delta in at least one RGB channel."""
    with Image.open(expected) as image:
        left = image.convert('RGB')
    with Image.open(actual) as image:
        right = image.convert('RGB')
    if left.size != right.size:
        canvas = Image.new('RGB', (left.width + right.width, max(left.height, right.height)), 'white')
        canvas.paste(left, (0, 0));canvas.paste(right, (left.width, 0))
        diff.parent.mkdir(parents=True, exist_ok=True);canvas.save(diff)
        return {'passed': False, 'reason': 'size_mismatch', 'expected_size': left.size, 'actual_size': right.size}
    delta = ImageChops.difference(left, right)
    red, green, blue = delta.split()
    largest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    mask = largest.point(lambda value: 255 if value > THRESHOLD['channel_delta'] else 0)
    changed = mask.histogram()[255]
    ratio = changed / (left.width * left.height)
    # Context stays visible in the diff; changed pixels are marked in magenta.
    context = Image.blend(right, Image.new('RGB', right.size, 'white'), 0.65)
    context.paste((220, 0, 140), mask=mask)
    diff.parent.mkdir(parents=True, exist_ok=True)
    context.save(diff)
    return {'passed': ratio <= THRESHOLD['max_changed_ratio'], 'reason': 'pixels',
            'changed_pixels': changed, 'changed_ratio': ratio, 'bounds': mask.getbbox()}


async def environment(page) -> dict:
    fonts = await page.evaluate("""() => {
      const font=getComputedStyle(document.body).fontFamily;
      const canvas=document.createElement('canvas'),context=canvas.getContext('2d');
      context.font='16px '+font;
      return {family:font,latin:context.measureText('Engineering 0123456789').width,
        chinese:context.measureText('技术内容工作区').width};
    }""")
    return {'system': platform.system(), 'browser': page.context.browser.version,
            'dpr': await page.evaluate('devicePixelRatio'), 'fonts': fonts,
            'locale': await page.evaluate('navigator.language'),
            'timezone': await page.evaluate('Intl.DateTimeFormat().resolvedOptions().timeZone')}


async def capture(output: Path, *, mutate=None, only=None) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    scenes = []
    profile = None
    async with async_playwright() as runtime:
        for device, viewport in VIEWPORTS.items():
            async with console(runtime, '#/overview', init_script=FIXED_DATE) as (page, calls):
                await page.set_viewport_size(viewport)
                await page.wait_for_load_state('networkidle')
                await page.evaluate('document.fonts.ready')
                current = await environment(page)
                if profile is not None and profile != current:
                    raise RuntimeError('Environment changed during capture')
                profile = current

                async def snap(name):
                    key = device + '-' + name
                    if only is not None and key not in only:
                        return
                    await page.wait_for_load_state('networkidle')
                    await page.evaluate('document.fonts.ready')
                    await page.locator('#toast.show').wait_for(state='hidden')
                    if mutate:
                        await mutate(page, key)
                    # Real layout is captured. No business areas or text are masked.
                    await page.screenshot(path=str(output / (key + '.png')), animations='disabled', caret='hide')
                    scenes.append({'name': key, 'viewport': viewport, 'file': key + '.png'})

                for route in ROUTES:
                    await page.evaluate('(route)=>__workspaceNavigation.go(route)', route)
                    await snap(route)
                await page.evaluate("__workspaceNavigation.go('content')")
                await page.locator('[data-content-editor-open="content-draft"]').click()
                await snap('editor')
                await page.evaluate('__contentEditorPage.discardForReload()')
                await page.locator('#newContentBtn').click()
                await page.locator('#modalContentTitle').fill('用可复现实验解释检索增强生成')
                await snap('generator')
                await page.locator('#cancelModal').click()
                # Settle real queued preference/session observations before introducing
                # the one intentional business conflict. No UI fields are masked.
                await page.evaluate("async()=>{clearTimeout(window.__syncTimer);await syncQueue;if(workspaceStateMeta.pending&&!await syncState())throw new Error('visual fixture did not synchronize')}")
                await page.evaluate("window.visualOriginal=structuredClone(state);state.contents[0].title='本窗口尚未同步的技术稿';stateSyncConflict=true;setWorkspaceState({phase:'conflict',pending:true})")
                await snap('conflict')
                await page.locator('#workspaceStateBanner [data-state-compare]').click()
                await page.wait_for_function("document.querySelector('[data-review-apply]').disabled===false")
                await page.locator('#workspaceStateReview details>summary').first.click()
                await snap('review')
                await page.locator('[data-review-close]').click()
                await page.evaluate("state=window.visualOriginal;stateSyncConflict=false;serverStateLoaded=false;setWorkspaceState({phase:'load_error',pending:false,error:'暂时无法读取后台工作区，请检查连接后重试'})")
                await snap('load-error')
                assert all(method in {'GET', 'HEAD'} or path in {'/internal/console/state', '/internal/operations/guard'}
                           for method, path, _ in calls)
    return {'format_version': 1, 'environment': profile, 'threshold': THRESHOLD,
            'capture': 'viewport; fixed Date; periodic intervals paused; initial checks and timeouts active; reduced motion; synthetic services; no masks', 'scenes': scenes}


def assess(baseline: Path, actual: Path, manifest: dict) -> dict:
    path = baseline / 'manifest.json'
    if not path.is_file():
        return {'passed': False, 'reason': 'missing_manifest', 'scenes': []}
    expected = json.loads(path.read_text(encoding='utf-8'))
    for field in ['format_version', 'environment', 'threshold', 'scenes']:
        if expected.get(field) != manifest.get(field):
            return {'passed': False, 'reason': field + '_mismatch', 'expected': expected.get(field),
                    'actual': manifest.get(field), 'scenes': []}
    results = []
    for scene in manifest['scenes']:
        source = baseline / scene['file']
        target = actual / scene['file']
        if not source.is_file() or not target.is_file():
            result = {'passed': False, 'reason': 'missing_image'}
        else:
            result = compare_images(source, target, actual / 'diff' / scene['file'])
        results.append({'name': scene['name'], **result})
    return {'passed': bool(results) and all(item['passed'] for item in results), 'reason': 'compared', 'scenes': results}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update-baseline', action='store_true', help='Explicitly replace baseline PNGs and manifest; review the resulting images/diff')
    parser.add_argument('--baseline-dir', type=Path, default=BASELINE)
    parser.add_argument('--output-dir', type=Path, default=OUTPUT)
    args = parser.parse_args()
    baseline, output = args.baseline_dir.resolve(), args.output_dir.resolve()
    if baseline == output or baseline in output.parents or output in baseline.parents:
        parser.error('Baseline and output directories must be separate and non-nested')
    try:
        manifest = asyncio.run(capture(output))
        (output / 'capture.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        if args.update_baseline:
            baseline.mkdir(parents=True, exist_ok=True)
            for scene in manifest['scenes']:
                (baseline / scene['file']).write_bytes((output / scene['file']).read_bytes())
            (baseline / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            result = {'passed': True, 'reason': 'baseline_updated_requires_visual_review', 'scenes': manifest['scenes']}
        else:
            result = assess(baseline, output, manifest)
        (output / 'report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({'passed': result['passed'], 'reason': result['reason'], 'scenes': len(result['scenes']),
                          'report': str(output / 'report.json')}, ensure_ascii=False))
        return 0 if result['passed'] else 1
    except Exception as error:
        output.mkdir(parents=True, exist_ok=True)
        (output / 'report.json').write_text(json.dumps({'passed': False, 'reason': 'capture_error', 'error': str(error)}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('Visual capture failed: ' + str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
