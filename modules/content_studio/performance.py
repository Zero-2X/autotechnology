"""Local console observations, separated by account, platform and post."""
from contextlib import closing
from collections import Counter
import csv
from datetime import date, datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from .douyin_performance_export import METRIC_COLUMNS, douyin_export_values, read_douyin_export

COUNTS = ('views','likes','comments','shares','saves','followers_gained')
PERCENTAGES = ('completion_pct','bounce_2s_pct')
TARGET_FIELDS = ('content_id', 'platform', 'account_id', 'post_id')
CSV_REQUIRED_FIELDS = (*TARGET_FIELDS, 'observed_at')
MAX_IMPORT_BYTES = 512 * 1024
MAX_IMPORT_ROWS = 500


def _target(content, platform, account, post_id, evidence):
    brief = content.get('creativeBrief')
    brief = brief if isinstance(brief, dict) else {}
    variants = content.get('variants')
    variants = variants if isinstance(variants, list) else []
    title = next((v['title'] for v in variants if isinstance(v, dict) and v.get('platform') == platform and v.get('title')), None)
    return {'content_id': content['id'], 'platform': platform, 'account_id': account['id'],
            'account_name': account.get('name') or account['id'], 'post_id': post_id,
            'title': title or content.get('title') or '', 'audience': brief.get('audience_type_label') or '未标注',
            'form': brief.get('content_form_label') or '未标注', 'publication_evidence': evidence}


def performance_targets(state, *, browser_receipts=()):
    if not isinstance(state, dict):return []
    account_rows, contents = state.get('accounts'), state.get('contents')
    if not isinstance(account_rows, list) or not isinstance(contents, list):return []
    accounts = {row['id']: row for row in account_rows if isinstance(row, dict) and isinstance(row.get('id'), str) and row['id']}
    drafts = {row['id']: row for row in contents if isinstance(row, dict) and isinstance(row.get('id'), str) and row['id']}
    result = []
    receipt_keys = set()
    job_counts = Counter(row['job_id'] for row in browser_receipts if isinstance(row.get('job_id'), str))
    for row in browser_receipts:
        content_id, platform, account_id = (row.get(key) for key in ('content_id', 'platform', 'account_id'))
        if not all(isinstance(value, str) and value for value in (content_id, platform, account_id)):
            continue
        receipt_keys.add((content_id, platform, account_id))
        account, content = accounts.get(account_id), drafts.get(content_id)
        job_id = row.get('job_id')
        outcome = row.get('result')
        if (row.get('state') != 'verified' or not account or account.get('platform') != platform or content is None
                or not isinstance(job_id, str) or not job_id or job_counts[job_id] != 1 or not isinstance(outcome, dict)):
            continue
        post_id, confirmation = outcome.get('external_id'), outcome.get('confirmation')
        if (outcome.get('status') != 'verified' or outcome.get('requires_requery') is not False
                or outcome.get('job_id') != job_id or outcome.get('account_key', account_id) != account_id
                or outcome.get('platform', platform) != platform or outcome.get('content_id', content_id) != content_id
                or outcome.get('verification_source') != 'operator_confirmation' or not isinstance(confirmation, dict)
                or not isinstance(confirmation.get('confirmed_at'), str) or not confirmation['confirmed_at']
                or not isinstance(post_id, str) or not re.fullmatch(r'[A-Za-z0-9_:-]{1,200}', post_id)):
            continue
        result.append(_target(content, platform, account, post_id, {
            'source': 'browser_receipt', 'job_id': job_id, 'confirmed_at': confirmation['confirmed_at'],
        }))

    for content in drafts.values():
        deliveries = content.get('deliveries')
        if not isinstance(deliveries, dict):continue
        for platform,delivery in deliveries.items():
            if not isinstance(delivery,dict):continue
            account_id = delivery.get('accountId')
            account = accounts.get(account_id) if isinstance(account_id, str) else None
            post_id = delivery.get('externalId')
            if (delivery.get('status') != 'verified' or delivery.get('requires_requery') is True or delivery.get('requiresRequery') is True
                    or not account or account.get('platform') != platform or type(post_id) not in (str, int) or not post_id
                    or delivery.get('jobId') or delivery.get('job_id') or (content['id'], platform, account_id) in receipt_keys):
                continue
            result.append(_target(content, platform, account, str(post_id), {'source': 'saved_verified_delivery'}))
    post_counts = Counter((row['platform'], row['account_id'], row['post_id']) for row in result)
    return [row for row in result if post_counts[(row['platform'], row['account_id'], row['post_id'])] == 1]


def _observation(target, metrics, observed_at, *, source, evidence_note):
    try:stamp=datetime.fromisoformat(str(observed_at).replace('Z','+00:00'))
    except ValueError as exc:raise ValueError('请填写有效采集时间') from exc
    if stamp.tzinfo is None:raise ValueError('采集时间需要时区')
    try:stamp=stamp.astimezone(timezone.utc).isoformat()
    except (OverflowError, ValueError) as exc:raise ValueError('请填写有效采集时间') from exc
    if not isinstance(metrics,dict) or not metrics or set(metrics)-set(COUNTS+PERCENTAGES):raise ValueError('请填写支持的平台指标；未提供的指标留空')
    for key,value in metrics.items():
        if type(value) not in (int,float) or not 0<=value<= (100 if key in PERCENTAGES else 1_000_000_000_000):raise ValueError('指标范围无效')
        if key in COUNTS and int(value)!=value:raise ValueError('播放和互动次数必须是整数')
    return {**target,'id':'metric-'+uuid4().hex[:12],'metrics':metrics,'observed_at':stamp,'source':source,'evidence_note':str(evidence_note)[:500]}


def _append_observation(connection, record):
    prior = connection.execute(
        'SELECT payload FROM content_performance WHERE account_id=? AND platform=? AND post_id=? AND observed_at=? AND source=?',
        tuple(record[key] for key in ('account_id', 'platform', 'post_id', 'observed_at', 'source')),
    ).fetchone()
    if prior:
        existing = json.loads(prior[0])
        if (existing['content_id'] != record['content_id'] or existing['metrics'] != record['metrics']
                or existing.get('report_window') != record.get('report_window')):
            raise ValueError('同一作品、来源和采集时间已有不同记录，请核对后重试')
        return existing, False
    connection.execute('INSERT INTO content_performance VALUES (?,?,?,?,?,?,?,?)',
                       (*[record[key] for key in ('id', 'content_id', 'account_id', 'platform', 'post_id', 'observed_at', 'source')],
                        json.dumps(record, ensure_ascii=False)))
    return record, True


def _csv_reader(text):
    if not isinstance(text, str) or not text:
        raise ValueError('请提交不超过 512 KB 的 UTF-8 CSV')
    encoded = text.encode('utf-8')
    if len(encoded) > MAX_IMPORT_BYTES:
        raise ValueError('请提交不超过 512 KB 的 UTF-8 CSV')
    reader = csv.DictReader(io.StringIO(text.removeprefix('\ufeff'), newline=''), strict=True)
    try:
        fields = reader.fieldnames or []
    except csv.Error as exc:
        raise ValueError('CSV 表头格式无效') from exc
    if not fields or len(fields) > 128 or len(fields) != len(set(fields)) or any(not field.strip() or len(field) > 120 for field in fields):
        raise ValueError('CSV 表头须有 1–128 个唯一且非空的列名，每项最多 120 字符')
    return reader, sha256(encoded).hexdigest()


def performance_csv_columns(text):
    reader, _ = _csv_reader(text)
    return reader.fieldnames


def douyin_export_preview(encoded):
    rows, _ = read_douyin_export(encoded)
    return [{'line': line, 'title': row['作品名称'][:120], 'published_at': row['发布时间']}
            for line, row in rows.items()]


def _export_mapping(config, fields):
    if not isinstance(config, dict) or set(config) != {'platform', 'account_id', 'observed_at', 'columns', 'report_window'}:
        raise ValueError('请指定导出账号、采集时间、报表范围和列对应关系')
    if any(not isinstance(config[key], str) or not config[key].strip() for key in ('platform', 'account_id', 'observed_at')):
        raise ValueError('请填写导出账号和采集时间')
    columns = config['columns']
    if (not isinstance(columns, dict) or not 2 <= len(columns) <= 1 + len(COUNTS + PERCENTAGES)
            or 'post_id' not in columns or set(columns) - {'post_id', *COUNTS, *PERCENTAGES}
            or any(not isinstance(name, str) or name not in fields for name in columns.values())
            or len(set(columns.values())) != len(columns)):
        raise ValueError('请对应作品 ID 和至少一个指标，每列只能选择一次')
    window = config['report_window']
    if window == {'kind': 'lifetime'}:
        return columns, window
    try:
        if (not isinstance(window, dict) or set(window) != {'kind', 'start', 'end'} or window['kind'] != 'date_range'
                or any(not isinstance(window[key], str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', window[key]) for key in ('start', 'end'))
                or date.fromisoformat(window['start']) > date.fromisoformat(window['end'])):
            raise ValueError
    except ValueError as exc:
        raise ValueError('请选择累计数据或填写有效报表起止日期') from exc
    return columns, window


class LocalPerformanceStore:
    def __init__(self,path):self.path=Path(path)

    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        connection=sqlite3.connect(self.path,timeout=10)
        connection.execute('CREATE TABLE IF NOT EXISTS content_performance (id TEXT PRIMARY KEY, content_id TEXT, account_id TEXT, platform TEXT, post_id TEXT, observed_at TEXT, source TEXT, payload TEXT NOT NULL, UNIQUE(account_id,platform,post_id,observed_at,source))')
        return connection

    def record(self,target,metrics,observed_at,*,source='manual_platform_record',evidence_note=''):
        if source not in {'manual_platform_record','official_visible_ui'}:raise ValueError('数据来源无效')
        record=_observation(target,metrics,observed_at,source=source,evidence_note=evidence_note)
        with closing(self.connect()) as connection,connection:
            connection.execute('BEGIN IMMEDIATE')
            return _append_observation(connection, record)[0]

    def import_csv(self, text, targets, *, actor_id, evidence_note, export=None):
        reader, digest = _csv_reader(text)
        if not isinstance(evidence_note, str) or not 1 <= len(evidence_note.strip()) <= 500:
            raise ValueError('请填写 1–500 字的导出来源说明')
        index = {tuple(target[key] for key in TARGET_FIELDS): target for target in targets}
        post_owners = {}
        for content_id, platform, account_id, post_id in index:
            post_owners.setdefault((platform, account_id, post_id), set()).add(content_id)
        fields = reader.fieldnames
        if export is None:
            metric_columns = {key: key for key in fields if key in COUNTS + PERCENTAGES}
            if not set(CSV_REQUIRED_FIELDS) <= set(fields) or set(fields) - set(CSV_REQUIRED_FIELDS) - set(metric_columns) or not metric_columns:
                raise ValueError('CSV 表头须使用导入模板中的作品标识、采集时间及至少一个支持的指标')
        else:
            columns, window = _export_mapping(export, fields)
            metric_columns = {key: column for key, column in columns.items() if key != 'post_id'}
            if not any(key[1:3] == (export['platform'], export['account_id']) for key in index):
                raise ValueError('该平台账号没有可匹配的已核实作品')
        mapped_posts = set()
        records = []
        try:
            for row in reader:
                line = reader.line_num
                if len(records) >= MAX_IMPORT_ROWS:
                    raise ValueError('单次最多导入 500 行')
                try:
                    if None in row or any(value is None for value in row.values()):
                        raise ValueError('列数与表头不一致')
                    if export is None:
                        identity = tuple(row[key].strip() for key in TARGET_FIELDS)
                        observed_at = row['observed_at'].strip()
                    else:
                        post = row[columns['post_id']].strip()
                        if post in mapped_posts:
                            raise ValueError('每份报表中同一作品只能出现一次，请选按作品汇总的报表')
                        mapped_posts.add(post)
                        post_key = (export['platform'], export['account_id'], post)
                        owners = post_owners.get(post_key, ())
                        identity = (next(iter(owners), ''), *post_key)
                        observed_at = export['observed_at']
                    target = index.get(identity)
                    if target is None or len(post_owners.get(identity[1:], ())) != 1:
                        raise ValueError('找不到唯一匹配的已核实作品')
                    metrics = {}
                    for key, column in metric_columns.items():
                        value = row[column].strip()
                        if not value:
                            continue
                        if export is not None and key in PERCENTAGES:
                            value = value.removesuffix('%')
                        if export is not None and key in COUNTS and re.fullmatch(r'[1-9][0-9]{0,2}(?:,[0-9]{3})+', value):
                            value = value.replace(',', '')
                        pattern = r'[0-9]+(?:\.[0-9]+)?' if key in PERCENTAGES else r'[0-9]+'
                        if len(value) > 32 or not re.fullmatch(pattern, value):
                            raise ValueError(f'{key} 指标格式无效')
                        metrics[key] = float(value) if key in PERCENTAGES else int(value)
                    record = _observation(target, metrics, observed_at, source='operator_csv_import',
                                          evidence_note=evidence_note.strip())
                except ValueError as exc:
                    raise ValueError(f'第 {line} 行：{exc}') from exc
                record['import_evidence'] = {'sha256': digest, 'actor_id': actor_id, 'line': line}
                if export is not None:
                    record['report_window'] = window
                    record['import_evidence']['columns'] = columns
                records.append(record)
        except csv.Error as exc:
            raise ValueError(f'CSV 第 {reader.line_num} 行附近格式无效') from exc
        if not records:
            raise ValueError('CSV 至少需要一行效果记录')
        return self._save_import(records, digest)

    def import_douyin_export(self, encoded, target, *, line, observed_at, actor_id, evidence_note):
        rows, digest = read_douyin_export(encoded)
        if target is None or target['platform'] != '抖音':
            raise ValueError('请选择一个已核实的抖音作品')
        if type(line) is not int or line not in rows:
            raise ValueError('请选择原报表中的作品行')
        if not isinstance(evidence_note, str) or not 1 <= len(evidence_note.strip()) <= 500:
            raise ValueError('请填写 1–500 字的导出来源说明')
        row = rows[line]
        title = ' '.join(str(target.get('title') or '').split())
        row_title = ' '.join(row['作品名称'].split())
        if not title or (row_title != title and not row_title.startswith(title + ' ')):
            raise ValueError('所选报表行与已核实作品的标题不符，请核对原账号及作品')
        metrics, published_at = douyin_export_values(row)
        record = _observation(target, metrics, observed_at, source='operator_douyin_xlsx', evidence_note=evidence_note.strip())
        record['report_window'] = {'kind': 'platform_export_snapshot'}
        record['import_evidence'] = {'sha256': digest, 'actor_id': actor_id, 'line': line, 'columns': METRIC_COLUMNS,
                                     'format': 'douyin_creator_xlsx', 'exported_publish_time': published_at}
        return self._save_import([record], digest)

    def _save_import(self, records, digest):
        inserted = 0
        with closing(self.connect()) as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            for record in records:
                try:
                    _, created = _append_observation(connection, record)
                except ValueError as exc:
                    raise ValueError(f"第 {record['import_evidence']['line']} 行：{exc}") from exc
                inserted += created
        return {'inserted': inserted, 'replayed': len(records) - inserted, 'sha256': digest}

    def observations(self):
        with closing(self.connect()) as connection:
            return [json.loads(row[0]) for row in connection.execute('SELECT payload FROM content_performance ORDER BY observed_at DESC LIMIT 500')]

    def account_observations(self, platform, account_id, start, end):
        """Read complete account history in a bounded UTC window, newest first."""
        if not self.path.exists():
            return
        with closing(sqlite3.connect(self.path.absolute().as_uri() + '?mode=ro', uri=True, timeout=10)) as connection:
            for content, post, stamp, source, payload in connection.execute('''
                SELECT content_id,post_id,observed_at,source,payload FROM content_performance
                WHERE platform=? AND account_id=? AND observed_at>=? AND observed_at<?
                ORDER BY observed_at DESC,id DESC''', (platform, account_id, start, end)):
                row = json.loads(payload)
                if (not isinstance(row, dict) or not isinstance(row.get('metrics'), dict)
                        or tuple(row.get(field) for field in (*TARGET_FIELDS, 'observed_at', 'source')) !=
                        (content, platform, account_id, post, stamp, source)):
                    raise sqlite3.DatabaseError('effect payload disagrees with stored identity')
                yield row
