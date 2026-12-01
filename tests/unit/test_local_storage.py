from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from threading import Barrier
from types import MappingProxyType

import pytest

from infra.foundation.local_storage import LocalStorage, CHUNK_BYTES
from infra.foundation.storage import StorageAccessError, StorageConflictError, StorageNotFoundError


def test_expected_checksum_is_checked_before_key_or_idempotency_commit(tmp_path):
    store=LocalStorage(tmp_path/'objects')
    expected=sha256(b'correct').hexdigest()
    with pytest.raises(StorageConflictError):
        store.put_stream('tenant','video',io.BytesIO(b'changed between checks'),idempotency_key='command',expected_sha256=expected)
    assert store.list('tenant')==()
    record=store.put('tenant','video',b'correct',idempotency_key='command',expected_sha256=expected)
    assert store.get('tenant',record.storage_object_ref)==b'correct'


def test_staged_file_cannot_commit_after_staging_context_or_tampering(tmp_path):
    store=LocalStorage(tmp_path/'objects');source=tmp_path/'source';source.write_bytes(b'original')
    with store.stage_file(source) as staged:
        staged.temporary.write_bytes(b'modified')
        with pytest.raises(StorageConflictError):staged.commit('tenant','video')
    assert store.list('tenant')==()
    assert not list((store.root/'incoming').glob('*.part'))
    with pytest.raises(StorageConflictError):staged.commit('tenant','video')


def test_real_object_restart_preserves_contract_and_tenant_isolation(tmp_path):
    store=LocalStorage(tmp_path/'objects')
    record=store.put('tenant-a','media/video.mp4',b'fixture-video',content_type='video/mp4',
        metadata=MappingProxyType({'source':'synthetic-fixture'}),idempotency_key='upload')
    restored=LocalStorage(tmp_path/'objects')
    assert restored.head('tenant-a',record.storage_object_ref)==record
    assert restored.get('tenant-a',record.storage_object_ref)==b'fixture-video'
    assert restored.list('tenant-a')==(record,) and restored.list('tenant-b')==()
    assert record.content_hash==sha256(b'fixture-video').hexdigest()
    assert record.access_policy=='private' and record.size_bytes==13
    assert restored.put('tenant-a','media/video.mp4',b'fixture-video',content_type='video/mp4',
        metadata={'source':'synthetic-fixture'},idempotency_key='upload')==record
    for operation in (restored.get,restored.head,restored.delete):
        with pytest.raises(StorageAccessError):operation('tenant-b',record.storage_object_ref)
    with pytest.raises(StorageAccessError):restored.public_url(record.storage_object_ref)


def test_streaming_import_never_requests_unbounded_reads(tmp_path):
    data=b'x'*(CHUNK_BYTES*3+123)
    class BoundedStream(io.BytesIO):
        def read(self,size=-1):
            assert 0<size<=CHUNK_BYTES
            return super().read(size)
    store=LocalStorage(tmp_path/'objects')
    record=store.put_stream('tenant','video',BoundedStream(data))
    assert record.size_bytes==len(data) and record.content_hash==sha256(data).hexdigest()
    with store.open_object('tenant',record.storage_object_ref) as stream:
        assert stream.read(31)==data[:31]
    assert store.get_path('tenant',record.storage_object_ref).stat().st_size==len(data)
    assert not list((store.root/'incoming').iterdir())


def test_file_import_does_not_modify_source(tmp_path):
    source=tmp_path/'owned-recording.mp4';source.write_bytes(b'fixture recording')
    store=LocalStorage(tmp_path/'objects')
    record=store.put_file('tenant','recording',source,content_type='video/mp4')
    assert store.get('tenant',record.storage_object_ref)==source.read_bytes()
    assert source.read_bytes()==b'fixture recording'


def test_changed_source_is_rejected_and_temporary_file_removed(tmp_path,monkeypatch):
    source=tmp_path/'recording.mp4';source.write_bytes(b'first')
    store=LocalStorage(tmp_path/'objects');original=store._stage
    def mutate(stream):
        class Changing:
            done=False
            def read(self,size):
                chunk=stream.read(size)
                if not self.done:
                    source.write_bytes(b'mutated source with different size');self.done=True
                return chunk
        return original(Changing())
    monkeypatch.setattr(store,'_stage',mutate)
    with pytest.raises(StorageConflictError,match='source file changed'):
        store.put_file('tenant','recording',source)
    assert store.list('tenant')==() and not list((store.root/'incoming').iterdir())


@pytest.mark.parametrize('change',[{'content':b'different'},{'content_type':'text/plain'},{'metadata':{'source':'changed'}}])
def test_existing_identity_and_command_cannot_be_redefined(tmp_path,change):
    store=LocalStorage(tmp_path/'objects')
    args={'content':b'first','content_type':'video/mp4','metadata':{'source':'fixture'}}
    record=store.put('tenant','same',**args,idempotency_key='upload')
    with pytest.raises(StorageConflictError):store.put('tenant','same',**(args|change),idempotency_key='upload')
    with pytest.raises(StorageConflictError):store.put('tenant','same',**(args|change))
    assert store.get('tenant',record.storage_object_ref)==b'first'


def test_deleted_identity_and_idempotency_survive_restart(tmp_path):
    store=LocalStorage(tmp_path/'objects')
    first=store.put('tenant','same',b'first',idempotency_key='upload')
    store.delete('tenant',first.storage_object_ref)
    restored=LocalStorage(tmp_path/'objects')
    with pytest.raises(StorageNotFoundError):restored.get('tenant',first.storage_object_ref)
    with pytest.raises(StorageNotFoundError):restored.delete('tenant',first.storage_object_ref)
    with pytest.raises(StorageConflictError):restored.put('tenant','same',b'changed')
    with pytest.raises(StorageConflictError):restored.put('tenant','other',b'first',idempotency_key='upload')
    assert restored.put('tenant','same',b'first',idempotency_key='upload')==first
    assert restored.get('tenant',first.storage_object_ref)==b'first'


def test_same_key_competition_is_atomic_across_connections(tmp_path):
    services=[LocalStorage(tmp_path/'objects') for _ in range(4)];barrier=Barrier(4)
    def put(index):
        barrier.wait(timeout=10)
        return services[index].put('tenant','same',b'fixture',idempotency_key='upload')
    with ThreadPoolExecutor(4) as pool:
        records=list(pool.map(put,range(4)))
    assert all(record==records[0] for record in records)
    with sqlite3.connect(services[0].database) as db:
        assert db.execute('SELECT count(*) FROM local_storage_objects').fetchone()[0]==1
        assert db.execute('SELECT count(*) FROM local_storage_commands').fetchone()[0]==1


def test_different_payloads_only_have_one_winner(tmp_path):
    services=[LocalStorage(tmp_path/'objects') for _ in range(4)];barrier=Barrier(4)
    def put(index):
        barrier.wait(timeout=10)
        try:return services[index].put('tenant','same',str(index).encode())
        except StorageConflictError:return None
    with ThreadPoolExecutor(4) as pool:records=[r for r in pool.map(put,range(4)) if r]
    assert len(records)==1
    assert services[0].head('tenant',records[0].storage_object_ref)==records[0]


def test_four_independent_processes_restore_the_same_immutable_object(tmp_path):
    root=tmp_path/'objects';LocalStorage(root)
    source="""
import json,sys
from infra.foundation.local_storage import LocalStorage
s=LocalStorage(sys.argv[1]);r=s.put('tenant','same',b'fixture',idempotency_key='upload')
print(json.dumps(r.as_contract()))
"""
    children=[]
    try:
        for _ in range(4):
            children.append(subprocess.Popen([sys.executable,'-c',source,str(root)],cwd=Path(__file__).resolve().parents[2],
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0))
        records=[]
        for child in children:
            stdout,stderr=child.communicate(timeout=30);assert child.returncode==0,stderr
            records.append(json.loads(stdout))
        assert all(r==records[0] for r in records)
    finally:
        for child in children:
            if child.poll() is None:child.kill()
            child.communicate(timeout=10)
    restored=LocalStorage(root)
    assert restored.get('tenant',records[0]['storage_object_ref'])==b'fixture'


@pytest.mark.parametrize('value',['../escape','/root','a/../escape','a\\escape','a/%2e%2e/key','a?query','a#fragment','a//b','a/./b','e\u0301'])
def test_noncanonical_or_escaping_keys_are_rejected_before_staging(tmp_path,value):
    store=LocalStorage(tmp_path/'objects')
    with pytest.raises(StorageAccessError):store.put('tenant',value,b'fixture')
    assert not (store.root/'incoming').exists()


@pytest.mark.parametrize('value',['../tenant','a/b','a\\b','a b','a%2fb','e\u0301'])
def test_invalid_tenant_cannot_access_any_namespace(tmp_path,value):
    store=LocalStorage(tmp_path/'objects')
    with pytest.raises(StorageAccessError):store.put(value,'same',b'fixture')


def test_oversized_or_broken_stream_cannot_leave_registered_or_temporary_bytes(tmp_path):
    store=LocalStorage(tmp_path/'objects',max_object_bytes=3)
    with pytest.raises(StorageAccessError):store.put('tenant','large',b'four')
    class Broken:
        def read(self,size):raise OSError('fixture read failure')
    with pytest.raises(OSError):store.put_stream('tenant','broken',Broken())
    assert store.list('tenant')==() and not list((store.root/'incoming').iterdir())


@pytest.mark.parametrize('content_type',['image/图片','video/mp4\nX-Forged: yes','text/\tplain','text/plain\x7f'])
def test_invalid_http_content_type_is_rejected_before_staging(tmp_path,content_type):
    store=LocalStorage(tmp_path/'objects')
    with pytest.raises(StorageAccessError):store.put('tenant','same',b'fixture',content_type=content_type)
    assert not (store.root/'incoming').exists()


def test_tampered_bytes_are_not_served_overwritten_or_deleted(tmp_path):
    store=LocalStorage(tmp_path/'objects');record=store.put('tenant','same',b'first')
    path=store.get_path('tenant',record.storage_object_ref);path.write_bytes(b'other')
    with pytest.raises(StorageConflictError):store.get('tenant',record.storage_object_ref)
    with pytest.raises(StorageConflictError):store.put('tenant','same',b'first')
    with pytest.raises(StorageConflictError):store.delete('tenant',record.storage_object_ref)
    assert path.read_bytes()==b'other'


def test_missing_active_bytes_require_explicit_repair(tmp_path):
    store=LocalStorage(tmp_path/'objects');record=store.put('tenant','same',b'fixture')
    store.get_path('tenant',record.storage_object_ref).unlink()
    with pytest.raises(StorageNotFoundError):store.head('tenant',record.storage_object_ref)
    with pytest.raises(StorageNotFoundError):store.put('tenant','same',b'fixture')
    # Explicit deletion retains the identity and permits exact-byte recovery.
    store.delete('tenant',record.storage_object_ref)
    assert store.put('tenant','same',b'fixture')==record


def test_failed_metadata_commit_leaves_only_recoverable_exact_orphan(tmp_path,monkeypatch):
    store=LocalStorage(tmp_path/'objects');connect=store._connect
    class FailedCommit:
        def __init__(self):self.db=connect()
        def execute(self,*args):return self.db.execute(*args)
        def commit(self):raise sqlite3.OperationalError('synthetic commit failure')
        def rollback(self):self.db.rollback()
        def close(self):self.db.close()
    monkeypatch.setattr(store,'_connect',FailedCommit)
    with pytest.raises(sqlite3.OperationalError):store.put('tenant','same',b'fixture',idempotency_key='upload')
    monkeypatch.setattr(store,'_connect',connect)
    assert store.list('tenant')==()
    assert not list((store.root/'incoming').iterdir())
    assert len([p for p in (store.root/'objects').rglob('*') if p.is_file()])==1
    record=store.put('tenant','same',b'fixture',idempotency_key='upload')
    assert store.get('tenant',record.storage_object_ref)==b'fixture'


def test_unknown_schema_is_not_reset(tmp_path):
    root=tmp_path/'objects';store=LocalStorage(root)
    with sqlite3.connect(store.database) as db:db.execute('PRAGMA user_version=99')
    with pytest.raises(StorageConflictError):LocalStorage(root)
    with sqlite3.connect(store.database) as db:assert db.execute('PRAGMA user_version').fetchone()[0]==99


def directory_link(link,target):
    try:link.symlink_to(target,target_is_directory=True)
    except OSError:
        if os.name!='nt':raise
        result=subprocess.run(['cmd','/c','mklink','/J',str(link),str(target)],capture_output=True,text=True)
        assert result.returncode==0,result.stderr


def test_linked_storage_root_is_rejected_before_any_external_write(tmp_path):
    outside=tmp_path/'outside';outside.mkdir();link=tmp_path/'linked-root'
    directory_link(link,outside)
    with pytest.raises(StorageAccessError):LocalStorage(link)
    assert list(outside.iterdir())==[]


def test_object_directory_link_cannot_redirect_put_or_delete(tmp_path):
    store=LocalStorage(tmp_path/'objects');outside=tmp_path/'outside';outside.mkdir()
    directory_link(store.root/'objects',outside)
    with pytest.raises(StorageAccessError):store.put('tenant','same',b'fixture')
    assert store.list('tenant')==() and list(outside.iterdir())==[]
    assert not list((store.root/'incoming').iterdir())


def test_hardlinked_database_is_rejected_without_mutating_source(tmp_path):
    outside=tmp_path/'outside.db';outside.write_bytes(b'untouched source')
    root=tmp_path/'objects';root.mkdir();os.link(outside,root/'objects.sqlite3')
    with pytest.raises(StorageAccessError):LocalStorage(root)
    assert outside.read_bytes()==b'untouched source'


def test_hardlinked_object_is_neither_served_nor_deleted(tmp_path):
    store=LocalStorage(tmp_path/'objects');record=store.put('tenant','same',b'fixture')
    path=store.get_path('tenant',record.storage_object_ref)
    outside=tmp_path/'external-copy';os.link(path,outside)
    with pytest.raises(StorageAccessError):store.get('tenant',record.storage_object_ref)
    with pytest.raises(StorageAccessError):store.delete('tenant',record.storage_object_ref)
    assert outside.read_bytes()==b'fixture'


def test_sqlite_companion_cannot_redirect_writes_outside_store(tmp_path):
    store=LocalStorage(tmp_path/'objects')
    outside=tmp_path/'outside';outside.write_bytes(b'untouched outside bytes')
    os.link(outside,store.database.with_name(store.database.name+'-journal'))
    with pytest.raises(StorageAccessError):store.put('tenant','same',b'fixture')
    assert outside.read_bytes()==b'untouched outside bytes'
    assert not list((store.root/'incoming').iterdir())
