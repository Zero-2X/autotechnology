import json
from pathlib import Path

import jsonschema
import pytest

from modules.operations.runtime import development_direct_publish_enabled, runtime_settings, workflow_mode


def test_browser_worker_identity_is_validated_in_startup_plan(tmp_path):
    assert runtime_settings(tmp_path,{'WORKFLOW_BROWSER_WORKER_ID':'node-a'})['browser_worker_id']=='node-a'
    with pytest.raises(ValueError,match='WORKFLOW_BROWSER_WORKER_ID'):
        runtime_settings(tmp_path,{'WORKFLOW_BROWSER_WORKER_ID':'bad node'})


@pytest.mark.parametrize('flag', ['1', 'true', 'yes', 'TRUE', '0', ''])
def test_production_never_enables_development_direct(tmp_path, flag):
    config = runtime_settings(tmp_path, {'WORKFLOW_MODE': 'production', 'WORKFLOW_DEV_DIRECT_PUBLISH': flag})
    assert config['development_direct_publish'] is False
    assert config['comment_automation_enabled'] is False
    assert config['publish_reconciliation_enabled'] is False


def test_explicit_development_and_legacy_defaults(tmp_path):
    assert workflow_mode({}) == 'development'
    assert development_direct_publish_enabled({}) is False
    assert development_direct_publish_enabled({'WORKFLOW_DEV_DIRECT_PUBLISH': 'true'}) is True
    assert development_direct_publish_enabled({'WORKFLOW_DEV_DIRECT_PUBLISH': '1'}, job_mode='production') is False
    assert development_direct_publish_enabled({'WORKFLOW_MODE': 'production', 'WORKFLOW_DEV_DIRECT_PUBLISH': '1'}, job_mode='development') is False
    with pytest.raises(ValueError):
        development_direct_publish_enabled({}, job_mode='prod')
    with pytest.raises(ValueError, match='WORKFLOW_MODE'):
        runtime_settings(tmp_path, {'WORKFLOW_MODE': 'prod'})
    with pytest.raises(ValueError, match='WORKFLOW_MODE'):
        development_direct_publish_enabled({'WORKFLOW_MODE': 'prod'}, job_mode='production')


def test_runtime_contract_and_redaction(tmp_path):
    env = {'WORKFLOW_MODE': 'production', 'OPENAI_API_KEY': 'fixture-secret', 'MODEL_BASE_URL': 'https://fixture.invalid/private', 'COMMENT_AUTOMATION_ENABLED': '1'}
    config = runtime_settings(tmp_path, env)
    schema = json.loads((Path(__file__).resolve().parents[3] / 'packages/contracts/jsonschema/workflow-runtime.schema.json').read_text())
    jsonschema.validate(config, schema)
    assert config['comment_automation_enabled'] is True
    assert config['publish_reconciliation_enabled'] is False
    assert 'fixture' not in json.dumps(config)
    assert str(tmp_path) not in json.dumps(config)
    assert runtime_settings(tmp_path / 'another', env)['workspace_id'] != config['workspace_id']
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**config, 'development_direct_publish': True}, schema)
