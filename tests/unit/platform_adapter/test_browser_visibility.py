import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from jsonschema import Draft202012Validator, ValidationError

from adapters.platform_browser.visibility import visibility_request
from adapters.platform_browser.youtube import youtube_options
from adapters.platform_browser.operator import launch_platform_session, BrowserLaunchError
from adapters.xiaohongshu.operator import launch_operator_session


@pytest.mark.parametrize('options', [None, [], 'PUBLIC', False, {}, {'visibility': []},
    {'visibility': 'PRIVATE', 'made_for_kids': 'false'}, {'visibility': 'public', 'made_for_kids': False},
    {'visibility': 'PUBLIC', 'made_for_kids': False, 'schedule': 'tomorrow'}])
def test_malformed_youtube_choices_are_readable_validation_errors(options):
    with pytest.raises(ValueError, match='YouTube'):
        youtube_options({'youtube_options': options})


@pytest.mark.parametrize('visibility', ['PRIVATE', 'UNLISTED', 'PUBLIC'])
def test_supported_choices_survive_validation_without_defaulting(visibility):
    content = {'youtube_options': {'visibility': visibility, 'made_for_kids': False}}
    assert youtube_options(content) == content['youtube_options']
    check = visibility_request('YouTube', content)
    assert check == {'requested': visibility, 'observed': None, 'verified': False, 'scope': 'composer_only'}


@pytest.mark.parametrize('platform', ['抖音', 'TikTok', 'X', 'LinkedIn', '小红书'])
def test_unimplemented_choices_are_rejected_and_defaults_are_not_public(platform):
    check = visibility_request(platform, {})
    assert check['requested'] == 'PLATFORM_DEFAULT' and check['observed'] is None and not check['verified']
    for field in ('visibility', 'privacy_status', 'privacy_level', 'privacyStatus', 'browser_options', 'youtube_options'):
        with pytest.raises(ValueError):
            visibility_request(platform, {field: 'PRIVATE'})


@pytest.mark.parametrize('platform', ['YouTube', 'X', '小红书'])
def test_invalid_choices_do_not_start_processes_or_create_jobs(tmp_path, monkeypatch, platform):
    spawn = Mock()
    monkeypatch.setattr('adapters.platform_browser.operator.subprocess.Popen', spawn)
    content = {'title': 't', 'body': 'b', 'youtube_options': {'visibility': [], 'made_for_kids': False}}
    with pytest.raises((ValueError, BrowserLaunchError)):
        if platform == '小红书':
            launch_operator_session('acct', target='publish', content=content, root=tmp_path)
        else:
            launch_platform_session(platform, 'acct', target='publish', content=content, root=tmp_path)
    spawn.assert_not_called()
    assert not (tmp_path / '.local').exists()


def test_visibility_check_contract_does_not_allow_unknown_to_claim_verification():
    root = Path(__file__).resolve().parents[3]
    schema = json.loads((root / 'packages/contracts/jsonschema/browser-visibility-check.schema.json').read_text())
    validator = Draft202012Validator(schema)
    check = visibility_request('X', {})
    validator.validate(check)
    with pytest.raises(ValidationError):
        validator.validate({**check, 'verified': True})
    with pytest.raises(ValidationError):
        validator.validate({**check, 'requested': 'PRIVATE', 'observed': 'PUBLIC', 'verified': True})
