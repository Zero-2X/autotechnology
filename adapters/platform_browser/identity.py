"""Non-secret, exact account ownership for Windows browser profile folders."""
from __future__ import annotations

from hashlib import sha256
import json
import ntpath
from pathlib import Path
from .state import update_json
import re


class BrowserIdentityError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def validate_key(key: str) -> str:
    if (not isinstance(key, str) or not key or len(key) > 512 or key != key.strip()
            or key.endswith('.') or key in {'.', '..'}
            or re.search(r'[\\/:*?"<>|\x00-\x1f\x7f]', key)
            or re.fullmatch(r'(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\..*)?', key, re.I)):
        raise BrowserIdentityError('INVALID_BROWSER_ACCOUNT', '账号标识包含无效路径字符或保留名称')
    return key


def _record(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(value, dict):
            raise ValueError('not an object')
        return value
    except (OSError, ValueError) as exc:
        raise BrowserIdentityError('BROWSER_IDENTITY_MISMATCH', '会话身份记录损坏，请检查该账号的独立会话') from exc


def check_identity(record: dict, *, platform: str, account_key: str) -> None:
    if any(field in record and record[field] != value for field, value in (('platform', platform), ('account_key', account_key))):
        raise BrowserIdentityError('BROWSER_IDENTITY_MISMATCH', '会话记录与目标账号不一致，已停止操作')


def matches_profile_process(arguments: list[str], directory: Path) -> bool:
    """Compare a complete Chromium argument, never a profile-path prefix."""
    values = []
    for index, argument in enumerate(arguments):
        if argument == '--type' or argument.startswith('--type='):
            return False
        if argument.startswith('--user-data-dir='):
            values.append(argument.split('=', 1)[1])
        elif argument == '--user-data-dir' and index + 1 < len(arguments):
            values.append(arguments[index + 1])
    def normalize(value: str) -> str:
        return ntpath.normcase(ntpath.normpath(value.strip('"')))
    return len(values) == 1 and normalize(values[0]) == normalize(str(directory.resolve()))


def account_directory(base: Path, platform: str, account_key: str, *, legacy_name: str | None = None) -> Path:
    key = validate_key(account_key)
    legacy = base / (legacy_name if legacy_name is not None else key[:80])
    if not legacy.resolve().is_relative_to(base.resolve()):
        raise BrowserIdentityError('INVALID_BROWSER_ACCOUNT', '账号目录不在受管路径内')
    ordinary = legacy.name == key and len(key) <= 80 and key.isascii() and key == key.lower() and not re.fullmatch(r'account-[0-9a-f]{64}', key)
    if ordinary and legacy.is_dir():
        owner = legacy / 'session-owner.json'
        source = owner if owner.exists() else legacy / 'session.json'
        if source.exists():
            recorded = _record(source).get('account_key')
            if isinstance(recorded, str) and recorded != key and recorded.casefold() == key.casefold():
                ordinary = False
    # Existing unusual IDs keep their directory only with explicit ownership.
    # New IDs get a full digest, avoiding case-folding and prefix collisions.
    legacy_owned = False
    if not ordinary and legacy.is_dir():
        marker = legacy / 'session-owner.json'
        source = marker if marker.exists() else legacy / 'session.json'
        if source.exists():
            record = _record(source)
            legacy_owned = record.get('account_key') == key and record.get('platform', platform) == platform
    path = legacy if ordinary or legacy_owned else base / ('account-' + sha256(key.encode('utf-8')).hexdigest())
    if not path.resolve().is_relative_to(base.resolve()):
        raise BrowserIdentityError('INVALID_BROWSER_ACCOUNT', '账号目录不在受管路径内')
    return path


def check_directory(directory: Path, platform: str, account_key: str, *, claim: bool = False) -> None:
    validate_key(account_key)
    for name in ('session-owner.json', 'session.json'):
        path = directory / name
        if path.exists():
            record = _record(path)
            check_identity(record, platform=platform, account_key=account_key)
            if name == 'session-owner.json' and (record.get('platform') != platform or record.get('account_key') != account_key):
                raise BrowserIdentityError('BROWSER_IDENTITY_MISMATCH', '会话目录缺少有效身份绑定')
    if claim:
        directory.mkdir(parents=True, exist_ok=True)
        marker = directory / 'session-owner.json'
        def bind(previous: dict) -> dict:
            if previous and (previous.get('platform') != platform or previous.get('account_key') != account_key):
                raise BrowserIdentityError('BROWSER_IDENTITY_MISMATCH', '会话目录已绑定其他账号')
            return {'platform': platform, 'account_key': account_key}
        update_json(marker, bind)
