"""Visibility supported by this browser implementation, not platform API options."""
from collections.abc import Mapping

from .youtube import youtube_options


VISIBILITY_FIELDS = frozenset({'visibility', 'privacy_status', 'privacy_level', 'privacyStatus', 'browser_options'})


def visibility_request(platform: str, content: Mapping) -> dict:
    if not isinstance(content, Mapping):
        raise ValueError('浏览器发布内容必须是对象')
    if VISIBILITY_FIELDS.intersection(content):
        raise ValueError('浏览器不支持这些可见范围参数；YouTube 请在草稿中保存 youtube_options，其他平台请在官方页面核对范围')
    if platform == 'YouTube':
        requested = youtube_options(content)['visibility']
    else:
        if 'youtube_options' in content:
            raise ValueError('当前仅 YouTube 支持指定浏览器可见范围；该平台的指定选项无法执行')
        requested = 'PLATFORM_DEFAULT'
    return {'requested': requested, 'observed': None, 'verified': False, 'scope': 'composer_only'}
