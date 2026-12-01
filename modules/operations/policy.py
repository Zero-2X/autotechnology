"""Credential-free publishing safety policy for the local operations console.

The policy is deliberately small and provider agnostic.  It does not attempt
to predict a platform's anti-abuse system and it never stores cookies, tokens,
or passwords.  It only provides an operator-controlled stop switch, account
enablement, and conservative daily/weekly publish limits before a side-effect
workflow is opened.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import os
import json
import re
from pathlib import Path
from threading import RLock
from typing import Any, Mapping
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from packages.local_state.json_records import update_json
from packages.local_state.ports import JsonRecordWriter
from .account_health import clean_health, BLOCKED_HEALTH
from .browser_scheduler import clean_scheduling


def has_publish_quality_exception(account_id, content_id):
    account = os.getenv('WORKFLOW_QUEUE_ACCOUNT_ID', '').strip()
    draft_ids = os.getenv('WORKFLOW_QUEUE_SKIP_QUALITY_IDS', '').split(',')
    return bool(account and account_id == account and content_id and content_id in draft_ids)


class OperationsPolicyError(ValueError):
    """Raised when a local operations policy is malformed or cannot be saved."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def default_policy() -> dict[str, Any]:
    """Return a fresh fail-safe policy with conservative limits."""

    return {
        "schema_version": 1,
        "revision": 0,
        "safety_events": [],
        "emergency_stop": False,
        "emergency_stop_reason": "",
        "timezone": "Asia/Shanghai",
        "default_limits": {"daily_publish": 3, "weekly_publish": 15},
        "allow_browser_submit": False,
        "allow_browser_reply": False,
        "accounts": {},
        "browser_scheduling": clean_scheduling(),
        "updated_at": None,
    }


def _int_limit(value: Any, field: str) -> int:
    if type(value) is not int or value < 0 or value > 1000:
        raise OperationsPolicyError("INVALID_POLICY_LIMIT", f"{field} must be an integer between 0 and 1000")
    return value


def _clean_policy(value: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise OperationsPolicyError("INVALID_POLICY", "policy must be an object")
    base = default_policy()
    revision=value.get('revision',0)
    if type(revision) is not int or revision<0:
        raise OperationsPolicyError('INVALID_POLICY','revision must be a non-negative integer')
    if not isinstance(value.get('safety_events',[]),list) or any(not isinstance(event,dict) for event in value.get('safety_events',[])):
        raise OperationsPolicyError('INVALID_POLICY','safety_events must be an array')
    if "schema_version" in value and (type(value['schema_version']) is not int or value["schema_version"] != 1):
        raise OperationsPolicyError("UNSUPPORTED_POLICY_VERSION", "only policy schema version 1 is supported")
    stop = value.get("emergency_stop", base["emergency_stop"])
    if type(stop) is not bool:
        raise OperationsPolicyError("INVALID_POLICY", "emergency_stop must be a boolean")
    reason = value.get("emergency_stop_reason", "")
    if not isinstance(reason, str) or len(reason) > 512:
        raise OperationsPolicyError("INVALID_POLICY", "emergency_stop_reason must be text up to 512 characters")
    timezone_name = value.get("timezone", base["timezone"])
    if not isinstance(timezone_name, str) or not timezone_name.strip() or len(timezone_name) > 80:
        raise OperationsPolicyError("INVALID_POLICY", "timezone must be non-empty text")
    try:
        ZoneInfo(timezone_name.strip())
    except ZoneInfoNotFoundError as exc:
        raise OperationsPolicyError("INVALID_POLICY", "timezone must be a valid IANA timezone") from exc
    allow_browser_submit = value.get("allow_browser_submit", False)
    allow_browser_reply = value.get("allow_browser_reply", False)
    if type(allow_browser_submit) is not bool or type(allow_browser_reply) is not bool:
        raise OperationsPolicyError("INVALID_POLICY", "browser side-effect switches must be booleans")
    raw_limits = value.get("default_limits", {})
    if not isinstance(raw_limits, Mapping):
        raise OperationsPolicyError("INVALID_POLICY", "default_limits must be an object")
    limits = {
        "daily_publish": _int_limit(raw_limits.get("daily_publish", 3), "default_limits.daily_publish"),
        "weekly_publish": _int_limit(raw_limits.get("weekly_publish", 15), "default_limits.weekly_publish"),
    }
    if limits["weekly_publish"] < limits["daily_publish"]:
        raise OperationsPolicyError("INVALID_POLICY_LIMIT", "weekly_publish cannot be smaller than daily_publish")

    raw_accounts = value.get("accounts", {})
    manual_platforms = value.get('manual_only_platforms', [])
    if not isinstance(manual_platforms, list) or any(not isinstance(item, str) for item in manual_platforms):
        raise OperationsPolicyError('INVALID_POLICY', 'manual_only_platforms must be an array of platform names')
    controls = value.get('automation_controls', {})
    if not isinstance(controls, Mapping):
        raise OperationsPolicyError('INVALID_POLICY', 'automation_controls must be an object')
    continuous = controls.get('continuous_publish_enabled', False)
    review_mode = controls.get('review_mode', 'manual')
    if type(continuous) is not bool or review_mode not in {'manual', 'exceptions'}:
        raise OperationsPolicyError('INVALID_POLICY', 'invalid continuous publishing settings')
    windows = controls.get('publish_windows', [])
    if not isinstance(windows, list) or any(not isinstance(row, str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d', row) for row in windows):
        raise OperationsPolicyError('INVALID_POLICY', 'publish_windows must contain HH:MM-HH:MM ranges')
    interval = controls.get('min_publish_interval_seconds', 0)
    minimum_score = controls.get('minimum_editorial_score', 0)
    quality_required = controls.get('quality_required', False)
    duplicate_check = controls.get('block_duplicate_content', False)
    if type(interval) is not int or not 0 <= interval <= 604800 or type(minimum_score) is not int or not 0 <= minimum_score <= 100 or type(quality_required) is not bool or type(duplicate_check) is not bool:
        raise OperationsPolicyError('INVALID_POLICY', 'invalid automation controls')
    reply_controls = value.get('reply_controls')
    if reply_controls is not None:
        if not isinstance(reply_controls, Mapping) or not isinstance(reply_controls.get('accounts', {}), Mapping):
            raise OperationsPolicyError('INVALID_POLICY', 'reply_controls.accounts must be an object')
        reply_accounts = {}
        for key, config in reply_controls.get('accounts', {}).items():
            if not isinstance(key, str) or not key or not isinstance(config, Mapping) or type(config.get('enabled', False)) is not bool or not isinstance(config.get('content_ids', []), list) or len(config.get('content_ids', [])) > 5 or any(not isinstance(cid, str) or not cid or len(cid) > 250 for cid in config.get('content_ids', [])):
                raise OperationsPolicyError('INVALID_POLICY', 'invalid comment automation account')
            reply_accounts[key] = {'enabled': config.get('enabled', False), 'content_ids': list(dict.fromkeys(config.get('content_ids', [])))}
        daily_reply = _int_limit(reply_controls.get('daily_reply', 10), 'reply_controls.daily_reply')
        reply_interval = reply_controls.get('min_reply_interval_seconds', 120)
        poll_interval = reply_controls.get('poll_interval_seconds', 1800)
        reply_windows = reply_controls.get('reply_windows', [])
        if not isinstance(reply_windows, list) or any(not isinstance(row, str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d', row) for row in reply_windows):
            raise OperationsPolicyError('INVALID_POLICY', 'reply_windows must contain HH:MM-HH:MM ranges')
        if type(reply_interval) is not int or not 120 <= reply_interval <= 86400 or type(poll_interval) is not int or not 900 <= poll_interval <= 86400:
            raise OperationsPolicyError('INVALID_POLICY', 'comment polling must be >= 900 seconds and reply interval >= 120 seconds')
        reply_controls = {'accounts': reply_accounts, 'daily_reply': daily_reply,
                          'min_reply_interval_seconds': reply_interval, 'poll_interval_seconds': poll_interval, 'reply_windows': reply_windows}
    if not isinstance(raw_accounts, Mapping):
        raise OperationsPolicyError("INVALID_POLICY", "accounts must be an object")
    accounts: dict[str, dict[str, Any]] = {}
    for account_key, raw in raw_accounts.items():
        if not isinstance(account_key, str) or not account_key.strip() or len(account_key) > 200:
            raise OperationsPolicyError("INVALID_ACCOUNT_POLICY", "account keys must be non-empty text")
        if not isinstance(raw, Mapping):
            raise OperationsPolicyError("INVALID_ACCOUNT_POLICY", f"policy for {account_key} must be an object")
        enabled = raw.get("enabled", True)
        if type(enabled) is not bool:
            raise OperationsPolicyError("INVALID_ACCOUNT_POLICY", f"enabled for {account_key} must be a boolean")
        account_limits = raw.get("limits", {})
        if not isinstance(account_limits, Mapping):
            raise OperationsPolicyError("INVALID_ACCOUNT_POLICY", f"limits for {account_key} must be an object")
        daily = _int_limit(account_limits.get("daily_publish", limits["daily_publish"]), f"accounts.{account_key}.limits.daily_publish")
        weekly = _int_limit(account_limits.get("weekly_publish", limits["weekly_publish"]), f"accounts.{account_key}.limits.weekly_publish")
        if weekly < daily:
            raise OperationsPolicyError("INVALID_POLICY_LIMIT", f"weekly_publish for {account_key} cannot be smaller than daily_publish")
        owner = raw.get("owner", "")
        backup = raw.get("backup", "")
        if not isinstance(owner, str) or not isinstance(backup, str) or len(owner) > 120 or len(backup) > 120:
            raise OperationsPolicyError("INVALID_ACCOUNT_POLICY", f"owner and backup for {account_key} must be short text")
        accounts[account_key.strip()] = {
            "enabled": enabled,
            "owner": owner.strip(),
            "backup": backup.strip(),
            "limits": {"daily_publish": daily, "weekly_publish": weekly},
        }
        try:
            accounts[account_key.strip()]['health']=clean_health(raw.get('health'))
        except ValueError as exc:
            raise OperationsPolicyError('INVALID_ACCOUNT_POLICY',str(exc)) from exc
    try:
        scheduling = clean_scheduling(value.get('browser_scheduling'))
    except ValueError as exc:
        raise OperationsPolicyError('INVALID_BROWSER_SCHEDULING',str(exc)) from exc
    result = {
        "schema_version": 1,
        "revision": revision,
        "safety_events": deepcopy(value.get('safety_events',[]))[-200:],
        "emergency_stop": stop,
        "emergency_stop_reason": reason.strip(),
        "timezone": timezone_name.strip(),
        "default_limits": limits,
        "allow_browser_submit": allow_browser_submit,
        "allow_browser_reply": allow_browser_reply,
        "accounts": accounts,
        "browser_scheduling": scheduling,
        "manual_only_platforms": list(dict.fromkeys(manual_platforms)),
        "automation_controls": {'publish_windows': windows, 'min_publish_interval_seconds': interval,
                                'continuous_publish_enabled': continuous, 'review_mode': review_mode,
                                'minimum_editorial_score': minimum_score, 'quality_required': quality_required,
                                'block_duplicate_content': duplicate_check},
        "updated_at": value.get("updated_at"),
    }
    if reply_controls is not None:
        result['reply_controls'] = reply_controls
    return result


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        stamp = value.strip().replace("Z", "+00:00")
        parsed = datetime.fromisoformat(stamp)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


class OperationsPolicyStore:
    """Persist and evaluate the local policy without external dependencies."""

    def __init__(self, path: str | Path, *, write_json: JsonRecordWriter = update_json) -> None:
        self.path = Path(path)
        self._write_json = write_json
        self._lock = RLock()
        self._policy: dict[str, Any] | None = None
        self._mtime_ns: int | None = None

    def get(self) -> dict[str, Any]:
        with self._lock:
            mtime_ns = self.path.stat().st_mtime_ns if self.path.exists() else None
            # A second process can replace this small file within the filesystem's
            # timestamp resolution. Always read it so pause/limits take effect.
            if self.path.exists():
                try:
                    loaded = json.loads(self.path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as exc:
                    raise OperationsPolicyError("POLICY_READ_FAILED", str(exc)) from exc
                if not isinstance(loaded,Mapping) or loaded.get('schema_version')!=1:
                    raise OperationsPolicyError('POLICY_READ_FAILED','运营规则文件缺少有效版本，自动动作已停止')
                self._policy = _clean_policy(loaded)
            else:
                if self._mtime_ns is not None:
                    raise OperationsPolicyError('POLICY_READ_FAILED','运营规则文件已丢失，自动动作已停止')
                self._policy = _clean_policy(default_policy())
            self._mtime_ns = mtime_ns
            return deepcopy(self._policy)

    def _change(self, transform, *, expected_revision=None):
        def apply(raw):
            if self.path.exists() and raw.get('schema_version')!=1:
                raise OperationsPolicyError('POLICY_READ_FAILED','运营规则文件缺少有效版本，不能自动重建')
            current = _clean_policy(raw) if raw else _clean_policy(default_policy())
            if expected_revision is not None and current['revision'] != expected_revision:
                raise OperationsPolicyError('POLICY_CONFLICT','运营规则已变化，请刷新后再操作')
            if not self.path.exists() and self._mtime_ns is not None:
                raise OperationsPolicyError('POLICY_READ_FAILED','运营规则文件已丢失，自动动作已停止')
            updated = transform(deepcopy(current))
            if updated == current:
                return current
            policy = _clean_policy(updated)
            policy['revision'] = current['revision'] + 1
            policy['updated_at'] = datetime.now(timezone.utc).isoformat()
            return policy
        with self._lock:
            try:
                policy = self._write_json(self.path, apply)
            except OperationsPolicyError:
                raise
            except (OSError, ValueError) as exc:
                raise OperationsPolicyError('POLICY_WRITE_FAILED','运营规则未能安全保存') from exc
            self._policy = deepcopy(policy)
            self._mtime_ns = self.path.stat().st_mtime_ns
            return deepcopy(policy)

    @staticmethod
    def _event(current, action, *, account=None, reason='', actor_id=None, source='operator'):
        current.setdefault('safety_events',[]).append({'action':action,'account_id':account,'reason':reason,
            'actor_id':actor_id,'source':source,'at':datetime.now(timezone.utc).isoformat()})
        current['safety_events'] = current['safety_events'][-200:]

    def replace(self, value: Mapping[str, Any], *, actor_id=None) -> dict[str, Any]:
        proposed = _clean_policy(value)
        supplied = value.get('revision')
        def change(current):
            if self.path.exists() and supplied is None:
                raise OperationsPolicyError('POLICY_CONFLICT','保存整份规则需要当前 revision，请刷新后再操作')
            for account, settings in current['accounts'].items():
                health = settings.get('health',clean_health())
                candidate = proposed['accounts'].get(account)
                if health['status'] in BLOCKED_HEALTH and candidate is None:
                    raise OperationsPolicyError('ACCOUNT_RECOVERY_REQUIRED','不能通过删除规则清除账号异常，请使用账号恢复入口')
                if candidate is not None and candidate['health'] != health:
                    raise OperationsPolicyError('ACCOUNT_RECOVERY_REQUIRED','账号观察状态由独立暂停和恢复入口管理')
            for account, settings in proposed['accounts'].items():
                if account not in current['accounts'] and settings['health'] != clean_health():
                    raise OperationsPolicyError('ACCOUNT_RECOVERY_REQUIRED','不能在普通设置中伪造账号观察状态')
            proposed['safety_events'] = deepcopy(current['safety_events'])
            action=('stop.activate' if proposed['emergency_stop'] else 'stop.release') if proposed['emergency_stop']!=current['emergency_stop'] else 'policy.replace'
            self._event(proposed,action,actor_id=actor_id,reason=proposed['emergency_stop_reason'] if action!='policy.replace' else '')
            return proposed
        return self._change(change,expected_revision=supplied)

    def update_stop(self, *, paused: bool, reason: str = '', actor_id=None, expected_revision=None) -> dict[str, Any]:
        if type(paused) is not bool or not isinstance(reason,str) or len(reason)>512:
            raise OperationsPolicyError('INVALID_POLICY','停止状态和原因无效')
        def change(current):
            current['emergency_stop'] = paused
            current['emergency_stop_reason'] = reason.strip()
            self._event(current,'stop.activate' if paused else 'stop.release',reason=reason.strip(),actor_id=actor_id)
            return current
        return self._change(change,expected_revision=expected_revision)

    def observe_health(self, account_key, status, *, reason='', source='browser', actor_id=None, expected_revision=None):
        if not isinstance(account_key,str) or not account_key.strip() or len(account_key)>200:
            raise OperationsPolicyError('INVALID_ACCOUNT_POLICY','账号标识无效')
        try:
            health = clean_health({'status':status,'source':source,'reason':reason,'actor_id':actor_id,'observed_at':datetime.now(timezone.utc).isoformat()})
        except ValueError as exc:
            raise OperationsPolicyError('INVALID_ACCOUNT_POLICY',str(exc)) from exc
        def change(current):
            if source=='browser' and not self.path.exists():
                raise OperationsPolicyError('POLICY_READ_FAILED','运营规则文件缺失，不能用浏览器观察重建配置')
            account=current['accounts'].setdefault(account_key,{'enabled':True,'owner':'','backup':'','limits':deepcopy(current['default_limits']),'health':clean_health()})
            old=account['health']
            if source=='browser' and old['status'] in {'restricted','paused'} and status!='restricted':
                return current
            if old['status']==status and old['source']==source and old['reason']==health['reason']:
                return current
            account['health']=health
            if status in {'restricted','paused'}:
                account['enabled']=False
                reply=(current.get('reply_controls') or {}).get('accounts',{}).get(account_key)
                if reply is not None: reply['enabled']=False
            self._event(current,'account.observe' if source=='browser' else 'account.pause',account=account_key,reason=reason.strip(),actor_id=actor_id,source=source)
            return current
        return self._change(change,expected_revision=expected_revision)

    def resume_account(self, account_key, *, reason, actor_id=None, expected_revision=None):
        if not isinstance(reason,str) or not 5<=len(reason.strip())<=512:
            raise OperationsPolicyError('INVALID_ACCOUNT_POLICY','请填写 5–512 字的账号恢复依据')
        def change(current):
            account=current['accounts'].get(account_key)
            if account is None:
                raise OperationsPolicyError('INVALID_ACCOUNT_POLICY','找不到该账号的运营状态')
            account['enabled']=True
            account['health']=clean_health({'status':'unknown','source':'operator','reason':reason.strip(),
                'actor_id':actor_id,'observed_at':datetime.now(timezone.utc).isoformat()})
            reply=(current.get('reply_controls') or {}).get('accounts',{}).get(account_key)
            if reply is not None:
                reply['enabled']=False
            self._event(current,'account.resume',account=account_key,reason=reason.strip(),actor_id=actor_id)
            return current
        return self._change(change,expected_revision=expected_revision)

    def guard(
        self, *, action: str, account_key: str | None = None,
        state: Mapping[str, Any] | None = None, now: datetime | None = None,
        development_direct_publish: bool = False,
        content_id: str | None = None,
        minimum_revision: int = 0,
    ) -> dict[str, Any]:
        if action not in {"prepare_publish", "publish", "publish_api", "reply", "scan"}:
            raise OperationsPolicyError("INVALID_POLICY_ACTION", "unsupported operations guard action")
        policy = self.get()
        account = str(account_key or "").strip()
        account_policy = policy["accounts"].get(account, {})
        limits = account_policy.get("limits", policy["default_limits"])
        enabled = account_policy.get("enabled", True)
        reasons: list[str] = []
        if policy['revision'] < minimum_revision:
            reasons.append('运营规则缺失或版本已回退，请先恢复规则')
        health = account_policy.get('health',clean_health())
        if health['status'] in BLOCKED_HEALTH:
            reasons.append(health['reason'] or '该账号需要先处理登录、验证或暂停状态')
        if policy["emergency_stop"]:
            reasons.append(policy["emergency_stop_reason"] or "运营人员已启用紧急停止")
        if action == "publish" and not policy["allow_browser_submit"] and not development_direct_publish:
            reasons.append("网页自动点击发布未启用")
        if action == "reply" and not policy["allow_browser_reply"]:
            reasons.append("网页自动回复未启用")
        if action == 'reply':
            config = (policy.get('reply_controls') or {}).get('accounts', {}).get(account, {})
            if not config.get('enabled'):
                reasons.append('该账号未开启自动评论回复')
            if content_id and content_id not in config.get('content_ids', []):
                reasons.append('该作品未加入自动回复范围')
        if not enabled:
            reasons.append("该账号已在运营规则中停用")

        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        try:
            local_zone = ZoneInfo(policy["timezone"])
        except ZoneInfoNotFoundError:  # persisted files are revalidated on read; keep the guard fail-safe
            local_zone = timezone.utc
        current = current.astimezone(local_zone)
        if action == 'reply':
            minute = current.hour * 60 + current.minute
            def allowed_reply_window(window):
                start, end = window.split('-')
                begin = int(start[:2])*60+int(start[3:]); finish = int(end[:2])*60+int(end[3:])
                return begin <= minute < finish if begin < finish else minute >= begin or minute < finish
            reply_windows = (policy.get('reply_controls') or {}).get('reply_windows', [])
            if reply_windows and not any(allowed_reply_window(row) for row in reply_windows):
                reasons.append('当前不在允许的自动回复时段内')
        records: list[Mapping[str, Any]] = []
        account_aliases = {account} if account else set()
        if isinstance(state, Mapping):
            raw_accounts = state.get("accounts", [])
            if isinstance(raw_accounts, list):
                for item in raw_accounts:
                    if not isinstance(item, Mapping):
                        continue
                    if account and str(item.get("id", "")).strip() == account:
                        if action in {'prepare_publish', 'publish', 'reply', 'scan'} and item.get('platform') in policy.get('manual_only_platforms', []):
                            reasons.append(f"{item['platform']} 当前仅允许人工操作，已关闭浏览器自动发布和自动回复")
                        for field in ("name", "handle"):
                            value = str(item.get(field, "")).strip()
                            if value:
                                account_aliases.add(value)
            raw_contents = state.get("contents", [])
            if isinstance(raw_contents, list):
                for item in raw_contents:
                    if not isinstance(item, Mapping):
                        continue
                    if str(item.get('id')) == content_id and item.get('status') != 'published' and not item.get('publishedAt'):
                        own_deliveries = [row for row in (item.get('deliveries') or {}).values() if isinstance(row,Mapping) and str(row.get('accountId')) == account]
                        if not any(row.get('status') in {'submitted','outcome_unknown','verified','verification_required'} for row in own_deliveries):
                            continue
                    deliveries = item.get('deliveries') if isinstance(item.get('deliveries'), Mapping) else {}
                    account_deliveries = [row for row in deliveries.values() if isinstance(row, Mapping) and str(row.get('accountId')) == account and row.get('status') in {'dispatching','verification_required','submitted','outcome_unknown','verified'}]
                    if account_deliveries:
                        newest = max(account_deliveries, key=lambda row: str(row.get('submittedAt') or row.get('verifiedAt') or ''))
                        records.append({**item, 'publishedAt': newest.get('submittedAt') or newest.get('verifiedAt') or item.get('publishedAt')})
                        continue
                    if item.get('status') != 'published':
                        continue
                    item_account = str(item.get("accountId") or item.get("account") or "").strip()
                    if account and item_account not in account_aliases:
                        # Account IDs and display names are both used by the local console.
                        continue
                    records.append(item)
        day_count = 0
        week_count = 0
        week_start = (current - timedelta(days=current.weekday())).date()
        for item in records:
            stamp = _parse_timestamp(item.get("publishedAt") or item.get("updated"))
            # Human labels such as “刚刚” cannot be dated; count them conservatively
            # in the current window so a missing timestamp cannot bypass a limit.
            if stamp is None:
                day_count += 1
                week_count += 1
                continue
            local_stamp = stamp.astimezone(local_zone)
            if local_stamp.date() == current.date():
                day_count += 1
            if local_stamp.date() >= week_start:
                week_count += 1
        if action in {"prepare_publish", "publish", "publish_api"}:
            if day_count >= limits["daily_publish"]:
                reasons.append(f"已达到今日发布上限 {limits['daily_publish']} 条")
            if week_count >= limits["weekly_publish"]:
                reasons.append(f"已达到本周发布上限 {limits['weekly_publish']} 条")
        if action in {'publish', 'publish_api'}:
            controls = policy.get('automation_controls', {})
            minute = current.hour * 60 + current.minute
            def in_window(window: str) -> bool:
                start, end = window.split('-')
                begin = int(start[:2])*60+int(start[3:]); finish = int(end[:2])*60+int(end[3:])
                return begin <= minute < finish if begin < finish else minute >= begin or minute < finish
            if controls.get('publish_windows') and not any(in_window(row) for row in controls['publish_windows']):
                reasons.append('当前不在允许的自动发布时段内')
            interval = controls.get('min_publish_interval_seconds', 0)
            latest = max((stamp for item in records if (stamp := _parse_timestamp(item.get('publishedAt'))) is not None), default=None)
            if interval and latest and (current - latest).total_seconds() < interval:
                reasons.append('距离该账号上次提交尚未达到最小发布间隔')
            if controls.get('quality_required') and content_id and not has_publish_quality_exception(account, content_id):
                rows = state.get('contents', []) if isinstance(state, Mapping) else []
                draft = next((row for row in rows if isinstance(row, Mapping) and str(row.get('id')) == content_id), {})
                quality = draft.get('quality') or {}
                if not isinstance(quality, Mapping) or not isinstance(quality.get('editorial_score'), (int, float)) or quality.get('editorial_score', 0) < controls.get('minimum_editorial_score', 0) or any(flag in quality.get('risk_flags', []) for flag in ('ai_tone_review','editorial_rewrite_required','source_rights_review','editorial_issues_pending')):
                    reasons.append('内容尚未通过自动质量检查，请补充来源或改写后再发布')
            if controls.get('block_duplicate_content') and content_id and isinstance(state, Mapping):
                contents = state.get('contents', [])
                draft = next((row for row in contents if isinstance(row, Mapping) and str(row.get('id')) == content_id), {})
                platform = next((row.get('platform') for row in state.get('accounts', []) if str(row.get('id')) == account), None)
                def body_for(row: Mapping[str, Any]) -> str:
                    variants = row.get('variants') if isinstance(row.get('variants'), list) else []
                    variant = next((v for v in variants if isinstance(v, Mapping) and v.get('platform') == platform), {})
                    return re.sub(r'[^\w\u4e00-\u9fff]', '', str(variant.get('body') or row.get('body') or '')).lower()
                body = body_for(draft)
                for previous in contents:
                    if not isinstance(previous, Mapping) or str(previous.get('id')) == content_id:
                        continue
                    deliveries = previous.get('deliveries') if isinstance(previous.get('deliveries'), Mapping) else {}
                    delivery = deliveries.get(platform) if isinstance(deliveries.get(platform), Mapping) else {}
                    if body and delivery.get('status') in {'submitted','outcome_unknown','verified'} and body == body_for(previous):
                        reasons.append('同平台已有相同正文提交，矩阵账号请针对各自受众改写')
                        break
        allowed = not reasons
        return {
            "allowed": allowed,
            "action": action,
            "account_key": account or None,
            "code": "ALLOWED" if allowed else "OPERATIONS_POLICY_BLOCKED",
            "reasons": reasons,
            "emergency_stop": policy["emergency_stop"],
            "counts": {"today": day_count, "this_week": week_count},
            "limits": deepcopy(limits),
            "account_enabled": enabled,
            "account_health": deepcopy(health),
            "revision": policy['revision'],
        }


__all__ = ["OperationsPolicyError", "OperationsPolicyStore", "default_policy"]
