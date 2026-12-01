"""Pre-registered matched-pair observations of independently published drafts."""

from contextlib import closing, contextmanager
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from statistics import median
from uuid import uuid4

from packages.local_state.media_coordination import media_reference_guard

from .column_performance import metric_report_scope
from .draft_revisions import current_revision_hash
from .performance import COUNTS, PERCENTAGES


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _digest(value):
    return sha256(_canonical(value).encode()).hexdigest()


def _text(value, maximum, label):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise ValueError(f'请填写有效的{label}（最多 {maximum} 字符）')
    return value.strip()


def _bounds(start, through):
    try:
        if any(not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value) for value in (start, through)):
            raise ValueError
        first, last = date.fromisoformat(start), date.fromisoformat(through)
        if not 0 <= (last - first).days < 31:
            raise ValueError
        if last > date.max - timedelta(days=8):
            raise ValueError
        return (datetime.combine(first, time.min, tzinfo=timezone.utc),
                datetime.combine(last + timedelta(days=1), time.min, tzinfo=timezone.utc))
    except (ValueError, OverflowError) as exc:
        raise ValueError('统计区间须为有效的 1–31 个 UTC 日') from exc


def _rows_by_id(state, field):
    result = {}
    rows = state.get(field, [])
    if not isinstance(rows, list):
        raise ValueError('工作区账号或稿件列表无效')
    for row in rows:
        if isinstance(row, dict) and isinstance(row.get('id'), str):
            if row['id'] in result:
                raise ValueError('工作区存在重复标识，请先核对账号和草稿')
            result[row['id']] = row
    return result


def _factor_value(variant, factor):
    value = variant.get(factor, '') if factor == 'title' else variant.get('body', '')
    if not isinstance(value, str) or not value.strip():
        raise ValueError('两个版本都须填写测试字段')
    if factor == 'title':
        return value.strip()
    first, _, rest = value.strip().replace('\r\n', '\n').partition('\n\n')
    if not first.strip() or not rest.strip():
        raise ValueError('开头测试需要首段、空行及相同的后续正文')
    variant['body'] = rest
    thread = variant.get('thread')
    if thread:
        if not isinstance(thread, list) or not isinstance(thread[0], str) or not thread[0].startswith(first):
            raise ValueError('首条 Thread 文本须与正文首段一致')
        variant['thread'] = [thread[0][len(first):], *thread[1:]]
    return first


def _arm(draft, platform, account_id, factor):
    if not draft or (draft.get('matrixAccountId') or draft.get('accountId')) != account_id:
        raise ValueError('每份稿件必须已保存并绑定同一个实验账号')
    if draft.get('status') not in {'draft', 'review', 'ready'} or draft.get('deliveries') or draft.get('platformPostId'):
        raise ValueError('实验只登记还未投递的稿件')
    revision = current_revision_hash(draft)
    if not revision:
        raise ValueError('稿件缺少当前修订，请在工作台重新保存后登记')
    variants = [v for v in (draft.get('variants') or []) if isinstance(v, dict) and v.get('platform') == platform]
    if len(variants) != 1:
        raise ValueError('每份稿件须有唯一的平台文案版本')
    variant = {field: variants[0].get(field) for field in (
        'title', 'body', 'hashtags', 'thread', 'locale', 'video', 'youtube_options', 'visibility', 'privacy_status',
        'privacyStatus', 'privacy_level', 'browser_options')}
    if not isinstance(variant['body'], str) or not variant['body'].strip():
        raise ValueError('两个版本都须有平台正文')
    value = _factor_value(variant, factor)
    if factor == 'title':
        variant.pop('title')
    controls = {'variant': variant, 'assets': [item for item in (draft.get('mediaAssets') or [])
                if isinstance(item, dict) and item.get('platform') in (None, platform)], 'source': draft.get('sourceRecord')}
    return {'content_id': draft['id'], 'title': variants[0].get('title') or draft['id'], 'revision_hash': revision}, value, _digest(controls)


def register_plan(command, state, receipts, *, now):
    fields = {'title', 'hypothesis', 'account_id', 'factor', 'metric', 'source_column', 'report_start', 'report_through', 'pairs'}
    if set(command) != fields:
        raise ValueError('实验登记字段不完整或包含未知值')
    start, _ = _bounds(command['report_start'], command['report_through'])
    if start.date() < now.date():
        raise ValueError('请预登记当前或将来的统计日期')
    account_id = _text(command['account_id'], 200, '实验账号')
    account = _rows_by_id(state, 'accounts').get(account_id)
    platform = account.get('platform') if account else None
    if platform not in ('抖音', '小红书', 'YouTube', 'TikTok', 'X', 'LinkedIn') or account.get('status') == 'demo':
        raise ValueError('请选择已保存的真实平台账号')
    factor, metric = command['factor'], command['metric']
    if factor not in ('title', 'opening') or metric not in COUNTS + PERCENTAGES:
        raise ValueError('请选择标题或开头作为唯一变量，并指定一个指标')
    if factor == 'title' and platform not in ('抖音', '小红书', 'YouTube'):
        raise ValueError('当前平台请选择正文开头实验')
    pairs = command['pairs']
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= 10:
        raise ValueError('每个实验登记 1–10 对稿件')
    drafts = _rows_by_id(state, 'contents')
    attempted = {r['content_id'] for r in receipts}
    seen = set()
    planned_pairs = []
    for pair in pairs:
        if not isinstance(pair, dict) or set(pair) != {'a', 'b'} or any(not isinstance(id_, str) or id_ in seen or id_ in attempted for id_ in pair.values()) or pair['a'] == pair['b']:
            raise ValueError('请为每组选择未发起投递的不同稿件，稿件不得重复使用')
        a, a_value, a_controls = _arm(drafts.get(pair['a']), platform, account_id, factor)
        b, b_value, b_controls = _arm(drafts.get(pair['b']), platform, account_id, factor)
        if a_value == b_value or a_controls != b_controls:
            raise ValueError('每对稿件只能改变选定字段，其他平台文案、素材和来源须一致')
        seen.update(pair.values())
        planned_pairs.append({'a': a, 'b': b})
    _text(command['source_column'], 120, '报表原指标列')
    if len(command['source_column']) > 120:
        raise ValueError('报表原指标列最多 120 字符')
    return {**command, 'title': _text(command['title'], 120, '实验名称'), 'hypothesis': _text(command['hypothesis'], 1000, '假设'),
            'platform': platform,
            'account_id': account_id, 'pairs': planned_pairs, 'created_at': now.isoformat()}


def evaluate_plan(plan, state, receipts, targets, read_observations, *, now):
    start, cutoff = _bounds(plan['report_start'], plan['report_through'])
    observed_until = min(cutoff + timedelta(days=7), now + timedelta(microseconds=1))
    created = datetime.fromisoformat(plan['created_at'])
    account, platform, metric = plan['account_id'], plan['platform'], plan['metric']
    drafts = _rows_by_id(state, 'contents')
    receipts_by_job = {row['job_id']: row for row in receipts if row.get('job_id')}
    eligible = {}
    for target in targets:
        if target['account_id'] != account or target['platform'] != platform:
            continue
        evidence = target['publication_evidence']
        receipt = receipts_by_job.get(evidence.get('job_id'))
        stamp = receipt.get('claimed_at') if receipt else None
        if type(stamp) in (int, float) and max(start, created).timestamp() <= stamp < cutoff.timestamp():
            eligible[target['content_id']] = (target['post_id'], evidence['job_id'])

    scope = ('operator_csv_import', 'date_range', plan['report_start'], plan['report_through'], plan['source_column'])
    latest = {}
    if now >= cutoff:
        for row in read_observations(platform, account, cutoff.isoformat(), observed_until.isoformat()):
            content_id = row['content_id']
            if content_id in eligible and row['post_id'] == eligible[content_id][0] and metric_report_scope(row, metric) == scope:
                latest.setdefault(content_id, row)

    def arm_result(arm):
        content_id = arm['content_id']
        draft = drafts.get(content_id)
        if not draft or current_revision_hash(draft) != arm['revision_hash']:
            return {'status': 'draft_changed'}
        if content_id not in eligible:
            return {'status': 'receipt_missing'}
        observation = latest.get(content_id)
        if observation is None:
            return {'status': 'observation_missing'}
        value = observation['metrics'].get(metric)
        maximum = 100 if metric in PERCENTAGES else 1_000_000_000_000
        if type(value) not in (int, float) or not 0 <= value <= maximum:
            return {'status': 'metric_missing'}
        return {'status': 'observed', 'value': value, 'observation_id': observation['id'],
                'observed_at': observation['observed_at'], 'post_id': observation['post_id'], 'job_id': eligible[content_id][1]}

    results, differences = [], []
    for pair in plan['pairs']:
        a, b = arm_result(pair['a']), arm_result(pair['b'])
        difference = None
        if a['status'] == b['status'] == 'observed':
            difference = b['value'] - a['value']
            differences.append(difference)
        results.append({'a': a, 'b': b, 'difference': difference})
    ready = now >= cutoff and len(differences) == len(plan['pairs'])
    result = {'pairs': results, 'complete_pairs': len(differences), 'ready': ready,
              'median_difference': median(differences) if ready else None}
    return {**result, 'evidence_hash': _digest(result), 'evaluated_at': now.isoformat()}


class ContentExperimentConflict(ValueError):
    pass


class ContentExperimentStore:
    def __init__(self, path, *, clock=None):
        self.path = Path(path)
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    @contextmanager
    def _write(self):
        with media_reference_guard(self.path.parent):
            with closing(sqlite3.connect(self.path, timeout=15)) as db:
                db.executescript('''
                    CREATE TABLE IF NOT EXISTS content_experiment_events (
                        experiment_id TEXT NOT NULL, version INTEGER NOT NULL, event_at TEXT NOT NULL,
                        idempotency_key TEXT NOT NULL UNIQUE, request_hash TEXT NOT NULL,
                        actor_id TEXT NOT NULL, payload TEXT NOT NULL,
                        PRIMARY KEY(experiment_id, version));
                    CREATE TRIGGER IF NOT EXISTS content_experiment_no_update
                    BEFORE UPDATE ON content_experiment_events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
                    CREATE TRIGGER IF NOT EXISTS content_experiment_no_delete
                    BEFORE DELETE ON content_experiment_events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
                ''')
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    yield db

    @staticmethod
    def _key(value):
        if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,128}', value):
            raise ValueError('实验请求标识无效')
        return value

    @staticmethod
    def _replay(db, key, digest, actor_id):
        prior = db.execute('SELECT request_hash,actor_id,payload FROM content_experiment_events WHERE idempotency_key=?', (key,)).fetchone()
        if prior is None:
            return None
        if prior[:2] != (digest, actor_id):
            raise ContentExperimentConflict('同一请求标识已用于其他实验操作')
        return json.loads(prior[2])

    @staticmethod
    def _append(db, record, key, digest, actor_id, stamp):
        db.execute('INSERT INTO content_experiment_events VALUES(?,?,?,?,?,?,?)',
                   (record['id'], record['version'], stamp, key, digest, actor_id, _canonical(record)))
        return record

    def create(self, command, *, key, actor_id, read_inputs):
        key, digest = self._key(key), _digest(['create', command])
        with self._write() as db:
            prior = self._replay(db, key, digest, actor_id)
            if prior is not None:
                return prior
            now = self.clock()
            state, receipts = read_inputs()
            plan = register_plan(command, state, receipts, now=now)
            drafts = {arm['content_id'] for pair in plan['pairs'] for arm in pair.values()}
            for payload, in db.execute('''SELECT payload FROM content_experiment_events e WHERE version=1
                AND NOT EXISTS(SELECT 1 FROM content_experiment_events closed WHERE closed.experiment_id=e.experiment_id AND closed.version=2)'''):
                other = json.loads(payload)
                if any(arm['content_id'] in drafts for pair in other['pairs'] for arm in pair.values()):
                    raise ContentExperimentConflict('其中一份稿件已在进行中的实验里')
            record = {**plan, 'id': uuid4().hex, 'status': 'planned', 'version': 1, 'created_by': actor_id}
            return self._append(db, record, key, digest, actor_id, plan['created_at'])

    def finish(self, identity, action, command, *, key, actor_id, evaluate):
        fields = {'note', 'expected_version', 'evidence_hash'} if action == 'conclude' else {'note', 'expected_version'}
        if action not in ('conclude', 'stop') or set(command) != fields or type(command['expected_version']) is not int:
            raise ValueError('实验结束字段无效')
        key, digest = self._key(key), _digest([identity, action, command])
        note = _text(command['note'], 1000, '结束说明')
        with self._write() as db:
            prior = self._replay(db, key, digest, actor_id)
            if prior is not None:
                return prior
            plan = self._get(db, identity)
            if plan['version'] != command['expected_version'] or plan['status'] != 'planned':
                raise ContentExperimentConflict('实验状态已变化，请刷新后再操作')
            now = self.clock()
            result = evaluate(plan, now) if action == 'conclude' else None
            if result is not None and not result['ready']:
                raise ContentExperimentConflict('统计区间尚未结束，或仍有配对证据待补齐')
            if result is not None and result['evidence_hash'] != command['evidence_hash']:
                raise ContentExperimentConflict('观察记录已更新，请刷新核对后再保存结果')
            record = {**plan, 'version': 2, 'status': 'concluded' if result is not None else 'stopped',
                      'finished_at': now.isoformat(), 'finished_by': actor_id, 'note': note, 'result': result}
            return self._append(db, record, key, digest, actor_id, record['finished_at'])

    @staticmethod
    def _get(db, identity):
        row = db.execute('SELECT payload FROM content_experiment_events WHERE experiment_id=? ORDER BY version DESC LIMIT 1', (identity,)).fetchone()
        if row is None:
            raise LookupError('找不到内容实验')
        return json.loads(row[0])

    def get(self, identity):
        if not self.path.exists():
            raise LookupError('找不到内容实验')
        with closing(sqlite3.connect(self.path.absolute().as_uri() + '?mode=ro', uri=True, timeout=10)) as db:
            return self._get(db, identity)

    def recent(self):
        if not self.path.exists():
            return []
        with closing(sqlite3.connect(self.path.absolute().as_uri() + '?mode=ro', uri=True, timeout=10)) as db:
            return [json.loads(row[0]) for row in db.execute('''SELECT payload FROM content_experiment_events e
                WHERE NOT EXISTS(SELECT 1 FROM content_experiment_events n WHERE n.experiment_id=e.experiment_id AND n.version>e.version)
                ORDER BY event_at DESC,experiment_id DESC LIMIT 100''')]
