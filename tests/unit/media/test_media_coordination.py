"""The first participating media-reference writers share one OS lock."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
import base64
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import threading

import pytest

from apps.media_workspace import WorkspaceMedia
from packages.local_state.media_coordination import media_reference_guard


PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrZkAAAAASUVORK5CYII=')
URI='data:image/png;base64,'+base64.b64encode(PNG).decode()


def test_nested_guard_is_reentrant_on_the_same_thread(tmp_path):
    local=tmp_path/'.local'
    with media_reference_guard(local):
        with media_reference_guard(local):
            assert (local/'media-reference-coordination.lock').is_file()


def test_guard_excludes_other_process_until_release(tmp_path):
    entered=threading.Event()
    def writer():
        with media_reference_guard(tmp_path/'.local'):entered.set()
    code=('import sys\nfrom packages.local_state.media_coordination import media_reference_guard\n'
          'with media_reference_guard(sys.argv[1]):\n print("ready",flush=True)\n sys.stdin.readline()\n')
    process=subprocess.Popen([sys.executable,'-c',code,str(tmp_path/'.local')],cwd=Path(__file__).resolve().parents[3],
                             stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        try:
            ready=pool.submit(process.stdout.readline)
            assert ready.result(timeout=15).strip()=='ready'
            future=pool.submit(writer)
            assert not entered.wait(.3)
            process.stdin.write('\n');process.stdin.flush()
            future.result(timeout=10)
            assert process.wait(timeout=10)==0 and entered.is_set()
        finally:
            if process.poll() is None:process.terminate();process.wait(timeout=10)


def test_process_exit_releases_guard(tmp_path):
    local=tmp_path/'.local'
    code=('import sys\nfrom packages.local_state.media_coordination import media_reference_guard\n'
          'with media_reference_guard(sys.argv[1]):\n print("ready",flush=True)\n sys.stdin.readline()\n')
    process=subprocess.Popen([sys.executable,'-c',code,str(local)],cwd=Path(__file__).resolve().parents[3],
                             stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            assert pool.submit(process.stdout.readline).result(timeout=15).strip()=='ready'
            process.terminate();process.wait(timeout=10)
            with media_reference_guard(local):pass
        finally:
            if process.poll() is None:process.terminate();process.wait(timeout=10)


def test_catalog_registration_waits_for_guard_without_writing(tmp_path):
    service=WorkspaceMedia(tmp_path);local=tmp_path/'.local';started=threading.Event()
    def writer():
        started.set()
        return service.register_image(URI,{},actor_id='fixture')
    with ThreadPoolExecutor(max_workers=1) as pool:
        with media_reference_guard(local):
            future=pool.submit(writer)
            assert started.wait(5)
            with pytest.raises(FutureTimeout):future.result(timeout=.3)
            assert not service.catalog.path.exists()
        record=future.result(timeout=10)
    assert service.catalog.verified_path(record['id']).read_bytes()==PNG


def test_console_state_writer_waits_for_same_guard(tmp_path,monkeypatch):
    import apps.api.main as api
    local=tmp_path/'.local';monkeypatch.setattr(api,'CONSOLE_STATE_PATH',local/'workflow-state.json')
    state={'tasks':[],'accounts':[],'contents':[],'inbox':[],'settings':{}};started=threading.Event()
    def writer():
        started.set()
        return api._replace_console_state(state,None)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with media_reference_guard(local):
            future=pool.submit(writer)
            assert started.wait(5)
            with pytest.raises(FutureTimeout):future.result(timeout=.3)
            assert not api.CONSOLE_STATE_PATH.exists()
        result=future.result(timeout=10)
    assert result['revision'] and api.CONSOLE_STATE_PATH.exists()


def test_direct_draft_revision_writer_waits_for_guard(tmp_path):
    from modules.content_studio.draft_revisions import DraftRevisionStore
    local=tmp_path/'.local';store=DraftRevisionStore(local/'draft-revisions.sqlite3')
    started=threading.Event()
    def writer():
        started.set()
        with store.transition(None,{'contents':[{'id':'draft'}]},actor_id='fixture'):pass
    with ThreadPoolExecutor(max_workers=1) as pool:
        with media_reference_guard(local):
            future=pool.submit(writer);assert started.wait(5)
            with pytest.raises(FutureTimeout):future.result(timeout=.3)
            assert not store.path.exists()
        future.result(timeout=10)
    assert len(store.list_revisions('draft'))==1


def test_publish_queue_writer_waits_for_guard(tmp_path):
    from modules.operations.content_queue import ContentQueue
    local=tmp_path/'.local';queue=ContentQueue(local/'content-publish-queue.sqlite3')
    started=threading.Event()
    def writer():
        started.set()
        return queue.add({'id':'draft','status':'draft','variants':[{'platform':'X'}]},'X')
    with ThreadPoolExecutor(max_workers=1) as pool:
        with media_reference_guard(local):
            future=pool.submit(writer);assert started.wait(5)
            with pytest.raises(FutureTimeout):future.result(timeout=.3)
        identity=future.result(timeout=10)
    assert queue.rows()[0]['id']==identity


def test_generation_job_creation_waits_for_guard(tmp_path):
    from modules.content_studio.jobs import GenerationJobs
    local=tmp_path/'.local'
    jobs=GenerationJobs(local/'content-generation.sqlite3',lambda command:{'variants':[{'platform':p} for p in command['platforms']]})
    started=threading.Event()
    def writer():
        started.set()
        return jobs.create({'platforms':['X']},'fixture','topic')
    with ThreadPoolExecutor(max_workers=1) as pool:
        with media_reference_guard(local):
            future=pool.submit(writer);assert started.wait(5)
            with pytest.raises(FutureTimeout):future.result(timeout=.3)
        result=future.result(timeout=10)
    jobs._thread.join(10)
    assert not jobs._thread.is_alive()
    assert jobs.get(result['id'])['status']=='completed'


def test_coordination_rejects_hardlinked_lock(tmp_path):
    local=tmp_path/'.local';local.mkdir()
    original=tmp_path/'outside';original.write_bytes(b'fixture')
    os.link(original,local/'media-reference-coordination.lock')
    with pytest.raises(OSError):
        with media_reference_guard(local):pass
    assert original.read_bytes()==b'fixture'


def test_large_file_staging_does_not_hold_reference_guard(tmp_path,monkeypatch):
    from infra.foundation.local_storage import LocalStorage
    from modules.operations.content_queue import ContentQueue
    root=tmp_path;local=root/'.local';source=local/'generated-media/video.mp4';source.parent.mkdir(parents=True)
    source.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'synthetic-video')
    queue=ContentQueue(local/'content-publish-queue.sqlite3')
    started=threading.Event();release=threading.Event();original=LocalStorage._stage
    def slow_stage(self,stream,**kwargs):
        class SlowStream:
            def read(self,size):
                started.set()
                assert release.wait(10)
                return stream.read(size)
        return original(self,SlowStream(),**kwargs)
    monkeypatch.setattr(LocalStorage,'_stage',slow_stage)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future=pool.submit(WorkspaceMedia(root).capture_native,{'version_id':'v1'},source,actor_id='fixture')
        try:
            assert started.wait(5)
            assert list((local/'media-objects/incoming').glob('*.part'))
            # This real queue mutation must finish while the media copy is paused.
            identity=queue.add({'id':'draft','status':'draft','variants':[{'platform':'X'}]},'X')
            assert identity and not future.done()
        finally:release.set()
        result=future.result(timeout=10)
    assert result['media_registration']['status']=='registered'


def test_source_changed_after_staging_cannot_be_committed(tmp_path,monkeypatch):
    from infra.foundation.local_storage import LocalStorage
    root=tmp_path;local=root/'.local';source=local/'generated-media/video.mp4';source.parent.mkdir(parents=True)
    source.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'original')
    ready=threading.Event();release=threading.Event();original=LocalStorage.stage_file
    @contextmanager
    def notify_stage(self,*args,**kwargs):
        with original(self,*args,**kwargs) as staged:
            ready.set()
            assert release.wait(10)
            yield staged
    monkeypatch.setattr(LocalStorage,'stage_file',notify_stage)
    service=WorkspaceMedia(root)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future=pool.submit(service.capture_native,{'version_id':'v1'},source,actor_id='fixture')
        try:
            assert ready.wait(10)
            source.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'changed-and-longer')
        finally:release.set()
        result=future.result(timeout=10)
    assert result['media_registration']['status']=='failed'
    assert not service.catalog.path.exists()
    assert not list((local/'media-objects/incoming').glob('*.part'))
    retry=service.capture_native({'version_id':'v1'},source,actor_id='fixture')
    assert retry['media_registration']['status']=='registered'
    assert service.catalog.verified_path(retry['media_object_id']).read_bytes()==source.read_bytes()


def test_failed_first_commit_leaves_readable_empty_catalog_and_can_retry(tmp_path,monkeypatch):
    from infra.foundation.local_storage import LocalStorage
    root=tmp_path;local=root/'.local';source=local/'generated-media/video.mp4';source.parent.mkdir(parents=True)
    source.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'fixture')
    service=WorkspaceMedia(root);original=LocalStorage._put_staged;attempts=[]
    def fail_once(self,*args,**kwargs):
        attempts.append(True)
        if len(attempts)==1:raise OSError('synthetic storage failure')
        return original(self,*args,**kwargs)
    monkeypatch.setattr(LocalStorage,'_put_staged',fail_once)
    failed=service.capture_native({'version_id':'v1'},source,actor_id='fixture')
    assert failed['media_registration']['status']=='failed'
    assert service.catalog.list()==[] and source.exists()
    assert not list((local/'media-objects/incoming').glob('*.part'))
    retry=service.capture_native({'version_id':'v1'},source,actor_id='fixture')
    assert retry['media_registration']['status']=='registered'
    assert service.catalog.verified_path(retry['media_object_id']).read_bytes()==source.read_bytes()


def test_identical_file_registrations_are_idempotent_across_threads(tmp_path):
    local=tmp_path/'.local';source=local/'generated-media/video.mp4';source.parent.mkdir(parents=True)
    source.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'fixture')
    service=WorkspaceMedia(tmp_path)
    def register(_):return service.register_file(source,{'version_id':'same'},actor_id='fixture')
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(register,range(3)))
    assert len({row['id'] for row in rows})==1 and service.catalog.summary()['total_assets']==1


def test_retry_adopts_exact_object_after_catalog_transaction_failure(tmp_path,monkeypatch):
    import sqlite3
    from infra.foundation.local_storage import LocalStorage
    from packages.contracts.workspace_identity import LOCAL_ORG_ID
    local=tmp_path/'.local';source=local/'generated-media/video.mp4';source.parent.mkdir(parents=True)
    source.write_bytes(b'\x00\x00\x00\x18ftypisom'+b'fixture')
    service=WorkspaceMedia(tmp_path);original=service.catalog._event;attempts=[]
    def fail_once(*args,**kwargs):
        attempts.append(True)
        if len(attempts)==1:raise sqlite3.OperationalError('synthetic catalog transaction failure')
        return original(*args,**kwargs)
    monkeypatch.setattr(service.catalog,'_event',fail_once)
    failed=service.capture_native({'version_id':'v1'},source,actor_id='fixture')
    assert failed['media_registration']['status']=='failed' and service.catalog.list()==[]
    assert len(LocalStorage(local/'media-objects',initialize=False).list(str(LOCAL_ORG_ID)))==1
    retry=service.capture_native({'version_id':'v1'},source,actor_id='fixture')
    assert retry['media_registration']['status']=='registered'
    assert service.catalog.summary()['total_assets']==1
    assert service.catalog.verified_path(retry['media_object_id']).read_bytes()==source.read_bytes()
