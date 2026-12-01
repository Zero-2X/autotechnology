"""Private filesystem StoragePort with durable metadata and immutable keys.

This is a byte-store adapter, not a media retention policy. Application code
must protect references and retention before invoking delete(). No cleanup is
scheduled by constructing or reading this store.
"""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
from collections.abc import Mapping
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from .storage import (
    MAX_STORAGE_KEY_BYTES, PRIVATE_ACCESS_POLICY, StoredObject,
    StorageAccessError, StorageConflictError, StorageNotFoundError,
    _validate_org_id, _validate_object_key,
)


CHUNK_BYTES=1024*1024


def _file_identity(stat):
    return stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns


class _StagedLocalFile:
    """A temporary file owned by a single LocalStorage staging context."""
    def __init__(self,storage,temporary,digest,size,source,source_identity):
        self.storage,self.temporary,self.digest,self.size=storage,temporary,digest,size
        self.source,self.source_identity=source,source_identity
        self.temporary_identity=_file_identity(temporary.stat())
        self.active=True

    @property
    def content_hash(self):return self.digest

    def validate(self):
        if not self.active:raise StorageConflictError('staged file is no longer active')
        temporary=self.storage._guard(self.temporary)
        if _file_identity(temporary.stat())!=self.temporary_identity or _file_identity(self.source.stat())!=self.source_identity:
            raise StorageConflictError('source or staged file changed before object commit')

    def commit(self,org_id,object_key,*,content_type='application/octet-stream',metadata=None,idempotency_key=None):
        self.validate()
        self.storage._reference(org_id,object_key)
        content_type,encoded=self.storage._metadata(content_type,metadata)
        temporary=self.storage._guard(self.temporary)
        result=self.storage._put_staged(org_id,object_key,temporary,self.digest,self.size,content_type,encoded,idempotency_key)
        self.active=False
        return result


class LocalStorage:
    def __init__(self,root,*,bucket_name='workspace-media',namespace_prefix='tenant',max_object_bytes=4*1024**3,initialize=True):
        if not isinstance(bucket_name,str) or not re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]',bucket_name):
            raise StorageAccessError('local bucket name is invalid')
        self.bucket_name=bucket_name
        self.namespace_prefix=_validate_org_id(namespace_prefix)
        if type(max_object_bytes) is not int or max_object_bytes<1:
            raise ValueError('max_object_bytes must be a positive integer')
        self.max_object_bytes=max_object_bytes
        root=Path(root).absolute()
        for part in (root,*root.parents):
            if part.is_symlink() or getattr(part,'is_junction',lambda:False)():
                raise StorageAccessError('storage root must not traverse a link or junction')
        self.root=root.resolve()
        self.initialize=initialize
        if initialize:self.root.mkdir(parents=True,exist_ok=True)
        self.database=self.root/'objects.sqlite3'
        if not initialize and not self.database.is_file():raise StorageNotFoundError('local storage metadata is missing')
        with self._db(write=initialize) as db:
            version=db.execute('PRAGMA user_version').fetchone()[0]
            if version not in ((0,1) if initialize else (1,)):raise StorageConflictError('unsupported local storage schema')
            if version==0:
                db.execute('''CREATE TABLE local_storage_objects(
                    storage_object_ref TEXT PRIMARY KEY,org_id TEXT NOT NULL,object_key TEXT NOT NULL,
                    content_hash TEXT NOT NULL,size_bytes INTEGER NOT NULL CHECK(size_bytes>=0),
                    content_type TEXT NOT NULL,metadata_json TEXT NOT NULL,
                    state TEXT NOT NULL CHECK(state IN ('active','deleted')),UNIQUE(org_id,object_key))''')
                db.execute('''CREATE TABLE local_storage_commands(
                    org_id TEXT NOT NULL,idempotency_key TEXT NOT NULL,request_hash TEXT NOT NULL,
                    storage_object_ref TEXT NOT NULL,PRIMARY KEY(org_id,idempotency_key))''')
                db.execute('PRAGMA user_version=1')

    def _guard(self,path):
        path=Path(path).absolute()
        if not path.is_relative_to(self.root):raise StorageAccessError('storage path is outside root')
        for part in (path,*path.parents):
            if part.is_symlink() or getattr(part,'is_junction',lambda:False)():
                raise StorageAccessError('storage path must not traverse a link or junction')
            if part.is_file() and part.stat().st_nlink!=1:
                raise StorageAccessError('storage files must not be hard-linked outside their owned path')
            if part==self.root:break
        if not path.resolve().is_relative_to(self.root):raise StorageAccessError('storage path escaped root')
        return path

    def _connect(self):
        self._guard(self.database)
        for suffix in ('-journal','-wal','-shm'):
            self._guard(self.database.with_name(self.database.name+suffix))
        db=sqlite3.connect(self.database if self.initialize else self.database.as_uri()+'?mode=rw',uri=not self.initialize,timeout=30);db.row_factory=sqlite3.Row
        return db

    @contextmanager
    def _db(self,*,write=False):
        db=self._connect()
        try:
            if write:db.execute('BEGIN IMMEDIATE')
            yield db
            if write:db.commit()
        except Exception:
            db.rollback();raise
        finally:db.close()

    def _reference(self,org_id,object_key):
        tenant,key=_validate_org_id(org_id),_validate_object_key(object_key)
        path=f'{self.namespace_prefix}/{tenant}/{key}'
        if len(path.encode('utf-8'))>MAX_STORAGE_KEY_BYTES:
            raise StorageAccessError('storage key exceeds the UTF-8 byte limit')
        return f'private://{self.bucket_name}/{path}'

    def _key(self,org_id,reference):
        tenant=_validate_org_id(org_id)
        prefix=f'private://{self.bucket_name}/{self.namespace_prefix}/{tenant}/'
        if not isinstance(reference,str) or not reference.startswith(prefix):
            raise StorageAccessError('storage object is outside the tenant namespace')
        key=reference[len(prefix):]
        if self._reference(tenant,key)!=reference:raise StorageAccessError('invalid storage object reference')
        return key

    def _blob(self,reference):
        digest=sha256(reference.encode('utf-8')).hexdigest()
        return self._guard(self.root/'objects'/digest[:2]/digest)

    @staticmethod
    def _metadata(content_type,metadata):
        if not isinstance(content_type,str) or not content_type.strip() or len(content_type)>200 or not content_type.isascii() or any(ord(c)<32 or ord(c)==127 for c in content_type):
            raise StorageAccessError('content_type must be non-empty short text')
        value={} if metadata is None else metadata
        if not isinstance(value,Mapping) or len(value)>64:
            raise StorageAccessError('metadata must be a bounded string mapping')
        if any(not isinstance(k,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',k) or not isinstance(v,str) or len(v)>4096 or any(c in v for c in '\r\n\x00') for k,v in value.items()):
            raise StorageAccessError('metadata must contain bounded safe strings')
        return content_type,json.dumps(dict(value),ensure_ascii=False,sort_keys=True,separators=(',',':'))

    @staticmethod
    def _record(row):
        return StoredObject(org_id=row['org_id'],object_key=row['object_key'],storage_object_ref=row['storage_object_ref'],
            content_hash=row['content_hash'],size_bytes=row['size_bytes'],content_type=row['content_type'],
            access_policy=PRIVATE_ACCESS_POLICY,metadata=json.loads(row['metadata_json']))

    def _stage(self,stream,*,reservation_guard=None):
        temporary=None;output=None
        try:
            with reservation_guard if reservation_guard is not None else nullcontext():
                directory=self._guard(self.root/'incoming');directory.mkdir(exist_ok=True)
                output=tempfile.NamedTemporaryFile(dir=directory,prefix='object-',suffix='.part',delete=False)
                temporary=Path(output.name)
            with output:
                temporary=Path(output.name);digest=sha256();size=0
                while chunk:=stream.read(CHUNK_BYTES):
                    if not isinstance(chunk,bytes):raise TypeError('object stream must yield bytes')
                    size+=len(chunk)
                    if size>self.max_object_bytes:raise StorageAccessError('object exceeds configured size limit')
                    digest.update(chunk);output.write(chunk)
                output.flush();os.fsync(output.fileno())
            return temporary,digest.hexdigest(),size
        except Exception:
            if output is not None and not output.closed:output.close()
            if temporary is not None:self._guard(temporary).unlink(missing_ok=True)
            raise

    def _put_staged(self,tenant,key,temporary,digest,size,content_type,metadata_json,idempotency_key):
        reference=self._reference(tenant,key)
        if idempotency_key is not None and (not isinstance(idempotency_key,str) or not idempotency_key.strip() or len(idempotency_key)>200):
            raise StorageAccessError('idempotency_key must be non-empty short text')
        request_hash=sha256(json.dumps([key,digest,size,content_type,metadata_json],ensure_ascii=False).encode()).hexdigest()
        with self._db(write=True) as db:
            if idempotency_key is not None:
                command=db.execute('SELECT * FROM local_storage_commands WHERE org_id=? AND idempotency_key=?',(tenant,idempotency_key)).fetchone()
                if command is not None and (command['request_hash']!=request_hash or command['storage_object_ref']!=reference):
                    raise StorageConflictError('idempotency key reused with a different payload')
            existing=db.execute('SELECT * FROM local_storage_objects WHERE storage_object_ref=?',(reference,)).fetchone()
            if self._permanently_purged(db, reference):
                raise StorageConflictError('permanently purged object identities cannot be reused')
            if existing is not None and (existing['content_hash'],existing['size_bytes'],existing['content_type'],existing['metadata_json'])!=(digest,size,content_type,metadata_json):
                raise StorageConflictError('immutable object key already belongs to different content or metadata')
            target=self._blob(reference)
            target.parent.mkdir(parents=True,exist_ok=True);self._guard(target)
            if target.exists():
                # A previous metadata commit may have failed after the rename.
                # Adopt only an exact, independently verified orphan blob.
                with target.open('rb') as stream:actual=sha256_stream(stream)
                if actual!=(digest,size):raise StorageConflictError('existing object bytes failed integrity verification')
            elif existing is not None and existing['state']=='active':
                raise StorageNotFoundError('active object bytes are missing; explicit repair is required')
            else:os.replace(self._guard(temporary),self._guard(target))
            db.execute("INSERT INTO local_storage_objects VALUES(?,?,?,?,?,?,?,'active') ON CONFLICT(storage_object_ref) DO UPDATE SET state='active'",
                (reference,tenant,key,digest,size,content_type,metadata_json))
            if idempotency_key is not None:
                db.execute('INSERT INTO local_storage_commands VALUES(?,?,?,?) ON CONFLICT(org_id,idempotency_key) DO NOTHING',(tenant,idempotency_key,request_hash,reference))
            row=db.execute('SELECT * FROM local_storage_objects WHERE storage_object_ref=?',(reference,)).fetchone()
            return self._record(row)

    def put(self,org_id,object_key,content,*,content_type='application/octet-stream',metadata=None,idempotency_key=None,expected_sha256=None):
        if not isinstance(content,bytes):raise TypeError('content must be bytes')
        return self.put_stream(org_id,object_key,io.BytesIO(content),content_type=content_type,metadata=metadata,idempotency_key=idempotency_key,expected_sha256=expected_sha256)

    def put_stream(self,org_id,object_key,stream,*,content_type='application/octet-stream',metadata=None,idempotency_key=None,expected_sha256=None):
        self._reference(org_id,object_key)
        content_type,encoded=self._metadata(content_type,metadata)
        if expected_sha256 is not None and (not isinstance(expected_sha256,str) or not re.fullmatch('[0-9a-f]{64}',expected_sha256)):
            raise StorageConflictError('expected content hash must be a SHA-256 digest')
        temporary,digest,size=self._stage(stream)
        try:
            if expected_sha256 is not None and expected_sha256!=digest:
                raise StorageConflictError('staged bytes do not match the expected content hash')
            return self._put_staged(org_id,object_key,temporary,digest,size,content_type,encoded,idempotency_key)
        finally:self._guard(temporary).unlink(missing_ok=True)

    def put_file(self,org_id,object_key,path,**kwargs):
        path=Path(path)
        before=path.stat()
        class StableFile:
            def __init__(self,stream):self.stream=stream
            def read(self,size):
                chunk=self.stream.read(size)
                if not chunk:
                    after=path.stat()
                    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
                        raise StorageConflictError('source file changed during object import')
                return chunk
        with path.open('rb') as stream:return self.put_stream(org_id,object_key,StableFile(stream),**kwargs)

    @contextmanager
    def stage_file(self,path,*,expected_sha256=None,reservation_guard=None):
        """Stream a stable file before a short catalog commit; never publish it yet."""
        if expected_sha256 is not None and (not isinstance(expected_sha256,str) or not re.fullmatch('[0-9a-f]{64}',expected_sha256)):
            raise StorageConflictError('expected content hash must be a SHA-256 digest')
        path=Path(path);before=_file_identity(path.stat())
        class StableFile:
            def __init__(self,stream):self.stream=stream
            def read(self,size):
                chunk=self.stream.read(size)
                if not chunk and _file_identity(path.stat())!=before:
                    raise StorageConflictError('source file changed during object import')
                return chunk
        with path.open('rb') as stream:temporary,digest,size=self._stage(StableFile(stream),reservation_guard=reservation_guard)
        staged=None
        try:
            if expected_sha256 is not None and digest!=expected_sha256:
                raise StorageConflictError('staged bytes do not match the expected content hash')
            staged=_StagedLocalFile(self,temporary,digest,size,path,before)
            yield staged
        finally:
            if staged is not None:staged.active=False
            self._guard(temporary).unlink(missing_ok=True)

    def head(self,org_id,storage_object_ref):
        self._key(org_id,storage_object_ref)
        with self._db() as db:
            row=db.execute("SELECT * FROM local_storage_objects WHERE storage_object_ref=? AND org_id=? AND state='active'",(storage_object_ref,org_id)).fetchone()
        if row is None:raise StorageNotFoundError('storage object was not found')
        path=self._blob(storage_object_ref)
        if not path.is_file():raise StorageNotFoundError('storage object bytes were not found')
        if path.stat().st_size!=row['size_bytes']:raise StorageConflictError('object size failed integrity verification')
        return self._record(row)

    def get_path(self,org_id,storage_object_ref):
        record=self.head(org_id,storage_object_ref);path=self._blob(storage_object_ref)
        with path.open('rb') as stream:actual=sha256_stream(stream)
        if actual!=(record.content_hash,record.size_bytes):raise StorageConflictError('object bytes failed integrity verification')
        return path

    def get(self,org_id,storage_object_ref):
        # Use open_object() for large video/audio files; this compatibility
        # method follows StoragePort's existing in-memory bytes contract.
        with self.open_object(org_id,storage_object_ref) as stream:return stream.read()

    @contextmanager
    def open_object(self,org_id,storage_object_ref):
        record=self.head(org_id,storage_object_ref);path=self._blob(storage_object_ref)
        with path.open('rb') as stream:
            if sha256_stream(stream)!=(record.content_hash,record.size_bytes):
                raise StorageConflictError('object bytes failed integrity verification')
            stream.seek(0);yield stream

    def delete(self,org_id,storage_object_ref):
        self._key(org_id,storage_object_ref)
        with self._db(write=True) as db:
            row=db.execute("SELECT * FROM local_storage_objects WHERE storage_object_ref=? AND org_id=? AND state='active'",(storage_object_ref,org_id)).fetchone()
            if row is None:raise StorageNotFoundError('storage object was not found')
            path=self._blob(storage_object_ref)
            if path.exists():
                with path.open('rb') as stream:actual=sha256_stream(stream)
                if actual!=(row['content_hash'],row['size_bytes']):
                    raise StorageConflictError('refusing to delete an object with changed bytes')
                self._guard(path).unlink()
            # Keep the immutable identity and command hash after deletion.
            db.execute("UPDATE local_storage_objects SET state='deleted' WHERE storage_object_ref=?",(storage_object_ref,))

    @staticmethod
    def _permanently_purged(db, reference):
        present = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='local_storage_permanent_purges'").fetchone()
        return present is not None and db.execute(
            'SELECT 1 FROM local_storage_permanent_purges WHERE storage_object_ref=?', (reference,),
        ).fetchone() is not None

    def _purge_record(self, db, org_id, reference, expected_key, digest, size, content_type):
        if self._key(org_id, reference) != expected_key:
            raise StorageConflictError('purge target does not match the registered object key')
        row = db.execute('SELECT * FROM local_storage_objects WHERE org_id=? AND storage_object_ref=?',
                         (org_id, reference)).fetchone()
        if row is None or (row['object_key'], row['content_hash'], row['size_bytes'], row['content_type']) != (
            expected_key, digest, size, content_type,
        ):
            raise StorageConflictError('purge target metadata changed')
        return row

    def purge_verified(self, org_id, reference, *, expected_key, digest, size, content_type):
        """Finish an already-journaled application purge. The tombstone commits first."""
        expected = digest, size
        with self._db(write=True) as db:
            row = self._purge_record(db, org_id, reference, expected_key, digest, size, content_type)
            if row['state'] == 'active':
                path = self._blob(reference)
                with path.open('rb') as stream:
                    if sha256_stream(stream) != expected:
                        raise StorageConflictError('purge target bytes changed')
                db.execute("UPDATE local_storage_objects SET state='deleted' WHERE org_id=? AND storage_object_ref=?",
                           (org_id, reference))
                db.execute('''CREATE TABLE IF NOT EXISTS local_storage_permanent_purges(
                    storage_object_ref TEXT PRIMARY KEY NOT NULL REFERENCES local_storage_objects(storage_object_ref))''')
                db.execute('INSERT INTO local_storage_permanent_purges VALUES(?)', (reference,))
        with self._db(write=True) as db:
            row = self._purge_record(db, org_id, reference, expected_key, digest, size, content_type)
            path = self._blob(reference)
            if row['state'] != 'deleted' or not self._permanently_purged(db, reference):
                raise StorageConflictError('purge tombstone is missing')
            if path.exists():
                with path.open('rb') as stream:
                    identity = _file_identity(os.fstat(stream.fileno()))
                    if sha256_stream(stream) != expected:
                        raise StorageConflictError('purge target bytes changed')
                if _file_identity(self._guard(path).stat()) != identity:
                    raise StorageConflictError('purge target file changed during verification')
                path.unlink()

    def verify_purged(self, org_id, reference, *, expected_key, digest, size, content_type):
        with self._db() as db:
            row = self._purge_record(db, org_id, reference, expected_key, digest, size, content_type)
            if row['state'] != 'deleted' or not self._permanently_purged(db, reference) or self._blob(reference).exists():
                raise StorageConflictError('purged object tombstone or byte absence could not be verified')

    def list(self,org_id):
        _validate_org_id(org_id)
        with self._db() as db:
            return tuple(self._record(r) for r in db.execute("SELECT * FROM local_storage_objects WHERE org_id=? AND state='active' ORDER BY object_key",(org_id,)))

    def public_url(self,storage_object_ref):
        raise StorageAccessError('local objects have no public URL; authorize a private download')


def sha256_stream(stream):
    digest=sha256();size=0
    while chunk:=stream.read(CHUNK_BYTES):digest.update(chunk);size+=len(chunk)
    return digest.hexdigest(),size
