"""Package approved article projections using the existing SITE-002 renderer."""

from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .site_render import SiteRenderService


_COPY = {
    'zh-CN': ('zh', '技术知识站', 'AI 工程与应用实践', '查看英文版', '查看文章', '订阅更新', '暂无已发布文章。'),
    'en-US': ('en', 'Engineering Notes', 'Practical notes on AI systems and applications', '简体中文', 'Read articles', 'Subscribe', 'No articles have been published yet.'),
}
_ATOM = '{http://www.w3.org/2005/Atom}'
_SITEMAP = '{http://www.sitemaps.org/schemas/sitemap/0.9}'


def _feeds(locale, origin):
    tag, title, *_ = _COPY[locale]
    return ''.join(f'<link rel="alternate" type="application/{kind}+xml" title="{escape(title)} {kind.upper()}" href="{escape(origin)}/{tag}/{kind}.xml">'
                   for kind in ('rss', 'atom'))


def _header(locale, alternate):
    tag, title, _, switch, _, subscription, _ = _COPY[locale]
    alternate_locale = 'en-US' if locale == 'zh-CN' else 'zh-CN'
    return (f'<header class="site-header"><a class="brand" href="/{tag}/">{escape(title)}</a>'
            f'<nav aria-label="{escape(subscription)}"><a href="{escape(alternate)}" hreflang="{alternate_locale}" lang="{alternate_locale}">{escape(switch)}</a>'
            f'<a href="/{tag}/rss.xml">RSS</a><a href="/{tag}/atom.xml">Atom</a></nav></header>')


def _index(locale, articles, origin):
    tag, title, intro, _, reading, _, empty = _COPY[locale]
    alternate = '/en/' if locale == 'zh-CN' else '/zh/'
    canonical = f'{origin}/{tag}/'
    rows = ''.join(f'<li><a href="{escape(row["url_path"])}">{escape(row["title"])}</a><p>{escape(row["summary"])}</p></li>' for row in articles)
    return (f'<!doctype html>\n<html lang="{locale}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{escape(title)}</title><meta name="description" content="{escape(intro)}"><link rel="canonical" href="{escape(canonical)}">'
            f'<link rel="alternate" hreflang="zh-CN" href="{escape(origin)}/zh/"><link rel="alternate" hreflang="en-US" href="{escape(origin)}/en/">'
            f'<link rel="alternate" hreflang="x-default" href="{escape(origin)}/">{_feeds(locale, origin)}'
            '<link rel="stylesheet" href="/site.css"></head><body>' + _header(locale, alternate) +
            f'<main><section class="hero"><h1>{escape(title)}</h1><p>{escape(intro)}</p></section><section aria-label="{escape(reading)}">'
            + (f'<ul class="articles">{rows}</ul>' if rows else f'<p>{escape(empty)}</p>') + '</section></main></body></html>\n')


def _localized_feed(text, kind, *, origin, locale):
    root = ET.fromstring(text)
    tag = _COPY[locale][0]
    url = f'{origin}/{tag}/{kind}.xml'
    if kind == 'atom':
        root.set('{http://www.w3.org/XML/1998/namespace}lang', locale)
        root.find(_ATOM + 'id').text = url
        root.find(_ATOM + 'link').set('href', f'{origin}/{tag}/')
        ET.SubElement(root, _ATOM + 'link', rel='self', href=url)
    else:
        channel = root.find('channel')
        channel.find('link').text = f'{origin}/{tag}/'
        ET.SubElement(channel, 'language').text = locale
        ET.SubElement(channel, _ATOM + 'link', rel='self', href=url, type='application/rss+xml')
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def build_owned_site(pages, *, origin, org_id):
    if not isinstance(origin, str) or len(origin) > 512:
        raise ValueError('请填写站点域名')
    target = urlsplit(origin.strip())
    host = target.hostname or ''
    loopback = host in ('localhost', '127.0.0.1', '::1')
    if (target.scheme not in ('http', 'https') or (target.scheme == 'http' and not loopback)
            or (not loopback and not re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?', host))):
        raise ValueError('请输入 HTTPS 站点地址。本机预览可使用 HTTP 回环地址')
    service = SiteRenderService()
    result = service.render_site(page_versions=pages, base_origin=origin, org_id=org_id, site_title='Engineering Notes')
    origin = result['base_origin']
    artifacts = {name: result['artifacts'][name] for name in ('sitemap.xml', 'rss.xml', 'atom.xml', 'robots.txt')}
    sitemap = ET.fromstring(artifacts['sitemap.xml'])
    for tag in ('zh', 'en'):
        node = ET.SubElement(sitemap, _SITEMAP + 'url')
        ET.SubElement(node, _SITEMAP + 'loc').text = f'{origin}/{tag}/'
    artifacts['sitemap.xml'] = ET.tostring(sitemap, encoding='utf-8', xml_declaration=True)
    groups = {}
    for page in pages:
        groups.setdefault(page['page_key'], {})[page['locale']] = page
    for pair in groups.values():
        for locale, page in pair.items():
            other = pair['en-US' if locale == 'zh-CN' else 'zh-CN']
            html = service.render_page(page_version=page, locale_variants=[other], org_id=org_id,
                                       base_origin=origin, default_locale='zh-CN')['html']
            html = html.replace('</head>', _feeds(locale, origin) + '<link rel="stylesheet" href="/site.css"></head>', 1)
            html = html.replace('<body>\n', '<body>\n' + _header(locale, other['url_path']), 1)
            html = html.replace(f'<p class="summary">{escape(page["summary"])}</p>\n', '', 1)
            if locale == 'zh-CN':
                html = html.replace('<p class="author">By ', '<p class="author">作者 ', 1)
            artifacts[page['url_path'].lstrip('/')] = html
    for locale, (tag, title, intro, *_) in _COPY.items():
        articles = sorted((row for row in pages if row['locale'] == locale), key=lambda row: (row['updated_at'], row['url_path']), reverse=True)
        feeds = service.render_site(page_versions=articles, base_origin=origin, org_id=org_id, site_title=title, site_description=intro)
        for kind in ('rss', 'atom'):
            name = kind + '.xml'
            artifacts[f'{tag}/{name}'] = _localized_feed(feeds['artifacts'][name], kind, origin=origin, locale=locale)
        artifacts[f'{tag}/index.html'] = _index(locale, articles, origin)
        if locale == 'zh-CN':
            artifacts['index.html'] = artifacts[f'{tag}/index.html']
    artifacts['site.css'] = (Path(__file__).resolve().parents[1] / 'src' / 'site.css').read_bytes()
    encoded = {path: text.encode('utf-8') if isinstance(text, str) else text for path, text in artifacts.items()}
    encoded['manifest.json'] = (json.dumps({'origin': origin, 'article_count': len(pages),
        'sha256': {path: sha256(data).hexdigest() for path, data in sorted(encoded.items())}}, indent=2) + '\n').encode('utf-8')
    archive = BytesIO()
    with ZipFile(archive, 'w') as output:
        for path, data in sorted(encoded.items()):
            output.writestr(ZipInfo(path), data, compress_type=ZIP_DEFLATED)
    return archive.getvalue()
