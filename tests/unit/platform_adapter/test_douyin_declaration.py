import asyncio

from adapters.douyin.declaration import select_ai_declaration


class Locator:
    def __init__(self, visible=True, value=''):
        self.visible = visible
        self.value = value
        self.clicks = 0

    @property
    def first(self):
        return self

    @property
    def last(self):
        return self

    async def count(self):
        return 1 if self.visible else 0

    async def is_visible(self):
        return self.visible

    async def is_enabled(self):
        return True

    async def click(self):
        self.clicks += 1

    def locator(self, selector):
        return self


class Page:
    def __init__(self, already=False):
        self.already = already
        self.locators = {}
        self.clicked = []

    def locator(self, selector):
        if selector not in self.locators:
            item = Locator()
            self.locators[selector] = item
        return self.locators[selector]

    async def evaluate(self, script):
        return self.already


def test_select_ai_declaration_returns_true_when_already_set():
    page = Page(already=True)
    assert asyncio.run(select_ai_declaration(page)) is True


def test_select_ai_declaration_clicks_trigger_option_and_confirm():
    page = Page(already=False)
    assert asyncio.run(select_ai_declaration(page)) is True
    clicked = [sel for sel, item in page.locators.items() if item.clicks]
    assert len(clicked) >= 2
    modal = page.locators[".semi-modal-content:has-text('对作品内容添加声明')"]
    assert modal.clicks >= 2  # option + confirm
