"""Process startup settings owned by operations; never expose credentials."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit


def browser_worker_identity(value='local'):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',value):
        raise ValueError('WORKFLOW_BROWSER_WORKER_ID 必须是 1–64 字符的节点标识')
    return value


def workflow_mode(environ: Mapping[str, str] | None = None) -> str:
    env = os.environ if environ is None else environ
    mode = env.get('WORKFLOW_MODE', 'development').strip().lower()
    if mode not in {'development', 'production'}:
        raise ValueError('WORKFLOW_MODE must be development or production')
    return mode


def development_direct_publish_enabled(environ: Mapping[str, str] | None = None, *, job_mode: str | None = None) -> bool:
    env = os.environ if environ is None else environ
    mode = workflow_mode(env)
    if job_mode is not None and job_mode not in {'development', 'production'}:
        raise ValueError('Invalid browser job runtime_mode')
    if job_mode == 'production':
        return False
    return mode == 'development' and env.get('WORKFLOW_DEV_DIRECT_PUBLISH', '').strip().lower() in {'1', 'true', 'yes'}


def runtime_settings(root: Path, environ: Mapping[str, str] | None = None) -> dict:
    env = os.environ if environ is None else environ
    workspace = os.path.normcase(str(root.resolve()))
    origin = env.get('WORKFLOW_WEB_ORIGIN', 'http://127.0.0.1:8766').rstrip('/')
    parsed = urlsplit(origin)
    if parsed.scheme not in {'http', 'https'} or parsed.hostname not in {'127.0.0.1', 'localhost'} or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment:
        raise ValueError('WORKFLOW_WEB_ORIGIN must be a loopback web origin')
    return {
        'schema_version': 1,
        'service': 'ai-content-workflow',
        'workspace_id': hashlib.sha256(workspace.encode('utf-8')).hexdigest(),
        'mode': workflow_mode(env),
        'authentication_required': workflow_mode(env) == 'production' or env.get('WORKFLOW_AUTH_REQUIRED', '').strip().lower() in {'1', 'true', 'yes'},
        'web_origin': origin,
        'development_direct_publish': development_direct_publish_enabled(env),
        'comment_automation_enabled': env.get('COMMENT_AUTOMATION_ENABLED') == '1',
        'publish_reconciliation_enabled': env.get('PUBLISH_RECONCILIATION_ENABLED') == '1',
        'browser_worker_id': browser_worker_identity(env.get('WORKFLOW_BROWSER_WORKER_ID','local')),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Print a credential-free startup plan without changing process settings.')
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--mode', choices=['development', 'production'], required=True)
    parser.add_argument('--direct', choices=['0', '1'], required=True)
    parser.add_argument('--comments', choices=['0', '1'], required=True)
    parser.add_argument('--reconciliation', choices=['0', '1'], required=True)
    parser.add_argument('--web-origin', default='http://127.0.0.1:8766')
    parser.add_argument('--browser-worker-id',default=os.environ.get('WORKFLOW_BROWSER_WORKER_ID','local'))
    args = parser.parse_args()
    print(json.dumps(runtime_settings(args.root, {
        'WORKFLOW_MODE': args.mode,
        'WORKFLOW_DEV_DIRECT_PUBLISH': args.direct,
        'COMMENT_AUTOMATION_ENABLED': args.comments,
        'PUBLISH_RECONCILIATION_ENABLED': args.reconciliation,
        'WORKFLOW_AUTH_REQUIRED': os.environ.get('WORKFLOW_AUTH_REQUIRED', ''),
        'WORKFLOW_WEB_ORIGIN': args.web_origin,
        'WORKFLOW_BROWSER_WORKER_ID': args.browser_worker_id,
    })))
