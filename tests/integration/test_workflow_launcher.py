"""Execute PowerShell launchers against isolated files and loopback fixtures."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
from threading import Thread

import pytest

from modules.operations.runtime import runtime_settings

ROOT = Path(__file__).resolve().parents[2]
SHELL = shutil.which('pwsh') or shutil.which('powershell')
pytestmark = pytest.mark.skipif(not SHELL, reason='PowerShell required')


@pytest.fixture
def workspace(tmp_path):
    for relative in ('scripts/start-workflow.ps1', 'scripts/start-workflow-production.ps1', 'modules/operations/runtime.py'):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    return tmp_path


def invoke(workspace, args, env=None, wrapper='start-workflow.ps1', suffix=''):
    environment = os.environ.copy()
    for key in ('WORKFLOW_MODE', 'WORKFLOW_DEV_DIRECT_PUBLISH', 'COMMENT_AUTOMATION_ENABLED', 'PUBLISH_RECONCILIATION_ENABLED', 'OPENAI_API_KEY', 'WORKFLOW_AUTH_REQUIRED', 'WORKFLOW_WEB_ORIGIN', 'WORKFLOW_BROWSER_WORKER_ID'):
        environment.pop(key, None)
    environment.update(env or {})
    path = str(workspace / 'scripts' / wrapper).replace("'", "''")
    # A regression must never create or kill a real subprocess/service in tests.
    script = "$ErrorActionPreference='Stop'; function Start-Process {throw 'Unexpected process launch'}; function Stop-Process {throw 'Unexpected process stop'}; "
    script += f"& '{path}' {args}; {suffix}"
    return subprocess.run([SHELL, '-NoProfile', '-NonInteractive', '-Command', script], capture_output=True, text=True, encoding='utf-8', env=environment, timeout=35)


def test_production_preview_ignores_inherited_development_settings_without_writes(workspace):
    result = invoke(workspace, '-CheckOnly -ApiPort 18001 -WebPort 18766', {'WORKFLOW_MODE': 'development', 'WORKFLOW_DEV_DIRECT_PUBLISH': '1', 'COMMENT_AUTOMATION_ENABLED': '1', 'PUBLISH_RECONCILIATION_ENABLED': '1', 'OPENAI_API_KEY': 'synthetic-never-print'}, wrapper='start-workflow-production.ps1', suffix="if ($env:WORKFLOW_MODE -ne 'development' -or $env:WORKFLOW_DEV_DIRECT_PUBLISH -ne '1') {throw 'CheckOnly changed caller settings'}")
    assert result.returncode == 0, result.stderr
    plan = json.loads(result.stdout)
    assert plan['runtime'] == runtime_settings(workspace, {'WORKFLOW_MODE': 'production', 'WORKFLOW_WEB_ORIGIN': 'http://127.0.0.1:18766'})
    assert plan['api_base'] == 'http://127.0.0.1:18001'
    assert 'synthetic-never-print' not in result.stdout + result.stderr
    assert not (workspace / '.local').exists()


@pytest.mark.parametrize('args,expected', [
    ('-CheckOnly', (True, True, True)),
    ('-Mode production -CheckOnly -EnableCommentAutomation', (False, True, False)),
    ('-Mode production -CheckOnly -EnablePublishReconciliation', (False, False, True)),
    ('-Mode development -CheckOnly -EnableCommentAutomation:$false', (True, False, True)),
])
def test_preview_preserves_development_entry_and_explicit_background_options(workspace, args, expected):
    result = invoke(workspace, args)
    assert result.returncode == 0, result.stderr
    config = json.loads(result.stdout)['runtime']
    assert tuple(config[key] for key in ('development_direct_publish', 'comment_automation_enabled', 'publish_reconciliation_enabled')) == expected
    assert not (workspace / '.local').exists()


@pytest.mark.parametrize('args', ['-ApiPort 8000 -WebPort 8000', '-ApiPort 99999', '-Mode typo'])
def test_invalid_launch_configuration_fails_before_writes(workspace, args):
    result = invoke(workspace, args + ' -CheckOnly')
    assert result.returncode != 0
    assert not (workspace / '.local').exists()


@contextmanager
def service(response):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps(response(self.path)).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *args): pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


@pytest.mark.parametrize('mismatch', ['mode', 'workspace_id', 'development_direct_publish', 'comment_automation_enabled', 'schema_version', 'browser_worker_id', 'legacy'])
def test_occupied_api_port_must_match_runtime_before_any_mutation(workspace, mismatch):
    config = runtime_settings(workspace, {'WORKFLOW_MODE': 'production', 'WORKFLOW_WEB_ORIGIN': 'http://127.0.0.1:18766'})
    if mismatch == 'mode': config['mode'] = 'development'
    elif mismatch == 'workspace_id': config['workspace_id'] = '0' * 64
    elif mismatch == 'browser_worker_id': config['browser_worker_id'] = 'another-node'
    elif mismatch == 'schema_version': config['schema_version'] = 0
    elif mismatch == 'legacy': config = {}
    else: config[mismatch] = True
    with service(lambda _: {'data': config}) as api_port:
        result = invoke(workspace, f'-Mode production -ApiPort {api_port} -WebPort 18766')
    assert result.returncode != 0
    assert 'Runtime mismatch' in result.stderr
    assert 'Unexpected process' not in result.stderr
    assert not (workspace / '.local').exists()


def test_web_port_must_match_and_valid_services_reuse_without_process_actions(workspace):
    config = runtime_settings(workspace, {'WORKFLOW_MODE': 'production'})
    # Minimal local build fixture: no real application, content, accounts, or workers.
    build = workspace / 'apps/web-console/scripts/build.mjs'
    build.parent.mkdir(parents=True)
    build.write_text("import{mkdirSync}from'node:fs';import{join}from'node:path';mkdirSync(join(process.argv.at(-1),'assets'),{recursive:true});")
    marker = {'runtime': config, 'api_base': 'http://127.0.0.1:1', 'web_base': ''}
    with service(lambda _: {'data': config}) as api_port, service(lambda _: marker) as web_port:
        config['web_origin'] = f'http://127.0.0.1:{web_port}'
        args = f'-Mode production -ApiPort {api_port} -WebPort {web_port}'
        rejected = invoke(workspace, args)
        assert rejected.returncode != 0
        assert 'address mismatch' in rejected.stderr
        assert not (workspace / '.local').exists()
        marker['api_base'] = f'http://127.0.0.1:{api_port}'
        marker['web_base'] = f'http://127.0.0.1:{web_port}'
        result = invoke(workspace, args)
    assert result.returncode == 0, result.stderr
    output = workspace / '.local/web-console-production-dist'
    assert json.loads((output / 'runtime-config.json').read_text()) == marker
    assert marker['api_base'] in (output / 'assets/runtime-config.js').read_text()
    assert not (workspace / '.local/web-console-dist').exists()
