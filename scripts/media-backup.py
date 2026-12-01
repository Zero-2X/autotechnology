"""Offline media-only or paired media/A12 backup and recovery."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from apps.media_backup import create_media_backup,restore_media_backup,restore_paired_backups,create_paired_backup,restore_paired_bundle
from infra.foundation.storage import StorageError


def main():
    parser=argparse.ArgumentParser(description='离线媒体专用或业务与媒体配对备份；不包含未登记的原文件')
    commands=parser.add_subparsers(dest='action',required=True)
    create=commands.add_parser('create')
    create.add_argument('--root',type=Path,required=True);create.add_argument('--destination',type=Path,required=True)
    create.add_argument('--offline',action='store_true',help='确认已停止所有媒体和业务写入者')
    restore=commands.add_parser('restore')
    restore.add_argument('--backup',type=Path,required=True);restore.add_argument('--destination',type=Path,required=True)
    paired=commands.add_parser('restore-paired')
    paired.add_argument('--business-backup',type=Path,required=True);paired.add_argument('--media-backup',type=Path,required=True)
    paired.add_argument('--destination',type=Path,required=True)
    paired_create=commands.add_parser('create-paired')
    paired_create.add_argument('--root',type=Path,required=True);paired_create.add_argument('--destination',type=Path,required=True)
    paired_create.add_argument('--offline',action='store_true',help='确认已停止所有媒体和业务写入者')
    bundle_restore=commands.add_parser('restore-bundle')
    bundle_restore.add_argument('--backup',type=Path,required=True);bundle_restore.add_argument('--destination',type=Path,required=True)
    args=parser.parse_args()
    try:
        if args.action=='create':result=create_media_backup(args.root,args.destination,offline=args.offline)
        elif args.action=='restore':result=restore_media_backup(args.backup,args.destination)
        elif args.action=='restore-paired':result=restore_paired_backups(args.business_backup,args.media_backup,args.destination)
        elif args.action=='create-paired':result=create_paired_backup(args.root,args.destination,offline=args.offline)
        else:result=restore_paired_bundle(args.backup,args.destination)
        if args.action=='create':result={'kind':result['kind'],'file_count':len(result['files']),'business_state_included':False}
        print(json.dumps({'ok':True,**result},ensure_ascii=False))
        return 0
    except (ValueError,OSError,sqlite3.Error,StorageError):
        print(json.dumps({'ok':False,'message':'媒体备份或恢复失败；请核对离线状态、来源完整性及新目标目录。'},ensure_ascii=False),file=sys.stderr)
        return 1


if __name__=='__main__':raise SystemExit(main())
