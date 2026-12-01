"""Local draft expenses and measurements from durable generation tasks."""

from contextlib import closing, contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from packages.local_state.media_coordination import media_reference_guard


_meter = ContextVar('studio_generation_meter', default=None)
_categories = {'model', 'image', 'video', 'labor', 'other'}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _note(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 500:
        raise ValueError('请填写 1–500 字的来源说明或撤销理由')
    return value.strip()


def _token_count(value):
    return value if type(value) is int and 0 <= value <= 1_000_000_000 else None


class ContentCostStore:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def _write(self):
        with media_reference_guard(self.path.parent):
            with closing(sqlite3.connect(self.path, timeout=15)) as db:
                db.row_factory = sqlite3.Row
                db.executescript('''
                    CREATE TABLE IF NOT EXISTS cost_entries (
                        id TEXT PRIMARY KEY, content_id TEXT NOT NULL, category TEXT NOT NULL,
                        currency TEXT, amount_minor INTEGER, labor_minutes INTEGER,
                        note TEXT NOT NULL, actor_id TEXT NOT NULL, created_at TEXT NOT NULL,
                        voided_at TEXT, voided_by TEXT, void_reason TEXT);
                    CREATE INDEX IF NOT EXISTS cost_entries_content ON cost_entries(content_id, created_at);
                    CREATE TABLE IF NOT EXISTS model_attempts (
                        id TEXT PRIMARY KEY, job_id TEXT NOT NULL, batch INTEGER NOT NULL,
                        purpose TEXT NOT NULL, status TEXT NOT NULL, started_at TEXT NOT NULL,
                        input_tokens INTEGER, output_tokens INTEGER);
                    CREATE INDEX IF NOT EXISTS model_attempts_job ON model_attempts(job_id);
                ''')
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    yield db

    def add(self, content_id, command, *, actor_id):
        if set(command) != {'id', 'category', 'currency', 'amount_minor', 'labor_minutes', 'note'}:
            raise ValueError('费用记录字段无效')
        entry_id, category, currency, amount, minutes = (command[key] for key in ('id', 'category', 'currency', 'amount_minor', 'labor_minutes'))
        if not isinstance(entry_id, str) or not re.fullmatch(r'(?:[a-f0-9]{32}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})', entry_id):
            raise ValueError('费用记录标识无效')
        if not isinstance(category, str) or category not in _categories:
            raise ValueError('费用类型无效')
        if amount is not None and (type(amount) is not int or not 0 <= amount <= 10_000_000_000 or currency not in ('CNY', 'USD')):
            raise ValueError('请填写人民币或美元金额，最多两位小数')
        if minutes is not None and (category != 'labor' or type(minutes) is not int or not 0 <= minutes <= 100_000):
            raise ValueError('人工时间须为 0–100000 的整数分钟')
        if amount is None and (currency is not None or minutes is None):
            raise ValueError('请至少填写费用或人工分钟')
        note = _note(command['note'])
        values = (content_id, category, currency, amount, minutes, note, actor_id)
        with self._write() as db:
            existing = db.execute('SELECT * FROM cost_entries WHERE id=?', (entry_id,)).fetchone()
            if existing:
                if tuple(existing)[1:8] != values:
                    raise ValueError('该费用标识已对应另一条记录')
                return dict(existing)
            db.execute('INSERT INTO cost_entries VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL,NULL)', (entry_id, *values, _now()))
            return dict(db.execute('SELECT * FROM cost_entries WHERE id=?', (entry_id,)).fetchone())

    def void(self, content_id, entry_id, *, reason, actor_id):
        reason = _note(reason)
        with self._write() as db:
            existing = db.execute('SELECT * FROM cost_entries WHERE content_id=? AND id=?', (content_id, entry_id)).fetchone()
            if existing is None:
                raise ValueError('找不到这条稿件费用记录')
            if existing['voided_at']:
                if (existing['voided_by'], existing['void_reason']) != (actor_id, reason):
                    raise ValueError('该费用已撤销')
                return dict(existing)
            db.execute('UPDATE cost_entries SET voided_at=?, voided_by=?, void_reason=? WHERE id=?', (_now(), actor_id, reason, entry_id))
            return dict(db.execute('SELECT * FROM cost_entries WHERE id=?', (entry_id,)).fetchone())

    @contextmanager
    def measure_job(self, job_id, batch):
        token = _meter.set((self, job_id, batch))
        try:
            yield
        finally:
            _meter.reset(token)

    def summary(self, content_id, job_ids):
        summary = {'entries': [], 'amounts_minor': {}, 'labor_minutes': None,
                   'model': {'attempts': None, 'failed': None, 'pending': None, 'missing_usage': None,
                             'input_tokens': None, 'output_tokens': None}}
        if not self.path.exists():
            return summary
        with closing(sqlite3.connect(self.path.absolute().as_uri() + '?mode=ro', uri=True, timeout=15)) as db:
            db.row_factory = sqlite3.Row
            summary['entries'] = [dict(row) for row in db.execute(
                'SELECT * FROM cost_entries WHERE content_id=? ORDER BY created_at DESC LIMIT 100', (content_id,))]
            summary['amounts_minor'] = dict(db.execute('''SELECT currency, SUM(amount_minor) FROM cost_entries
                WHERE content_id=? AND voided_at IS NULL AND amount_minor IS NOT NULL GROUP BY currency''', (content_id,)))
            summary['labor_minutes'] = db.execute('SELECT SUM(labor_minutes) FROM cost_entries WHERE content_id=? AND voided_at IS NULL', (content_id,)).fetchone()[0]
            if job_ids:
                model = db.execute(f'''SELECT COUNT(*) AS attempts, SUM(status='failed') AS failed,
                    SUM(status='started') AS pending, SUM(input_tokens IS NULL OR output_tokens IS NULL) AS missing_usage,
                    SUM(input_tokens) AS input_tokens, SUM(output_tokens) AS output_tokens
                    FROM model_attempts WHERE job_id IN ({','.join('?' for _ in job_ids)})''', job_ids).fetchone()
                if model['attempts']:
                    summary['model'] = dict(model)
        return summary


def measure_studio_call(call, configured, **kwargs):
    measurement = _meter.get()
    if measurement is None or not configured():
        return call(**kwargs)
    store, job_id, batch = measurement
    attempt_id = uuid4().hex
    with store._write() as db:
        db.execute('INSERT INTO model_attempts VALUES(?,?,?,?,?,?,NULL,NULL)', (attempt_id, job_id, batch, kwargs['purpose'], 'started', _now()))
    outcome, reported = 'failed', {}
    try:
        result = call(**kwargs)
        reported = result.get('reported_usage', {})
        outcome = 'succeeded'
        return result
    except Exception as exc:
        reported = getattr(exc, 'reported_usage', {})
        raise
    finally:
        reported = reported if isinstance(reported, dict) else {}
        with store._write() as db:
            db.execute('UPDATE model_attempts SET status=?, input_tokens=?, output_tokens=? WHERE id=?',
                       (outcome, _token_count(reported.get('input_tokens')), _token_count(reported.get('output_tokens')), attempt_id))
