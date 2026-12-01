import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from modules.operations.capabilities import CapabilityReportError, capability_report
from modules.operations.policy import default_policy


ROOT = Path(__file__).resolve().parents[2]


def fixture_manifest(tmp_path):
    data = json.loads((ROOT / 'docs/platform-capabilities.json').read_text(encoding='utf-8'))
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs/platform-capabilities.json').write_text(json.dumps(data), encoding='utf-8')
    return data


def test_real_catalog_matches_contract_and_never_claims_current_platform_readiness():
    result = capability_report(ROOT)
    schema = json.loads((ROOT / 'packages/contracts/jsonschema/browser-capability-report.schema.json').read_text())
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(result)
    assert len(result['platforms']) == 6
    assert result['transport'] == 'browser'
    assert result['live_probe_performed'] is False
    for row in result['platforms']:
        assert len(row['capabilities']) == 5
        for capability in row['capabilities']:
            assert all(ref['exists'] for ref in capability['implementation_refs'] + capability['test_refs'])
            if row['platform'] != '抖音':
                assert capability['platform_verification'] == 'not_recorded'
    youtube = next(p for p in result['platforms'] if p['platform'] == 'YouTube')
    assert next(c for c in youtube['capabilities'] if c['action'] == 'message_reply')['implementation'] == 'not_implemented'


def test_missing_references_degrade_evidence_without_guessing_success(tmp_path):
    fixture_manifest(tmp_path)
    result = capability_report(tmp_path)
    publish = result['platforms'][0]['capabilities'][1]
    assert publish['implementation'] == 'missing'
    assert publish['test_sources'] == 'missing'
    assert publish['local_verification'] == 'not_recorded'
    assert publish['platform_verification'] == 'not_recorded'
    assert publish['evidence'][0]['reference']['exists'] is False


@pytest.mark.parametrize('reference', ['../outside.md', 'docs/../../outside.md', '.local/profile.py', 'C:/private.md', 'docs/secret.json', 'docs\\outside.md'])
def test_private_or_escaping_references_rejected(tmp_path, reference):
    data = fixture_manifest(tmp_path)
    data['platforms'][0]['capabilities'][0]['implementation_refs'] = [reference]
    (tmp_path / 'docs/platform-capabilities.json').write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(CapabilityReportError, match='平台能力清单无法读取'):
        capability_report(tmp_path)


def test_test_file_presence_is_not_a_recorded_passing_run(tmp_path):
    data = fixture_manifest(tmp_path)
    test_ref = data['platforms'][0]['capabilities'][0]['test_refs'][0]
    path = tmp_path / test_ref
    path.parent.mkdir(parents=True)
    path.write_text('def test_placeholder(): pass')
    cap = capability_report(tmp_path)['platforms'][0]['capabilities'][0]
    assert cap['test_sources'] == 'present'
    assert cap['local_verification'] == 'not_recorded'


def test_missing_or_corrupt_manifest_is_explicit_error(tmp_path):
    with pytest.raises(CapabilityReportError):
        capability_report(tmp_path)
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs/platform-capabilities.json').write_text('{')
    with pytest.raises(CapabilityReportError):
        capability_report(tmp_path)


def operation(report, platform, action):
    row = next(p for p in report['platforms'] if p['platform'] == platform)
    return next(c for c in row['capabilities'] if c['action'] == action)['operation']


def test_switches_do_not_claim_account_readiness_or_enable_missing_features():
    policy = {**default_policy(), 'allow_browser_submit': True, 'allow_browser_reply': True}
    result = capability_report(ROOT, policy=policy, development_direct=True, xhs_reply=True)
    assert operation(result, '抖音', 'publish')['mode'] == 'conditional'
    assert operation(result, 'YouTube', 'comment_reply')['mode'] == 'not_implemented'
    assert operation(result, 'YouTube', 'comment_reply')['requirements'] == []
    for row in result['platforms']:
        assert row['formats'] and row['limitations'] and row['manual_fallback']
        for c in row['capabilities']:
            assert c['operation']['account_evaluated'] is False
            assert c['operation']['grants_permission'] is False


def test_default_flags_distinguish_browser_draft_from_automatic_send():
    result = capability_report(ROOT, policy=default_policy())
    assert operation(result, 'X', 'publish')['mode'] == 'manual_confirmation'
    assert operation(result, '小红书', 'publish')['mode'] == 'manual_confirmation'
    assert operation(result, '小红书', 'comment_reply')['mode'] == 'policy_blocked'
    assert len(operation(result, '小红书', 'comment_reply')['reasons']) == 2
    policy = {**default_policy(), 'allow_browser_submit': True, 'allow_browser_reply': True}
    result = capability_report(ROOT, policy=policy)
    assert operation(result, '小红书', 'publish')['mode'] == 'conditional'
    assert operation(result, 'X', 'publish')['mode'] == 'manual_confirmation'
    assert operation(result, '小红书', 'comment_reply')['mode'] == 'policy_blocked'


def test_manual_and_emergency_policy_override_development_direct():
    policy = {**default_policy(), 'allow_browser_reply': True, 'manual_only_platforms': ['X', 'LinkedIn']}
    result = capability_report(ROOT, policy=policy, development_direct=True)
    assert operation(result, 'X', 'publish')['mode'] == 'policy_blocked'
    assert operation(result, 'X', 'login')['mode'] == 'interactive_login'
    assert operation(result, '抖音', 'publish')['mode'] == 'conditional'
    policy['emergency_stop'] = True
    result = capability_report(ROOT, policy=policy, development_direct=True, xhs_reply=True)
    assert operation(result, '抖音', 'publish')['mode'] == 'policy_blocked'
    assert operation(result, '抖音', 'comment_read')['mode'] == 'policy_blocked'
    assert operation(result, '小红书', 'comment_reply')['mode'] == 'policy_blocked'
    assert operation(result, '小红书', 'comment_read')['mode'] == 'conditional'


def test_missing_implementation_cannot_be_enabled_by_global_flags(tmp_path):
    fixture_manifest(tmp_path)
    result = capability_report(tmp_path, policy=default_policy(), development_direct=True)
    assert operation(result, '抖音', 'publish')['mode'] == 'evidence_missing'
