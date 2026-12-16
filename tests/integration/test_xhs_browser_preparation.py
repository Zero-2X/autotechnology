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
    async def click(self):
        self.clicked = True


class MissingControl(Control):
    async def count(self):
        return 0


class TopicPage(Page):
    """Page fake exposing the topic button and suggestion popup."""

    def __init__(self, *, with_button=True):
        super().__init__()
        self.with_button = with_button
        self.keyboard = self
        self.inserted = []
        self.clicked = []

    def locator(self, selector):
        if ('topic' in selector or 'mention' in selector or '话题' in selector
                or selector.startswith('text=')):
            return self.controls.get(selector, MissingControl())
        return self.controls.setdefault(selector, TopicControl())

    async def insert_text(self, value):
        self.inserted.append(value)
        suggestion = '.mention-suggest-mount-dom >> text="#' + value + '"'
        self.controls[suggestion] = TopicControl()
        if not self.with_button:
            self.controls.pop('button.contentBtn.topic-btn', None)

    async def press(self, key):
        self.clicked.append(('press', key))


def test_preparation_inserts_hashtags_through_topic_picker(tmp_path):
    page = TopicPage()
    page.controls['button.contentBtn.topic-btn'] = TopicControl()
    (tmp_path / 'test.png').write_bytes(b'fixture')
    item = ImageNote('account-1', 'title', 'body', (tmp_path / 'test.png',), ('#OpenAI', '#Skydive'))
    asyncio.run(XiaohongshuDraftPreparer().prepare(
        page=page, note=item, bound_account_key='account-1'))
    # hashtags are selected as topic chips, never appended to the body text
    assert page.inserted == ['OpenAI', 'Skydive']
    body_control = (page.controls.get('.ql-editor')
                    or page.controls.get('div[contenteditable="true"]'))
    assert body_control.value == 'body'
    assert '#OpenAI' not in body_control.value


def test_preparation_reports_missing_topic_control(tmp_path):
    page = TopicPage(with_button=False)
    (tmp_path / 'test.png').write_bytes(b'fixture')
    item = ImageNote('account-1', 'title', 'body', (tmp_path / 'test.png',), ('#OpenAI',))
    with pytest.raises(BrowserPreparationError, match='TOPIC_CONTROL_AMBIGUOUS'):
        asyncio.run(XiaohongshuDraftPreparer().prepare(
            page=page, note=item, bound_account_key='account-1'))
