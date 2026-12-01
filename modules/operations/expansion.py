"""Evidence and append-only decisions for a local, four-week rollout review."""

from collections import Counter
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re
import sqlite3

from packages.contracts.browser_state import ACTIVE, POST_SUBMIT
from .account_health import BLOCKED_HEALTH

WEEK = timedelta(days=7)
UNRESOLVED = ACTIVE | POST_SUBMIT | {'dispatching'}


class ExpansionConflict(ValueError):
    pass


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def fingerprint(value):
    return sha256(_json(value).encode('utf-8')).hexdigest()


def _time(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except (ValueError, OverflowError):
        return None


def trial_scope(run):
    return {key: run.get(key) for key in ('start_at', 'end_at', 'account_keys', 'publish_limits', 'stop_conditions', 'owner', 'backup')}


def trial_window(scope):
    start, end = _time(scope.get('start_at')), _time(scope.get('end_at'))
    return (start, end) if start and end and end - start == 4 * WEEK else None


def rollout_stage(account_count, platform_count, plan):
    accounts, platforms = plan['next_accounts'], plan['next_platforms']
    if accounts <= account_count or platforms < platform_count or platforms > accounts:
        return None
    if account_count == 1:
        return 'small_cohort' if 2 <= accounts <= 3 and platforms == platform_count == 1 else None
    if platforms <= platform_count + 1 and accounts <= account_count + 3:
        return 'second_platform' if platform_count == 1 and platforms == 2 else 'gradual_growth'
    return None


def build_assessment(run, plan, weeks, policy, accounts, receipts, targets, observations, *, now, previous_review, warning_events):
    scope = trial_scope(run)
    window = trial_window(scope)
    blockers = []
    stop = []
    keys = set(scope['account_keys'] or [])
    account_counts = Counter(row['id'] for row in accounts if isinstance(row.get('id'), str))
    platforms = {row['id']: row.get('platform') for row in accounts if row.get('id') in keys and account_counts[row['id']] == 1}
    if not keys or set(platforms) != keys or not all(isinstance(value, str) and value and value != '演示平台' for value in platforms.values()):
        blockers.append('试点账号未唯一匹配已登记的真实平台账号')
    if run['status'] != 'completed':
        blockers.append('试点尚未完成')
    if run['status'] == 'stopped' or policy.get('emergency_stop'):
        stop.append('试点已停止或已启用全局停发')
    account_health = {}
    for key in sorted(keys):
        config = policy.get('accounts', {}).get(key, {})
        observation = config.get('health') or {}
        health = observation.get('status', 'unknown')
        observed_at = _time(observation.get('observed_at'))
        account_health[key] = {'status': health, 'observed_at': observation.get('observed_at')}
        if (not config.get('enabled', True) or health in BLOCKED_HEALTH
                or platforms.get(key) in policy.get('manual_only_platforms', [])):
            stop.append(f'账号 {key} 当前受限或仅允许人工操作')
        elif health != 'healthy' or not observed_at or not now - WEEK <= observed_at <= now:
            blockers.append(f'账号 {key} 缺少最近七天的正常健康记录')
    if not plan or plan['scope'] != scope or plan['platforms'] != platforms:
        blockers.append('缺少试点开始前冻结的同一范围和阈值')
    stage = rollout_stage(len(keys), len(set(platforms.values())), plan['thresholds']) if plan else None
    if plan and not stage:
        blockers.append('拟扩张规模超过本阶段上限')
    if not window or window[1] > now:
        blockers.append('尚无完整连续四周的试点窗口')

    selected_receipts = [row for row in receipts if row.get('account_id') in keys]
    pending = sorted({str(row.get('job_id') or row.get('attempt_id') or row.get('content_id')) for row in selected_receipts
                      if row.get('state') in UNRESOLVED or (row.get('result') or {}).get('requires_requery')})
    if pending:
        stop.append('试点账号仍有浏览器任务在处理或发布结果待核实')

    per_week = [{'week': number, 'planned': 0, 'verified': [], 'reported': []} for number in range(1, 5)]
    if window:
        start, end = window
        for index, entry in enumerate(per_week):
            entry.update(start_at=(start + index * WEEK).isoformat(), end_at=(start + (index + 1) * WEEK).isoformat())
        scheduled = [(item, _time(item.get('scheduled_at'))) for item in run.get('items', [])]
        scheduled = [(item, at) for item, at in scheduled if at and start <= at < end and item.get('account_key') in keys]
        item_counts = Counter((item.get('content_id'), item['account_key']) for item, _ in scheduled)
        if any(not content or count > 1 for (content, _), count in item_counts.items()):
            blockers.append('四周排期存在重复作品或未绑定内容')
        by_key = {(row['content_id'], row['platform'], row['account_id']): row for row in selected_receipts}
        limits = scope['publish_limits']
        week_counts = Counter((at - start) // WEEK for _, at in scheduled)
        day_counts = Counter((at - start).days for _, at in scheduled)
        if (max(week_counts.values(), default=0) > limits['weekly_publish']
                or max(day_counts.values(), default=0) > limits['daily_publish']):
            blockers.append('四周排期超过预先登记的日或周发布上限')
        unmatched = [row for row in selected_receipts
                     if type(row.get('claimed_at')) in (int, float)
                     and start.timestamp() <= row['claimed_at'] < end.timestamp()
                     and (row['content_id'], row['account_id']) not in item_counts]
        if unmatched:
            blockers.append('试点期间存在未纳入排期的浏览器任务')
        eligible = {}
        for target in targets:
            if target['publication_evidence']['source'] == 'browser_receipt':
                eligible.setdefault((target['content_id'], target['platform'], target['account_id']), []).append(target)
        by_post = {}
        for row in observations:
            evidence = row.get('import_evidence') or {}
            stamp = _time(row.get('observed_at'))
            report_kind = (row.get('report_window') or {}).get('kind')
            if (row.get('source') in {'operator_douyin_xlsx', 'operator_csv_import'}
                    and report_kind in {'date_range', 'lifetime', 'platform_export_snapshot'}
                    and evidence.get('actor_id') not in {None, '', 'local-development'} and evidence.get('columns')
                    and re.fullmatch(r'[a-f0-9]{64}', str(evidence.get('sha256'))) and stamp and start <= stamp <= now):
                key = tuple(row.get(field) for field in ('content_id', 'platform', 'account_id', 'post_id'))
                by_post.setdefault(key, []).append((stamp, row))
        for item, at in scheduled:
            account, content = item['account_key'], item.get('content_id')
            number = (at - start) // WEEK
            entry = per_week[number]
            entry['planned'] += 1
            entry.setdefault('items', []).append({'id': item['id'], 'account_id': account,
                                                   'content_id': content, 'scheduled_at': at.isoformat()})
            key = (content, platforms.get(account), account)
            matches = eligible.get(key, [])
            if item_counts[(content, account)] != 1 or len(matches) != 1:
                continue
            receipt = by_key.get(key) or {}
            result = receipt.get('result') or {}
            confirmation = result.get('confirmation') or {}
            claim = receipt.get('claimed_at')
            if type(claim) not in (int, float) or not (start + number * WEEK).timestamp() <= claim < (start + (number + 1) * WEEK).timestamp():
                continue
            confirmed = _time(confirmation.get('confirmed_at'))
            if not confirmed or not claim <= confirmed.timestamp() <= now.timestamp() or confirmation.get('actor_id') in {None, '', 'local-development'}:
                continue
            target = matches[0]
            entry['verified'].append({'item_id': item['id'], 'account_id': account, 'job_id': receipt['job_id'],
                                      'platform': target['platform'], 'post_id': target['post_id'],
                                      'claimed_at': datetime.fromtimestamp(claim, timezone.utc).isoformat(),
                                      'confirmed_at': confirmation['confirmed_at']})
            claim_day = datetime.fromtimestamp(claim, timezone.utc).date().isoformat()
            reports = []
            for stamp, row in by_post.get((*key, target['post_id']), []):
                report_window = row['report_window']
                if report_window['kind'] == 'date_range' and not report_window['start'] <= claim_day <= report_window['end']:
                    continue
                if stamp.timestamp() >= claim:
                    reports.append((stamp, row))
            if reports:
                _, row = max(reports, key=lambda value: (value[0], value[1]['id']))
                entry['reported'].append({'account_id': account, 'post_id': target['post_id'], 'observation_id': row['id'],
                                          'source': row['source'], 'observed_at': row['observed_at'],
                                          'file_sha256': row['import_evidence']['sha256']})
        for entry in per_week:
            entry['verified'].sort(key=lambda row: row['item_id'])
            entry['reported'].sort(key=lambda row: (row['account_id'], row['post_id']))
            entry['items'] = sorted(entry.get('items', []), key=lambda row: row['id'])
            if {row['account_id'] for row in entry['reported']} != keys or not keys:
                blockers.append(f"第 {entry['week']} 周缺少覆盖试点账号的已核实作品及平台报表")

    human = [weeks.get(number) for number in range(1, 5)]
    if not all(human):
        blockers.append('缺少四份每周运营复核')
    if warning_events:
        stop.append('四周内有重大平台警告或待处理事故')
    summary = {key: sum(row['payload'][key] for row in human if row) for key in (
        'translation_checked', 'translation_passed', 'support_checked', 'support_errors', 'cost_minor', 'review_minutes')}
    summary.update(planned=sum(row['planned'] for row in per_week), verified=sum(len(row['verified']) for row in per_week))
    if plan:
        limits = plan['thresholds']
        checks = (
            ('发布核实率未达标或无样本', 'verified', 'planned', 'min_publish_pct', False),
            ('翻译审校通过率未达标或无样本', 'translation_passed', 'translation_checked', 'min_translation_pct', False),
            ('客服误答率超标或无样本', 'support_errors', 'support_checked', 'max_support_error_pct', True),
        )
        for message, count, total, threshold, maximum in checks:
            hits, samples, limit = summary[count], summary[total], limits[threshold]
            if not samples or (100 * hits > limit * samples if maximum else 100 * hits < limit * samples):
                blockers.append(message)
        if summary['cost_minor'] > limits['max_cost_minor']:
            blockers.append('四周成本超过预设预算')
        if summary['review_minutes'] > limits['max_review_minutes']:
            blockers.append('四周人工审核工时超过预设上限')
    snapshot = {'run_id': run['id'], 'scope': scope, 'stage': stage, 'plan': plan, 'weekly_reviews': human,
                'evidence': per_week, 'summary': summary, 'policy_revision': policy.get('revision'), 'account_health': account_health,
                'pending': pending, 'warning_events': warning_events, 'blocking': stop + blockers, 'previous_review': previous_review,
                'recommendation': 'pause' if stop else 'hold' if blockers else 'ready'}
    return {**snapshot, 'fingerprint': fingerprint(snapshot)}


class ExpansionStore:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def events(self, run_id, *, write=False):
        if not write and not self.path.exists():
            yield None, []
            return
        with closing(sqlite3.connect(self.path, timeout=10) if write else sqlite3.connect(
                self.path.absolute().as_uri() + '?mode=ro', uri=True, timeout=10)) as db, db:
            if write:
                db.execute('BEGIN IMMEDIATE')
                db.execute('''CREATE TABLE IF NOT EXISTS expansion_events (
                    sequence INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, run_id TEXT NOT NULL,
                    kind TEXT NOT NULL, slot INTEGER NOT NULL, payload TEXT NOT NULL,
                    actor_id TEXT NOT NULL, created_at TEXT NOT NULL)''')
                db.execute('CREATE INDEX IF NOT EXISTS expansion_run_events ON expansion_events(run_id,sequence)')
            rows = db.execute('SELECT id,kind,slot,payload,actor_id,created_at FROM expansion_events WHERE run_id=? ORDER BY sequence', (run_id,))
            yield db, [{'id': row[0], 'kind': row[1], 'slot': row[2], 'payload': json.loads(row[3]),
                        'actor_id': row[4], 'created_at': row[5]} for row in rows]

    @staticmethod
    def append(db, run_id, event_id, kind, slot, payload, actor_id, now):
        created = now.isoformat()
        try:
            db.execute('INSERT INTO expansion_events(id,run_id,kind,slot,payload,actor_id,created_at) VALUES(?,?,?,?,?,?,?)',
                       (event_id, run_id, kind, slot, _json(payload), actor_id, created))
        except sqlite3.IntegrityError as exc:
            raise ExpansionConflict('操作标识已使用，请刷新后重试') from exc
        return {'id': event_id, 'kind': kind, 'slot': slot, 'payload': payload, 'actor_id': actor_id, 'created_at': created}
