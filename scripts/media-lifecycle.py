"""Operator entry point for offline media lifecycle maintenance."""
import argparse
from getpass import getuser
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from apps.media_workspace import WorkspaceMedia
from infra.foundation.storage import StorageError
from modules.media.catalog import MediaCatalogError


def main():
    parser = argparse.ArgumentParser(description='离线核对、隔离、恢复或永久清除已登记的媒体副本')
    commands = parser.add_subparsers(dest='action', required=True)
    for name in ('preview', 'quarantine', 'restore', 'purge-preview', 'purge'):
        command = commands.add_parser(name)
        command.add_argument('--root', type=Path, required=True)
        command.add_argument('--asset', required=True)
        command.add_argument('--offline', action='store_true', help='确认已停止所有应用和媒体写入者')
        if name not in {'preview', 'purge-preview'}:
            command.add_argument('--reason', required=True)
        if name in {'quarantine', 'purge'}:
            command.add_argument('--expected-preview', required=True)
        if name == 'purge':
            command.add_argument('--confirm-asset', required=True, help='再次填写要永久清除的素材编号')
        if name == 'restore':
            command.add_argument('--expected-revision', type=int, required=True)
    args = parser.parse_args()
    try:
        workspace = WorkspaceMedia(args.root)
        if args.action == 'preview':
            result = workspace.preview_quarantine(args.asset, offline=args.offline)
        elif args.action == 'purge-preview':
            result = workspace.preview_purge(args.asset, offline=args.offline)
        else:
            options = {'actor_id': 'local-maintenance:' + getuser(), 'reason': args.reason, 'offline': args.offline}
            if args.action == 'quarantine':
                record = workspace.quarantine(args.asset, expected_preview=args.expected_preview, **options)
            elif args.action == 'purge':
                record = workspace.purge_quarantined(args.asset, expected_preview=args.expected_preview,
                                                     confirm_asset=args.confirm_asset, **options)
            else:
                record = workspace.restore_quarantined(args.asset, expected_revision=args.expected_revision, **options)
            result = {key: record[key] for key in ('id', 'lifecycle_state', 'lifecycle_revision', 'quarantined_at')}
        print(json.dumps({'ok': True, **result}, ensure_ascii=False))
        return 0
    except MediaCatalogError as exc:
        print(json.dumps({'ok': False, 'code': exc.code, 'message': str(exc)}, ensure_ascii=False), file=sys.stderr)
    except (OSError, sqlite3.Error, StorageError):
        print(json.dumps({'ok': False, 'code': 'MEDIA_UNAVAILABLE', 'message': '媒体维护未完成，请核对存储及写入状态'}, ensure_ascii=False), file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    raise SystemExit(main())
