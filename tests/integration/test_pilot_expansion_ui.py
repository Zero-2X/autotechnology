import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ASSET = Path(__file__).resolve().parents[2] / 'apps/web-console/src/assets/pilot-expansion.js'


def test_pilot_expansion_panel_blocks_approval_and_keeps_history_on_mobile():
    origin = 'http://127.0.0.1:18766'
    evidence = [{'week': number, 'planned': 0, 'verified': [], 'reported': []} for number in range(1, 5)]
    assessment = {'recommendation': 'hold', 'plan': None, 'stage': None, 'fingerprint': 'a' * 64,
                  'weekly_reviews': [None] * 4, 'evidence': evidence, 'blocking': ['缺少四份每周运营复核'],
                  'summary': {key: 0 for key in ('verified', 'planned', 'translation_passed', 'translation_checked',
                                                  'support_errors', 'support_checked')}}
    calls, decisions = [], []
    html = '''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><script src="/pilot-expansion.js"></script></head>
    <body><main></main><script>
    window.__workflowRuntimeConfig = {authenticationRequired: true};
    window.__consoleCan = (permission) => permission === 'approval:review';
    window.mountPilotExpansion(document.querySelector('main'), {id:'fixture',status:'completed'},
      async (path,options) => (await (await fetch(path, options)).json()).data);
    </script></body></html>'''

    def handle(route):
        url = route.request.url
        if url.endswith('pilot-expansion.js'):
            route.fulfill(body=ASSET.read_text(encoding='utf-8'), content_type='application/javascript')
        elif url.endswith('/decisions'):
            data = json.loads(route.request.post_data)
            calls.append(data)
            decisions.append({'actor_id': 'fixture-reviewer', 'created_at': '2026-11-10T00:00:00Z',
                              'payload': {'command': data, 'assessment': assessment}})
            route.fulfill(json={'data': {'ok': True}})
        elif url.endswith('/expansion'):
            route.fulfill(json={'data': {'assessment': assessment, 'decisions': decisions}})
        else:
            route.fulfill(body=html, content_type='text/html')

    with sync_playwright() as playwright, playwright.chromium.launch() as browser:
        page = browser.new_page(viewport={'width': 390, 'height': 844})
        page.route('**/*', handle)
        page.goto(origin)
        page.get_by_text('分阶段扩张评审', exact=True).click()
        expect(page.get_by_text('缺少四份每周运营复核')).to_be_visible()
        expect(page.locator('option[value=go]')).to_have_attribute('disabled', '')
        expect(page.get_by_role('heading', name='预先登记扩张阈值')).to_be_hidden()
        page.get_by_label('原因').fill('缺少运营记录')
        page.get_by_label('改进任务与下一步').fill('补齐四周周报')
        page.get_by_role('button', name='保存评审结论').click()
        expect(page.get_by_role('status')).to_have_text('已保存。')
        assert len(calls) == 1 and calls[0]['expected_fingerprint'] == assessment['fingerprint']
        page.locator('[data-history] summary').first.click()
        expect(page.get_by_text('后续 · 补齐四周周报')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
