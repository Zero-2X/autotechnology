"""Public contracts stay independent; local providers retain conservative behavior."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from packages.contracts.workspace_persistence import WORKSPACE_DATABASE_TABLES
from packages.local_state.json_records import update_json
from modules.operations.browser_scheduler import BrowserScheduler
from modules.operations.browser_recovery import BrowserRecovery
from modules.operations.policy import OperationsPolicyStore


ROOT = Path(__file__).resolve().parents[2]


def test_contract_imports_do_not_load_business_services_or_adapters():
    code = """
import importlib,sys
for name in ('workspace_persistence','browser_state','workspace_identity','content_studio','knowledge_errors','rights_errors',
             'model_calls','source_errors','source_rights_errors','source_library_errors','source_json'):
    importlib.import_module('packages.contracts.'+name)
for name in ('packages.local_state.json_records','packages.local_state.processes'):
    importlib.import_module(name)
assert not any(n.split('.')[0] in {'modules','adapters','infra','apps'} for n in sys.modules)
"""
    result = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_shared_backup_contract_is_unchanged_and_immutable():
    payload = json.dumps({k: sorted(v) for k, v in sorted(WORKSPACE_DATABASE_TABLES.items())},
                         sort_keys=True, separators=(',', ':'))
    assert sha256(payload.encode()).hexdigest() == '70d0df7080d9659aaf2159d82cc31f111ffa58df9bc329be538882078bd7f176'
    with pytest.raises(TypeError):
        WORKSPACE_DATABASE_TABLES['authentication.sqlite3'] = frozenset({'sessions'})
    with pytest.raises(AttributeError):
        WORKSPACE_DATABASE_TABLES['source-library.sqlite3'].add('credentials')


def test_process_identity_port_is_persisted_without_calling_default_provider(tmp_path, monkeypatch):
    import packages.local_state.processes as provider
    monkeypatch.setattr(provider.psutil, 'Process', lambda *a: pytest.fail('default process provider called'))
    identity = {'runner_pid': 999, 'runner_created_at': 123.0}
    service = BrowserScheduler(tmp_path/'resources.db', identify_process=lambda: identity)
    lease = service.acquire(platform='X', account_id='fixture', worker='local', request_key='fixture', config=None)
    assert service.handoff_owner(lease) == identity


@pytest.mark.parametrize('runtime,expected', [('running','launch_pending'), ('unknown','launch_unknown'), ('stopped','launch_unknown')])
def test_recovery_process_port_never_turns_an_unbound_claim_into_a_retry(runtime, expected):
    row = {'content_id':'fixture','platform':'X','account_id':'account','job_id':None,
           'state':'dispatching','result':{},'owner':{'fixture':True}}
    store = SimpleNamespace(list_records=lambda:[row], can_retry=lambda row:False)
    calls = []
    def probe(owner):
        calls.append(owner)
        return runtime
    records = BrowserRecovery(store, None, None, process_status=probe).refresh()
    assert calls == [{'fixture':True}]
    assert records[0]['status'] == expected and not records[0]['retryable']


def test_policy_writer_port_retains_atomic_revision_and_failure_semantics(tmp_path):
    path = tmp_path/'policy.json'
    calls = []
    def writer(destination, change):
        calls.append(destination)
        return update_json(destination, change)
    store = OperationsPolicyStore(path, write_json=writer)
    store.update_stop(paused=True, reason='Synthetic injected persistence')
    assert calls == [path] and store.get()['emergency_stop']
    before = path.read_bytes()
    def failed(destination, change):
        raise OSError('Synthetic storage unavailable')
    broken = OperationsPolicyStore(path, write_json=failed)
    with pytest.raises(ValueError):
        broken.update_stop(paused=False)
    assert path.read_bytes() == before


def test_extracted_boundaries_remain_under_the_strict_architecture_gate():
    from scripts.check_architecture import check_architecture
    completed = {'modules/media/workspace_references.py','modules/operations/browser_scheduler.py',
                 'modules/operations/browser_recovery.py','modules/operations/policy.py',
                 'modules/content_studio/impact_tracking.py','modules/qa/cross_locale.py',
                 'modules/support/context.py','modules/support/knowledge_evidence.py'}
    assert not [e for e in check_architecture() if e.split(':', 1)[0] in completed]


def test_source_and_grounding_domains_do_not_construct_concrete_services_on_import():
    code = """
import modules.content_studio.source_library,modules.topic.grounding,sys
forbidden=('modules.provenance.','modules.knowledge.','apps.','adapters.')
assert not any(n.startswith(forbidden) for n in sys.modules), [n for n in sys.modules if n.startswith(forbidden)]
"""
    result = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_application_composition_retains_one_connection_and_lock(tmp_path):
    from apps.workspace_services import create_source_library, create_topic_grounding
    from modules.knowledge import KnowledgeService
    library = create_source_library(tmp_path/'source-library.sqlite3')
    try:
        assert library.connection is library.sources.connection
        assert library.lock is library.sources.lock is library.rights._lock is library.guard._lock
        knowledge = KnowledgeService(connection=library.connection)
        grounding = create_topic_grounding(object(), library, knowledge)
        assert grounding.knowledge is knowledge
        assert knowledge.connection is library.connection and knowledge._lock is library.lock
        assert library.connection.execute("SELECT name FROM sqlite_master WHERE name='claims'").fetchone()
    finally:
        library.close()


def test_uncomposed_services_do_not_silently_discover_dependencies(tmp_path):
    from modules.content_studio.source_library import ContentSourceLibrary
    from modules.topic.grounding import TopicGroundingService
    with pytest.raises(TypeError):
        ContentSourceLibrary(tmp_path/'must-not-exist.db')
    with pytest.raises(TypeError):
        TopicGroundingService(object(), object())
    assert not (tmp_path/'must-not-exist.db').exists()


def test_missing_reply_ports_cannot_call_model_or_authorize_sending():
    from modules.support.reply_service import generate_reply_draft
    calls = []
    result = generate_reply_draft({'message':'Jev是什么？','knowledge':'Jev 输出类型受约束，仍需按业务样本验证。'},
                                  generate=lambda **kw: calls.append(kw))
    assert not calls and result['requires_human']
    assert result['fallback_reason'] == 'SUPPORT_INPUT_GATEWAY_UNAVAILABLE'
