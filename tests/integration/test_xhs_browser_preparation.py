import asyncio

import pytest

from adapters.xiaohongshu.browser import BrowserPreparationError, ImageNote, PublishSubmissionUnknown, XiaohongshuDraftPreparer


class Control:
    def __init__(self):
        self.value = ''
        self.files = []
    async def count(self): return 1
    async def wait_for(self, **kwargs): pass
    async def fill(self, value): self.value = value
    async def input_value(self): return self.value
    async def inner_text(self): return self.value
    async def set_input_files(self, paths): self.files = paths


class Page:
    url = 'https://creator.xiaohongshu.com/publish/publish'
    def __init__(self): self.controls = {}
    def locator(self, selector):
        return self.controls.setdefault(selector, Control())


class PublishButton:
    async def count(self): return 1
    async def is_visible(self): return True
    async def is_enabled(self): return True
    async def inner_text(self): return '发布'
    async def click(self): self.clicked = True


class PublishPage:
    url = 'https://creator.xiaohongshu.com/publish/publish'
    def __init__(self): self.button = PublishButton()
    def locator(self, selector):
        return self.button if selector.startswith('button:') else Control()


def note(tmp_path):
    image = tmp_path / 'test.png'
    image.write_bytes(b'fixture')
    return ImageNote('account-1', 'title', 'body', (image,))


def test_preparation_never_claims_published(tmp_path):
    page = Page()
    result = asyncio.run(XiaohongshuDraftPreparer().prepare(
        page=page, note=note(tmp_path), bound_account_key='account-1'))
    assert result['status'] == 'awaiting_operator_review'
    assert result['published'] is False and result['platform_post_id'] is None
    assert page.controls['input[placeholder*="标题"]'].value == 'title'
    assert len(page.controls['input[type="file"]'].files) == 1


@pytest.mark.parametrize('url', ['https://creator.xiaohongshu.com/login',
    'https://creator.xiaohongshu.com.evil.example/publish',
    'http://creator.xiaohongshu.com/publish', 'https://creator.xiaohongshu.com/'])
def test_invalid_context_never_uploads(tmp_path, url):
    page = Page()
    page.url = url
    with pytest.raises(BrowserPreparationError):
        asyncio.run(XiaohongshuDraftPreparer().prepare(
            page=page, note=note(tmp_path), bound_account_key='account-1'))
    assert page.controls == {}


def test_wrong_account_never_uploads(tmp_path):
    page = Page()
    with pytest.raises(BrowserPreparationError, match='ACCOUNT_BINDING'):
        asyncio.run(XiaohongshuDraftPreparer().prepare(
            page=page, note=note(tmp_path), bound_account_key='account-2'))
    assert page.controls == {}


def test_fingerprint_tracks_image_bytes(tmp_path):
    item = note(tmp_path)
    before = item.fingerprint()
    item.images[0].write_bytes(b'changed')
    assert before != item.fingerprint()


def test_publish_submission_is_explicit_and_not_marked_published():
    page = PublishPage()
    result = asyncio.run(XiaohongshuDraftPreparer().submit_publish(page=page))
    assert result == {
        'status': 'submitted_unknown', 'platform_post_id': None,
        'published': False, 'requires_requery': True, 'success_signal': False,
    }
    assert getattr(page.button, 'clicked', False) is True


def test_publish_submission_rejects_nonexact_action():
    page = PublishPage()
    async def wrong_label(): return '定时发布'
    page.button.inner_text = wrong_label
    with pytest.raises(BrowserPreparationError, match='PUBLISH_BUTTON_AMBIGUOUS'):
        asyncio.run(XiaohongshuDraftPreparer().submit_publish(page=page))
    assert not getattr(page.button, 'clicked', False)


def test_publish_click_error_is_result_unknown():
    page = PublishPage()
    async def click_error():
        raise RuntimeError('page closed after click')
    page.button.click = click_error
    with pytest.raises(PublishSubmissionUnknown, match='PUBLISH_CLICK_OUTCOME_UNKNOWN'):
        asyncio.run(XiaohongshuDraftPreparer().submit_publish(page=page))


class TopicControl(Control):
    def __init__(self, text=''):
        super().__init__()
        self.value = text

    async def click(self):
        self.clicked = True

    async def inner_text(self):
        return self.value


class MissingControl(Control):
    async def count(self):
        return 0


class InputControl(Control):
    def __init__(self, page):
        super().__init__()
        self.page = page

    async def fill(self, value):
        self.value = value
        self.page.filled.append(value)
        self.page.current = value


class TopicList:
    """Locator whose count/nth expose a list of suggestion labels."""

    def __init__(self, labels):
        self.labels = labels
        self.clicked = []

    async def count(self):
        return len(self.labels)

    async def inner_text(self):
        return self.labels[0] if len(self.labels) == 1 else "\n".join(self.labels)

    async def click(self):
        self.clicked.append(self.labels[0] if self.labels else "")

    def nth(self, index):
        outer = self

        class Item(TopicControl):
            async def click(self_item):
                outer.clicked.append(self_item.value)

        return Item(self.labels[index])


class SuggestionRoot:
    def __init__(self, labels, controls=None):
        self.list = TopicList(labels)
        self.controls = controls or {}

    async def count(self):
        return 1

    async def is_visible(self):
        return True

    def locator(self, selector):
        if selector.startswith('input['):
            return self.controls.get(selector, MissingControl())
        return self.list


class TopicPage(Page):
    """Page fake exposing the topic button and Xiaohongshu suggestion popup."""

    def __init__(self, *, suggestions=None, with_button=True, with_search_input=False):
        super().__init__()
        self.with_button = with_button
        self.with_search_input = with_search_input
        self.keyboard = self
        self.inserted = []
        self.filled = []
        self.pressed = []
        self.suggestions = suggestions or {
            'OpenAI': ['#OpenAI\n12.3万浏览', '#OpenAI开发者'],
            'Skydive': ['#Skydive\n2.1万浏览'],
        }
        self.current = None

    def locator(self, selector):
        if selector.startswith('input[') and ('搜索' in selector or '话题' in selector
                or 'topic' in selector or 'search' in selector):
            if not self.with_search_input:
                return MissingControl()
            return self.controls.setdefault(selector, InputControl(self))
        if ' >> ' in selector and 'text=' in selector:
            wanted = selector.split('text=', 1)[1].strip().strip('"').strip("'")
            labels = self.suggestions.get(self.current, [])
            for label in labels:
                if label.startswith(wanted) or wanted in label:
                    return TopicControl(label)
            return MissingControl()
        if 'mention-suggest' in selector or 'topic-suggest' in selector:
            return SuggestionRoot(self.suggestions.get(self.current, []), self.controls)
        if (selector.startswith('text=') or 'btn' in selector or '话题' in selector
                or 'topic' in selector):
            return self.controls.get(selector, MissingControl())
        return self.controls.setdefault(selector, TopicControl())

    async def insert_text(self, value):
        self.inserted.append(value)
        self.current = value

    async def fill(self, value):
        self.filled.append(value)
        self.current = value

    async def press(self, key):
        self.pressed.append(key)


def test_preparation_inserts_real_platform_topics_only(tmp_path):
    page = TopicPage()
    page.controls['button.contentBtn.topic-btn'] = TopicControl()
    (tmp_path / 'test.png').write_bytes(b'fixture')
    item = ImageNote('account-1', 'title', 'body', (tmp_path / 'test.png',), ('OpenAI', 'Skydive', '不存在的词'))
    result = asyncio.run(XiaohongshuDraftPreparer().prepare(
        page=page, note=item, bound_account_key='account-1'))
    assert page.inserted == ['OpenAI', 'Skydive', '不存在的词']
    # Selected labels come from the suggestion list, not invented strings.
    assert result['topics'] == ['OpenAI', 'Skydive']
    body_control = (page.controls.get('.ql-editor')
                    or page.controls.get('div[contenteditable="true"]'))
    assert body_control.value == 'body'
    assert '#OpenAI' not in body_control.value


def test_preparation_skips_a_seed_without_a_suggestion(tmp_path):
    page = TopicPage(suggestions={'OpenAI': []})
    page.controls['button.contentBtn.topic-btn'] = TopicControl()
    (tmp_path / 'test.png').write_bytes(b'fixture')
    item = ImageNote('account-1', 'title', 'body', (tmp_path / 'test.png',), ('OpenAI',))
    result = asyncio.run(XiaohongshuDraftPreparer().prepare(
        page=page, note=item, bound_account_key='account-1'))
    assert result['topics'] == []
    assert 'Escape' in page.pressed
    # Typed seed text must be cleaned up so body is not corrupted.
    body_control = (page.controls.get('.ql-editor')
                    or page.controls.get('div[contenteditable="true"]'))
    assert '#OpenAI' not in body_control.value


def test_preparation_reports_missing_topic_control(tmp_path):
    page = TopicPage(with_button=False)
    (tmp_path / 'test.png').write_bytes(b'fixture')
    item = ImageNote('account-1', 'title', 'body', (tmp_path / 'test.png',), ('OpenAI',))
    with pytest.raises(BrowserPreparationError, match='TOPIC_CONTROL_AMBIGUOUS'):
        asyncio.run(XiaohongshuDraftPreparer().prepare(
            page=page, note=item, bound_account_key='account-1'))


def test_preparation_types_into_picker_search_input_when_present(tmp_path):
    page = TopicPage(with_search_input=True)
    page.controls['button.contentBtn.topic-btn'] = TopicControl()
    (tmp_path / 'test.png').write_bytes(b'fixture')
    item = ImageNote('account-1', 'title', 'body', (tmp_path / 'test.png',), ('OpenAI',))
    result = asyncio.run(XiaohongshuDraftPreparer().prepare(
        page=page, note=item, bound_account_key='account-1'))
    assert page.filled == ['OpenAI']
    assert page.inserted == []  # body was not typed into
    assert result['topics'] == ['OpenAI']


def test_preparation_picks_platform_topic_chips_without_picker(tmp_path):
    page = TopicPage(with_button=False)
    clicked = []
    page._chips = ['#AI智能体', '#AI绘画', '#如何用AI手搓APP']

    async def evaluate(_script):
        return page._chips

    page.evaluate = evaluate
    original = page.locator

    def locator(selector):
        for chip_markup in page._chips:
            if f'text="{chip_markup}"' in selector:
                class Chip(TopicControl):
                    async def click(self_item):
                        clicked.append(self_item.value)
                return Chip(chip_markup)
        return original(selector)

    page.locator = locator
    (tmp_path / 'test.png').write_bytes(b'fixture')
    item = ImageNote('account-1', 'title', 'body', (tmp_path / 'test.png',), ('AI Agent', 'AI'))
    result = asyncio.run(XiaohongshuDraftPreparer().prepare(
        page=page, note=item, bound_account_key='account-1'))
    # Page chips are clicked directly; no picker button needed.
    assert clicked
    assert result['topics']
    assert result['topics']
    assert all(not topic.startswith('#') for topic in result['topics'])
    assert set(result['topics']) <= {'AI智能体', 'AI绘画', '如何用AI手搓APP'}


def test_topic_seed_longer_than_30_chars_is_truncated(tmp_path):
    page = TopicPage(suggestions={'x' * 30: []})
    page.controls['button.contentBtn.topic-btn'] = TopicControl()
    (tmp_path / 'test.png').write_bytes(b'fixture')
    long_seed = 'x' * 45
    item = ImageNote('account-1', 'title', 'body', (tmp_path / 'test.png',), (long_seed,))
    asyncio.run(XiaohongshuDraftPreparer().prepare(
        page=page, note=item, bound_account_key='account-1'))
    assert page.inserted == ['x' * 30]
    assert all(len(seed) <= 30 for seed in page.inserted)


def test_preparation_collapses_blank_lines_in_body(tmp_path):
    page = Page()
    (tmp_path / 'test.png').write_bytes(b'fixture')
    item = ImageNote('account-1', 'title', 'para one\n\npara two\n\n\npara three', (tmp_path / 'test.png',))
    asyncio.run(XiaohongshuDraftPreparer().prepare(
        page=page, note=item, bound_account_key='account-1'))
    body_control = (page.controls.get('.ql-editor')
                    or page.controls.get('div[contenteditable="true"]'))
    assert '\n\n' not in body_control.value
    assert body_control.value == 'para one\npara two\npara three'
