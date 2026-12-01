"""Manage local console users from the workspace owner's terminal.

Passwords are read with getpass; never pass them on a command line or print them.
"""
from __future__ import annotations

import argparse
from getpass import getpass
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.iam.infrastructure.console_auth import CONSOLE_ROLES, ConsoleAuthError, ConsoleAuthStore


def read_password():
    password = getpass('Password (15-128 characters): ')
    if password != getpass('Confirm password: '):
        raise ConsoleAuthError('PASSWORD_MISMATCH', '两次密码输入不一致')
    return password


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', type=Path, default=ROOT / '.local/console-auth.sqlite3')
    commands = parser.add_subparsers(dest='command', required=True)
    create = commands.add_parser('create')
    create.add_argument('username')
    create.add_argument('--roles', nargs='+', choices=sorted(CONSOLE_ROLES), required=True)
    roles = commands.add_parser('roles')
    roles.add_argument('username')
    roles.add_argument('--roles', nargs='+', choices=sorted(CONSOLE_ROLES), required=True)
    for command in ('password', 'enable', 'disable'):
        commands.add_parser(command).add_argument('username')
    commands.add_parser('list')
    args = parser.parse_args(argv)
    try:
        # Confirm the password before creating a new identity store.
        password = read_password() if args.command in {'create', 'password'} else None
        store = ConsoleAuthStore(args.database)
        if args.command == 'create':
            result = store.create_user(args.username, password, args.roles)
        elif args.command == 'list':
            result = store.list_users()
        elif args.command == 'roles':
            result = store.update_user(args.username, roles=args.roles)
        elif args.command == 'password':
            result = store.update_user(args.username, password=password)
        else:
            result = store.update_user(args.username, active=args.command == 'enable')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except ConsoleAuthError as exc:
        print(f'{exc.code}: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
