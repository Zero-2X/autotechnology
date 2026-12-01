"""Offline business backup/restore. Does not open a platform or start services."""
import argparse
import json
import sqlite3
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modules.operations.offline_backup import create_offline_backup, restore_offline_backup


def main():
    parser = argparse.ArgumentParser(description='离线业务备份与新目录恢复；不包含浏览器登录、后台用户或媒体文件')
    commands = parser.add_subparsers(dest='action', required=True)
    create = commands.add_parser('create')
    create.add_argument('--root', type=Path, required=True)
    create.add_argument('--destination', type=Path, required=True)
    create.add_argument('--offline', action='store_true', help='确认已停止全部服务与浏览器 Worker，策略保持全局停止')
    restore = commands.add_parser('restore')
    restore.add_argument('--backup', type=Path, required=True)
    restore.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = create_offline_backup(args.root,args.destination,offline=args.offline) if args.action=='create' else restore_offline_backup(args.backup,args.destination)
        print(json.dumps({'ok':True,'file_count':len(result['files']) if 'files' in result else result['file_count'],
            'requires_review':True,'excluded':result['excluded']}, ensure_ascii=False))
        return 0
    except (ValueError, OSError, sqlite3.Error):
        # Do not print database values, authenticated URLs or raw filesystem diagnostics.
        print(json.dumps({'ok':False,'message':'备份或恢复未完成。请核对离线条件、清单校验和及新目录；原业务数据未修改。'}, ensure_ascii=False),file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
