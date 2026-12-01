import importlib.util
import json
from pathlib import Path
import sqlite3

import pytest

from modules.iam.infrastructure.console_auth import ConsoleAuthError, ConsoleAuthStore, csrf_for, SESSION_SECONDS

PASSWORD = 'synthetic fixture password only'


@pytest.fixture
def store(tmp_path):
    clock = [1000.0]
    value = ConsoleAuthStore(tmp_path / 'auth.sqlite3', clock=lambda: clock[0])
    value.create_user('owner', PASSWORD, ['owner'])
    value.test_clock = clock
    return value


def test_session_persists_restart_without_plaintext_storage(store):
    login = store.login('OWNER', PASSWORD, peer='fixture')
    token = login['session_token']
    reopened = ConsoleAuthStore(store.path, clock=store.clock)
    assert reopened.session(token)['user']['username'] == 'owner'
    assert reopened.session(token)['csrf_token'] == csrf_for(token)
    assert reopened.session(token + 'x') is None
    public = json.dumps(reopened.list_users())
    assert 'password_hash' not in public and 'session_token' not in public
    with sqlite3.connect(store.path) as db:
        dump = '\n'.join(db.iterdump())
        assert db.execute('PRAGMA user_version').fetchone()[0] == 1
    assert PASSWORD not in dump
    assert token not in dump
    assert login['csrf_token'] not in dump
    assert 'pbkdf2_sha256$600000$' in dump


def test_logout_and_expiry_revoke_sessions(store):
    first = store.login('owner', PASSWORD, peer='fixture')['session_token']
    second = store.login('owner', PASSWORD, peer='fixture')['session_token']
    assert first != second
    store.logout(first)
    assert store.session(first) is None
    assert store.session(second)
    store.test_clock[0] += SESSION_SECONDS
    assert store.session(second) is None


@pytest.mark.parametrize('change', [{'roles': ['reviewer']}, {'active': False}, {'password': 'replacement synthetic password'}])
def test_user_changes_revoke_all_previous_sessions_and_survive_restart(store, change):
    store.create_user('person', PASSWORD, ['editor'])
    tokens = [store.login('person', PASSWORD, peer='fixture')['session_token'] for _ in range(2)]
    store.update_user('person', **change)
    reopened = ConsoleAuthStore(store.path, clock=store.clock)
    assert all(reopened.session(token) is None for token in tokens)
    if change.get('active') is False:
        with pytest.raises(ConsoleAuthError, match='用户名或密码'):
            reopened.login('person', PASSWORD, peer='fixture')
    else:
        logged = reopened.login('person', change.get('password', PASSWORD), peer='fixture')
        assert logged['user']['roles'] == change.get('roles', ['editor'])


@pytest.mark.parametrize('change', [{'active': False}, {'roles': ['editor']}])
def test_last_active_owner_cannot_be_removed(store, change):
    with pytest.raises(ConsoleAuthError) as exc:
        store.update_user('owner', **change)
    assert exc.value.code == 'LAST_OWNER_REQUIRED'
    store.create_user('second-owner', PASSWORD, ['owner'])
    store.update_user('owner', **change)


def test_unknown_and_wrong_password_are_indistinguishable_and_limited(store):
    messages = []
    for username in ('owner', 'missing'):
        for _ in range(8):
            with pytest.raises(ConsoleAuthError) as error:
                store.login(username, 'incorrect', peer='fixture')
            messages.append((error.value.code, str(error.value), error.value.status))
        with pytest.raises(ConsoleAuthError) as error:
            store.login(username, PASSWORD, peer='fixture')
        assert error.value.code == 'LOGIN_RATE_LIMITED'
    assert len(set(messages)) == 1
    store.test_clock[0] += 301
    assert store.login('owner', PASSWORD, peer='fixture')['user']['username'] == 'owner'


def test_peer_limit_covers_rotating_usernames(store):
    for index in range(30):
        with pytest.raises(ConsoleAuthError):
            store.login(f'unknown-{index}', 'incorrect', peer='fixture')
    with pytest.raises(ConsoleAuthError) as error:
        store.login('owner', PASSWORD, peer='fixture')
    assert error.value.code == 'LOGIN_RATE_LIMITED'


def test_roles_usernames_and_first_owner_validation(tmp_path):
    store = ConsoleAuthStore(tmp_path / 'auth.sqlite3')
    with pytest.raises(ConsoleAuthError) as error:
        store.create_user('editor', PASSWORD, ['editor'])
    assert error.value.code == 'INITIAL_OWNER_REQUIRED'
    for username, roles in [('x', ['owner']), ('../owner', ['owner']), ('owner', ['admin']), ('owner', []), ('owner', 'owner')]:
        with pytest.raises(ConsoleAuthError):
            store.create_user(username, PASSWORD, roles)
    for password in ('short', 'x' * 129):
        with pytest.raises(ConsoleAuthError):
            store.create_user('owner', password, ['owner'])
    store.create_user('owner', PASSWORD, ['owner'])
    with pytest.raises(ConsoleAuthError) as error:
        store.create_user('OWNER', PASSWORD, ['owner'])
    assert error.value.code == 'USERNAME_EXISTS'


def test_newer_schema_is_not_silently_downgraded(tmp_path):
    path = tmp_path / 'auth.sqlite3'
    with sqlite3.connect(path) as db:
        db.execute('PRAGMA user_version=2')
    with pytest.raises(ConsoleAuthError) as error:
        ConsoleAuthStore(path)
    assert error.value.code == 'AUTH_SCHEMA_UNSUPPORTED'


def test_cli_uses_hidden_input_and_only_prints_public_identity(tmp_path, monkeypatch, capsys):
    path = Path(__file__).resolve().parents[3] / 'scripts/manage-console-users.py'
    spec = importlib.util.spec_from_file_location('manage_console_users', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'getpass', lambda _: PASSWORD)
    assert module.main(['--database', str(tmp_path / 'auth.sqlite3'), 'create', 'owner', '--roles', 'owner']) == 0
    output = capsys.readouterr()
    assert json.loads(output.out)['username'] == 'owner'
    assert PASSWORD not in output.out + output.err
    assert 'password_hash' not in output.out
