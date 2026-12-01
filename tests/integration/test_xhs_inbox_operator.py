import asyncio

from adapters.xiaohongshu.inbox import InboxAutomationError, XiaohongshuInboxOperator


class Locator:
    def __init__(self, *, count=0, text="", value="", children=None, clicked=False):
        self._count = count
        self._text = text
        self._value = value
        self.children = children or {}
        self.clicked = clicked

    async def count(self): return self._count
    async def is_visible(self): return True
    async def inner_text(self): return self._text
    async def get_attribute(self, name): return "msg-1" if name == "data-id" else None
    async def fill(self, value): self._value = value
    async def input_value(self): return self._value
    async def click(self): self.clicked = True
    def locator(self, selector):
        if ',' in selector:
            matches={id(child):child for part in selector.split(',') if (child:=self.children.get(part.removesuffix(':visible'))) and child._count}
            return next(iter(matches.values())) if len(matches)==1 else Locator(count=sum(child._count for child in matches.values()))
        return self.children.get(selector, Locator())
    def nth(self, _): return self


class Page:
    url = "https://creator.xiaohongshu.com/interaction"
    def __init__(self):
        self.reply_input = Locator(count=1)
        self.send_button = Locator(count=1)
        self.row = Locator(count=1, text="读者：请问怎么开始？", children={
            'textarea[placeholder*="回复"]': self.reply_input,
            'button:has-text("发送")': self.send_button,
        })
    def locator(self, selector):
        if selector == '.message-item': return Locator(count=1, text="读者：请问怎么开始？", children=self.row.children)
        if selector == '[data-id="msg-1"]': return self.row
        return Locator()


def test_scan_and_prepare_reply_without_sending():
    page = Page(); operator = XiaohongshuInboxOperator()
    scanned = asyncio.run(operator.scan(page=page))
    assert scanned["status"] == "inbox_scanned"
    assert scanned["messages"][0]["external_id"] == "msg-1"
    result = asyncio.run(operator.reply(page=page, external_id="msg-1", text="感谢提问", send=False))
    assert result["status"] == "reply_ready"
    assert result["sent"] is False


def test_reply_requires_explicit_unique_button():
    page = Page(); page.send_button._count = 0
    with __import__('pytest').raises(InboxAutomationError, match="REPLY_SEND_BUTTON_NOT_UNIQUE"):
        asyncio.run(XiaohongshuInboxOperator().reply(page=page, external_id="msg-1", text="回复", send=True, risk="low"))


def test_low_risk_send_clicks_once_and_requires_requery(monkeypatch):
    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr("adapters.xiaohongshu.inbox.asyncio.sleep", no_sleep)
    page = Page()
    result = asyncio.run(XiaohongshuInboxOperator().reply(
        page=page, external_id="msg-1", text="感谢提问", send=True, risk="low",before_send=lambda:None,
    ))
    assert page.send_button.clicked is True
    assert result["status"] == "reply_submitted"
    assert result["sent"] is False
    assert result["requires_requery"] is True


def test_send_requires_low_risk_and_does_not_click_for_high_risk():
    page = Page()
    with __import__('pytest').raises(InboxAutomationError, match="LOW_RISK_REQUIRED_FOR_SEND"):
        asyncio.run(XiaohongshuInboxOperator().reply(
            page=page, external_id="msg-1", text="转人工处理", send=True, risk="high",
        ))
    assert page.send_button.clicked is False


def test_scan_does_not_invent_unstable_message_ids():
    class NoIdLocator(Locator):
        async def get_attribute(self, name):
            return None

    class NoIdPage(Page):
        def locator(self, selector):
            if selector == '.message-item':
                return NoIdLocator(count=1, text="读者：请问怎么开始？")
            return super().locator(selector)

    scanned = asyncio.run(XiaohongshuInboxOperator().scan(page=NoIdPage()))
    assert scanned["messages"][0]["external_id"] is None


@__import__('pytest').mark.parametrize('scenario',['unique','editable','two_inputs','two_buttons','global_input','global_button','disabled','missing_gate','redirect'])
def test_real_dom_scoping_unique_controls_readback_and_authorization(scenario):
    from playwright.async_api import async_playwright
    import pytest
    async def exercise():
        async with async_playwright() as runtime:
            browser=await runtime.chromium.launch(headless=True);page=await browser.new_page();requests=[]
            input_html='<textarea role="textbox" placeholder="回复"></textarea>'
            if scenario=='editable':input_html='<div contenteditable="true" role="textbox"></div>'
            button='<button onclick="window.__clicks++" '+('disabled' if scenario=='disabled' else '')+'>发送</button>'
            row_input='' if scenario=='global_input' else input_html
            row_button='' if scenario=='global_button' else button
            extra_input='<div contenteditable="true" role="textbox"></div>' if scenario=='two_inputs' else ''
            extra_button='<button>回复</button>' if scenario=='two_buttons' else ''
            html='<meta charset="utf-8"><script>window.__clicks=0</script><div class="message-item" data-id="msg-1">Original question'+row_input+extra_input+row_button+extra_button+'</div>'
            if scenario=='global_input':html+=input_html
            if scenario=='global_button':html+=button
            if scenario=='redirect':html+='<script>document.querySelector("textarea").oninput=()=>history.pushState({},"","/login")</script>'
            async def route(request):requests.append(request.request.url);await request.fulfill(body=html,content_type='text/html')
            await page.route('**/*',route)
            try:
                await page.goto('https://creator.xiaohongshu.com/interaction')
                async def gate():await page.evaluate('window.__gate=true')
                operation=XiaohongshuInboxOperator().reply(page=page,external_id='msg-1',text='Synthetic reply',send=True,risk='low',before_send=None if scenario=='missing_gate' else gate)
                if scenario in {'unique','editable'}:
                    result=await operation
                    assert result['requires_requery'] and not result['sent']
                    assert await page.evaluate('window.__clicks')==1 and await page.evaluate('window.__gate') is True
                else:
                    with pytest.raises(InboxAutomationError):await operation
                    assert await page.evaluate('window.__clicks')==0
                assert all(url.startswith('https://creator.xiaohongshu.com/') for url in requests)
            finally:await browser.close()
    asyncio.run(exercise())
