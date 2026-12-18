import asyncio

import pytest

from adapters.douyin.image_note import (
    DOUYIN_IMAGE_NOTE_URL,
    fit_douyin_title,
    prepare_douyin_image_note,
)


class Locator:
    def __init__(self, value='', visible=True):
        self.value = value
        self.visible = visible
        self.clicked = False
        self.files = None

    @property
    def first(self):
        return self

    async def count(self):
        return 1 if self.visible else 0

    async def is_visible(self):
        return self.visible

    async def fill(self, value):
        self.value = value

    async def click(self):
        self.clicked = True

    async def inner_text(self):
        return self.value

    async def set_input_files(self, paths, timeout=None):
        self.files = list(paths)


class Page:
    url = 'https://creator.douyin.com/creator-micro/content/upload'

    def __init__(self):
        self.controls = {}
        self.goto_url = None
        self.keyboard = self
        self.typed = []

    def locator(self, selector):
        if selector == '.mention-suggest-mount-dom':
            return self.controls.setdefault('suggest', Locator(''))
        return self.controls.setdefault(selector, Locator())

    def get_by_text(self, text, exact=True):
        return self.controls.setdefault('text:' + text, type('T', (), {'first': Locator()})())

    async def goto(self, url, **kwargs):
        self.goto_url = url

    async def wait_for_timeout(self, ms):
        pass

    async def insert_text(self, value):
        self.typed.append(value)
        self.controls['suggest'].value = f'#{value}\n1234'

    async def press(self, key):
        pass


def test_fit_douyin_title_caps_at_30():
    assert fit_douyin_title('a' * 45) == 'a' * 30
    assert fit_douyin_title('  短标题  ') == '短标题'


def test_prepare_douyin_image_note_requires_images():
    with pytest.raises(Exception) as error:
        asyncio.run(prepare_douyin_image_note(Page(), title='t', body='b', images=[]))
    assert 'DOUYIN_IMAGE_REQUIRED' in str(error.value)


def test_prepare_douyin_image_note_uploads_and_fills(tmp_path):
    image = tmp_path / 'cover.png'
    image.write_bytes(b'fixture')
    page = Page()
    page.controls["input[accept*='image']"] = Locator()
    page.controls["input[placeholder*='添加作品标题']"] = Locator()
    page.controls['div[contenteditable="true"]'] = Locator()
    result = asyncio.run(prepare_douyin_image_note(
        page, title='x' * 50, body='描述正文', images=[str(image)], topics=('AI',),
    ))
    assert page.controls["input[accept*='image']"].files == [str(image)]
    assert len(page.controls["input[placeholder*='添加作品标题']"].value) == 30
    assert result['published'] is False
    assert result['status'] == 'draft_prepared'
    assert DOUYIN_IMAGE_NOTE_URL in ('https://creator.douyin.com/creator-micro/content/post/image'
                                     '?enter_from=home_draft')
