"""Approval catalog for the workspace's own bilingual, text-only website."""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from uuid import NAMESPACE_URL, uuid5

from packages.local_state.media_coordination import media_reference_guard

from .draft_revisions import current_revision_hash


LOCALES = {'zh-CN': 'zh', 'en-US': 'en'}
_SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
_RESERVED_SLUG = re.compile(r'(?:con|prn|aux|nul|com[1-9]|lpt[1-9])')


class SiteReleaseConflict(ValueError):
    pass


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _text(value, limit, name):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError(f'请填写有效的{name}（最多 {limit} 字符）')
    value = value.strip()
    if any(ord(char) < 32 and char not in '\n\r\t' or 0xD800 <= ord(char) <= 0xDFFF or ord(char) in (0xFFFE, 0xFFFF) for char in value):
        raise ValueError(f'{name}包含无法发布的字符')
    return value


def approved_site_versions(state, selections, check_source):
    if not isinstance(selections, dict) or set(selections) != set(LOCALES):
        raise ValueError('需要分别选择一篇中文和英文版本')
    versions = {}
    for locale, choice in selections.items():
        if not isinstance(choice, dict) or set(choice) not in ({'content_id', 'platform'}, {'content_id', 'platform', 'revision_hash', 'title'}):
            raise ValueError('文章版本标识无效')
        content_id = _text(choice['content_id'], 200, '稿件标识')
        platform = _text(choice['platform'], 60, '稿件平台')
        matches = [row for row in state.get('contents', []) if isinstance(row, dict) and row.get('id') == content_id]
        if len(matches) != 1:
            raise ValueError(f'{locale} 稿件已移除或标识不唯一')
        draft = matches[0]
        revision = current_revision_hash(draft)
        approval = draft.get('approval')
        if (not revision or draft.get('status') not in ('ready', 'submitted', 'published') or not isinstance(approval, dict)
                or not approval.get('reviewedAt') or not approval.get('reviewedBy')
                or not all(approval.get(key) is True for key in ('facts_checked', 'style_checked', 'rights_checked', 'media_checked'))
                or not isinstance(approval.get('platforms'), list) or platform not in approval['platforms']
                or approval.get('contentRevisionHash') != draft['editorialRevision']['snapshotHash']):
            raise ValueError(f'{locale} 稿件缺少与当前版本匹配的审核')
        if 'revision_hash' in choice and revision != choice['revision_hash']:
            raise ValueError(f'{locale} 稿件已改版，请重新批准站点收录')
        variants = [v for v in (draft.get('variants') or []) if isinstance(v, dict) and v.get('platform') == platform and v.get('locale') == locale]
        if len(variants) != 1:
            raise ValueError(f'{locale} 须选择唯一且语言标记一致的平台文案')
        variant = variants[0]
        title = _text(variant.get('title'), 512, '文章标题')
        body = _text(variant.get('body'), 20000, '文章正文')
        check_source(draft.get('sourceRecord'), locale)
        versions[locale] = {'content_id': content_id, 'platform': platform, 'revision_hash': revision, 'title': title, 'body': body}
    if all(versions['zh-CN'][key] == versions['en-US'][key] for key in ('title', 'body')):
        raise ValueError('中英文稿须为分别审核的语言版本')
    return versions


def _article_blocks(body):
    blocks, pending = [], []
    in_code = False
    for line in [*body.splitlines(), '']:
        fence = line.strip()
        heading = re.fullmatch(r'(#{2,3})\s+(.+)', line)
        if in_code:
            if fence == '```':
                if any(part.strip() for part in pending):
                    blocks.append({'type': 'pre', 'text': '\n'.join(pending)})
                pending.clear()
                in_code = False
            else:
                pending.append(line)
        elif not line.strip() or heading or re.fullmatch(r'```[A-Za-z0-9_+.-]*', fence):
            if pending:
                blocks.append({'type': 'paragraph', 'text': '\n'.join(pending)})
                pending.clear()
            if heading:
                blocks.append({'type': 'heading' if heading[1] == '##' else 'subheading', 'text': heading[2]})
            else:
                in_code = fence.startswith('```')
        else:
            pending.append(line)
    if any(line.strip() for line in pending):
        blocks.append({'type': 'pre', 'text': '\n'.join(pending)})
    return blocks


def site_page_versions(entry, versions, org_id):
    pages = []
    for locale, tag in LOCALES.items():
        article = versions[locale]
        blocks = _article_blocks(article['body'])
        summary = next((block['text'] for block in blocks if block['type'] == 'paragraph'), article['title'])
        key = f"{org_id}/owned-site/{entry['slug']}/{locale}"
        path = f"/{tag}/articles/{entry['slug']}.html"
        pages.append({'id': str(uuid5(NAMESPACE_URL, f"{key}/{entry['version']}")), 'org_id': org_id,
                      'site_page_id': str(uuid5(NAMESPACE_URL, key)), 'page_key': entry['slug'], 'version_no': entry['version'],
                      'locale': locale, 'url_path': path, 'status': 'published', 'title': article['title'],
                      'summary': ' '.join(summary.split())[:240], 'updated_at': entry['recorded_at'],
                      'author': {'name': entry['author']},
                      'visible_content': {'blocks': blocks}})
    return pages


class OwnedSiteCatalog:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def _write(self):
        with media_reference_guard(self.path.parent), closing(sqlite3.connect(self.path, timeout=15)) as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS owned_site_events (
                slug TEXT NOT NULL, version INTEGER NOT NULL, command_key TEXT UNIQUE NOT NULL,
                actor_id TEXT NOT NULL, request_hash TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(slug, version));
                CREATE TRIGGER IF NOT EXISTS owned_site_no_update BEFORE UPDATE ON owned_site_events
                BEGIN SELECT RAISE(ABORT,'append-only'); END;
                CREATE TRIGGER IF NOT EXISTS owned_site_no_delete BEFORE DELETE ON owned_site_events
                BEGIN SELECT RAISE(ABORT,'append-only'); END;''')
            with db:
                db.execute('BEGIN IMMEDIATE')
                yield db

    @staticmethod
    def _entries(db):
        return [json.loads(payload) for payload, in db.execute('''SELECT payload FROM owned_site_events e
            WHERE NOT EXISTS(SELECT 1 FROM owned_site_events n WHERE n.slug=e.slug AND n.version>e.version)
            ORDER BY slug''')]

    def entries(self):
        if not self.path.exists():
            return []
        with closing(sqlite3.connect(self.path.absolute().as_uri() + '?mode=ro', uri=True, timeout=10)) as db:
            return self._entries(db)

    def update(self, action, slug, command, *, key, actor_id, validate):
        if not isinstance(slug, str) or len(slug) > 80 or not _SLUG.fullmatch(slug) or _RESERVED_SLUG.fullmatch(slug):
            raise ValueError('文章地址须为小写英文字母、数字和连字符')
        if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,128}', key):
            raise ValueError('站点操作缺少有效请求标识')
        fields = {'expected_version', 'note', 'author', 'selections', 'public_text_reviewed'} if action == 'approve' else {'expected_version', 'note'}
        if action not in ('approve', 'withdraw') or set(command) != fields or type(command['expected_version']) is not int:
            raise ValueError('站点审批字段无效')
        digest = sha256(_json([action, slug, command]).encode()).hexdigest()
        with self._write() as db:
            prior = db.execute('SELECT actor_id,request_hash,payload FROM owned_site_events WHERE command_key=?', (key,)).fetchone()
            if prior:
                if prior[:2] != (actor_id, digest):
                    raise SiteReleaseConflict('请求标识已用于另一操作')
                return json.loads(prior[2])
            row = db.execute('SELECT payload FROM owned_site_events WHERE slug=? ORDER BY version DESC LIMIT 1', (slug,)).fetchone()
            previous = json.loads(row[0]) if row else {}
            version = previous.get('version', 0)
            if version != command['expected_version']:
                raise SiteReleaseConflict('站点目录已更新，请刷新后重试')
            if action == 'approve':
                if command['public_text_reviewed'] is not True:
                    raise ValueError('请确认中英文正文均可公开并已检查敏感内容')
                for selection in command['selections'].values() if isinstance(command['selections'], dict) else ():
                    if not isinstance(selection, dict) or set(selection) != {'content_id', 'platform'}:
                        raise ValueError('请从工作台选择站点稿件')
                versions = validate(command['selections'])
                if previous.get('status') != 'approved' and sum(item['status'] == 'approved' for item in self._entries(db)) >= 100:
                    raise ValueError('一个站点包最多收录 100 对文章')
                record = {'author': _text(command['author'], 120, '公开署名'), 'status': 'approved',
                          'selections': {locale: {key: value for key, value in variant.items() if key != 'body'} for locale, variant in versions.items()}}
            else:
                if previous.get('status') != 'approved':
                    raise SiteReleaseConflict('该文章当前未收录')
                record = {**previous, 'status': 'withdrawn'}
            record.update(slug=slug, version=version + 1, recorded_by=actor_id,
                          recorded_at=datetime.now(timezone.utc).isoformat(), note=_text(command['note'], 1000, '审核说明'))
            db.execute('INSERT INTO owned_site_events VALUES(?,?,?,?,?,?)', (slug, record['version'], key, actor_id, digest, _json(record)))
            return record
