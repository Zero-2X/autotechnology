import asyncio

from adapters.douyin.topics import add_douyin_topics


class Locator:
    def __init__(self, text='', page=None):
        self.text = text
        self.clicks = 0
        self.page = page

    def get_by_text(self, text, exact=True):
        if self.text and text not in self.text:
            return Locator('', self.page)
        return self.page.candidates.setdefault(text, Locator(text, self.page))

    @property
    def first(self):
        return self

    @property
    def last(self):
        return self

    async def count(self):
        return 1 if self.text or self.page and self.page.candidates.get(self.text) is self else 0

    async def click(self):
        self.clicks += 1

    async def inner_text(self):
        return self.text


class Keyboard:
    def __init__(self):
        self.keys = []
        self.typed = []

    async def insert_text(self, value):
        self.typed.append(value)

    async def press(self, key):
        self.keys.append(key)


class Page:
    def __init__(self, suggestions):
        self.suggestions = suggestions
        self.trigger = Locator('#添加话题')
        self.root = Locator(suggestions, self)
        self.candidates = {}
        self.keyboard = Keyboard()

    def get_by_text(self, text, exact=True):
        if text == '#添加话题':
            return self.trigger
        return self.candidates.setdefault(text, Locator(text, self))

    def locator(self, selector):
        if selector == '.mention-suggest-mount-dom':
            return self.root
        return Locator('', self)


def test_add_douyin_topics_clicks_exact_suggestion_and_prefixes_hash(monkeypatch):
    page = Page('#AI大模型 1234\n#人工智能 99\n#AI 12')
    result = asyncio.run(add_douyin_topics(page, ['AI大模型', '#人工智能', '不存在的话题']))
    assert result == ['#AI大模型', '#人工智能']
    assert page.candidates['AI大模型'].clicks == 1
    assert page.candidates['人工智能'].clicks == 1
    assert '不存在的话题' not in page.candidates
    assert 'Escape' in page.keyboard.keys
    assert 'Control+z' in page.keyboard.keys


def test_add_douyin_topics_skips_duplicates_and_empty():
    page = Page('#AI大模型 1234')
    result = asyncio.run(add_douyin_topics(page, ['AI大模型', 'ai大模型', '', '#']))
    assert result == ['#AI大模型']
    assert len(page.keyboard.typed) == 1
