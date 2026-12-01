"""Local process identity provider. Owner: team/foundation. No browser dependency."""
from __future__ import annotations
import os

try:
    import psutil
except ImportError:
    psutil = None


def runtime_identity(pid: int | None = None) -> dict:
    pid = os.getpid() if pid is None else pid
    if psutil is None:
        return {}
    try:
        return {'runner_pid': pid, 'runner_created_at': psutil.Process(pid).create_time()}
    except (psutil.Error, OSError):
        return {}


def process_state(record: dict) -> str:
    pid, created = record.get('runner_pid'), record.get('runner_created_at')
    if psutil is None or type(pid) is not int or not isinstance(created, (int, float)):
        return 'unknown'
    try:
        process = psutil.Process(pid)
        if abs(process.create_time() - created) > .01 or not process.is_running():
            return 'stopped'
        return 'running'
    except psutil.NoSuchProcess:
        return 'stopped'
    except (psutil.Error, OSError):
        return 'unknown'
