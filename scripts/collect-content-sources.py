#!/usr/bin/env python3
"""Run one explicitly invoked batch of due, reviewed public-source subscriptions."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

from modules.content_studio.source_collection import SourceCollectionService
from apps.workspace_services import create_source_library as ContentSourceLibrary


def main(argv=None):
    parser=argparse.ArgumentParser(description='Collect one batch from enabled, due public source subscriptions.')
    parser.add_argument('--limit',type=int,default=20,help='maximum subscriptions to check (1–100)')
    args=parser.parse_args(argv)
    if not 1<=args.limit<=100:parser.error('--limit must be between 1 and 100')
    library=ContentSourceLibrary(ROOT/'.local'/'source-library.sqlite3')
    try:
        result=SourceCollectionService(library).run_due(limit=args.limit)
        print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2))
        return 0
    except ValueError as exc:
        print(json.dumps({'error_code':getattr(exc,'code','COLLECTION_INVALID'),'message':str(exc)},ensure_ascii=False))
        return 2
    finally:
        library.close()


if __name__=='__main__':
    raise SystemExit(main())
