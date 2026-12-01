"""Cross-process coordination for participating media-reference writers.

This is a building block, not proof that every reference writer participates.
No cleanup operation is authorized by acquiring this lock.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import threading
from uuid import uuid4

from packages.local_state.json_records import state_lock, update_json


_thread_state=threading.local()


class MediaCoordinationError(OSError):
    """The coordination path is unsafe or unavailable."""


def _check(path):
    path=Path(path).absolute()
    for part in (path,*path.parents):
        if part.is_symlink() or getattr(part,'is_junction',lambda:False)():
            raise MediaCoordinationError('媒体协调路径不能包含链接或目录联接')
        if part.is_file() and part.stat().st_nlink!=1:
            raise MediaCoordinationError('媒体协调路径不能包含硬链接文件')
    return path


@contextmanager
def media_reference_guard(local_dir):
    """Exclusive OS lock, reentrant within a synchronous owning thread.

    Do not hold across an await: unrelated asyncio tasks may share a thread.
    """
    local=_check(local_dir)
    key=os.path.normcase(os.path.abspath(local))
    if getattr(_thread_state,'pid',None)!=os.getpid():
        # A fork must never inherit the parent's in-memory reentrancy claim.
        _thread_state.pid=os.getpid();_thread_state.held={}
    held=getattr(_thread_state,'held',None)
    if held is None:
        held={};_thread_state.held=held
    if key in held:
        held[key]+=1
        try:yield
        finally:held[key]-=1
        return
    base=local/'media-reference-coordination'
    lock=base.with_name(base.name+'.lock')
    _check(lock)
    with state_lock(base):
        _check(lock)
        held[key]=1
        try:yield
        finally:del held[key]


def update_media_reference_json(local_dir, path, change):
    """Commit a workspace record under the media lock, then its record lock."""
    workspace = Path(local_dir).absolute().parent
    path = Path(path).absolute()
    if not path.is_relative_to(workspace) or '..' in path.relative_to(workspace).parts:
        raise MediaCoordinationError('媒体引用记录不属于当前工作区')
    with media_reference_guard(local_dir):
        _check(path)
        _check(path.with_name(path.name + '.lock'))
        return update_json(path, change)


def generated_media_local_dir(path):
    """Identify managed output, including files under its render-cache folders."""
    for directory in Path(path).absolute().parents:
        if directory.name == 'generated-media' and directory.parent.name == '.local':
            return directory.parent
    return None


def write_generated_media_json(path, record):
    local_dir = generated_media_local_dir(path)
    if local_dir is None:
        return update_json(path, lambda _: record)
    return update_media_reference_json(local_dir, path, lambda _: record)


def begin_media_write(local_dir):
    """Register a writer before it can use inputs or create workspace outputs."""
    with media_reference_guard(local_dir):
        directory = _check(Path(local_dir) / 'media-writes')
        directory.mkdir(exist_ok=True)
        marker = directory / (uuid4().hex + '.active')
        with marker.open('x', encoding='ascii') as handle:
            handle.write(str(os.getpid()) + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        return marker


def finish_media_write(marker):
    with media_reference_guard(marker.parent.parent):
        _check(marker).unlink()


def require_media_writes_idle(local_dir):
    directory = _check(Path(local_dir) / 'media-writes')
    if directory.exists() and (not directory.is_dir() or next(directory.iterdir(), None) is not None):
        raise MediaCoordinationError('存在进行中或异常中断的媒体写入，请先核对')


@contextmanager
def media_write_activity(local_dir):
    # Abnormal termination can leave a child encoder alive. Retain the marker
    # when unwinding a BaseException such as KeyboardInterrupt.
    marker = begin_media_write(local_dir)
    try:
        yield
    except Exception:
        finish_media_write(marker)
        raise
    else:
        finish_media_write(marker)


class MediaReferenceLock:
    """Reusable synchronous lock for services sharing a workspace connection."""

    def __init__(self, local_dir: Path):
        self._local_dir = local_dir
        self._active = threading.local()

    def __enter__(self):
        guards = getattr(self._active, 'guards', None)
        if guards is None:
            guards = self._active.guards = []
        guard = media_reference_guard(self._local_dir)
        guard.__enter__()
        guards.append(guard)
        return self

    def __exit__(self, *exc):
        return self._active.guards.pop().__exit__(*exc)
