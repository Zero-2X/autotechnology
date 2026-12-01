from types import SimpleNamespace

import pytest

from adapters.platform_browser import operator
from adapters.xiaohongshu import operator as xhs


def test_generic_job_is_bound_before_spawn_and_pid_write_failure_keeps_id(tmp_path, monkeypatch):
    bound=[];spawned=[]
    original=operator._write_status
    def write(platform,job,changes,root):
        if changes.get('runner_pid'): raise OSError('synthetic PID disk failure')
        return original(platform,job,changes,root)
    monkeypatch.setattr(operator,'_write_status',write)
    monkeypatch.setattr(operator,'runtime_identity',lambda pid:{'runner_pid':pid,'runner_created_at':1})
    def spawn(*a,**kw):
        assert len(bound)==1
        spawned.append(True)
        return SimpleNamespace(pid=123)
    monkeypatch.setattr(operator.subprocess,'Popen',spawn)
    with pytest.raises(OSError):
        operator.launch_platform_session('X','acct',target='publish',content={'body':'fixture'},root=tmp_path,on_prepared=bound.append)
    assert len(spawned)==1
    assert operator.read_browser_launch_status('X',bound[0],tmp_path)['status']=='browser_starting'


def test_callback_failure_prevents_any_spawn(tmp_path, monkeypatch):
    def forbidden(*a,**kw): raise AssertionError('must not spawn before durable binding')
    monkeypatch.setattr(operator.subprocess,'Popen',forbidden)
    def reject(job): raise ValueError('stale attempt')
    with pytest.raises(ValueError,match='stale attempt'):
        operator.launch_platform_session('X','acct',target='publish',content={'body':'fixture'},root=tmp_path,on_prepared=reject)


def test_xhs_reused_worker_is_bound_before_enqueue(tmp_path, monkeypatch):
    bound=[];queued=[]
    monkeypatch.setattr(xhs,'_existing_profile_pid',lambda profile:123)
    monkeypatch.setattr(xhs,'_session_runner_is_current',lambda *a:True)
    def enqueue(account,command,root):
        assert bound==[command['job_id']]
        queued.append(command)
    monkeypatch.setattr(xhs,'enqueue_command',enqueue)
    xhs.launch_operator_session('acct',target='inbox',root=tmp_path,on_prepared=bound.append)
    assert len(queued)==1
