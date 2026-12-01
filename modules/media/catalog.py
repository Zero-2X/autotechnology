"""Durable media identities, lineage, retention and reversible isolation."""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import time
from typing import Callable, Protocol
from uuid import NAMESPACE_URL, uuid5

from modules.media.workspace_references import RESTORED_PATH_ALIAS
from packages.local_state.json_records import state_lock
from packages.local_state.media_coordination import media_reference_guard


class MediaCatalogError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class ObjectRecord(Protocol):
    storage_object_ref: str
    content_hash: str
    size_bytes: int
    content_type: str


class StagedObject(Protocol):
    content_hash: str
    def validate(self) -> None: ...
    def commit(self,org_id,object_key,**options) -> ObjectRecord: ...


class MediaStorage(Protocol):
    def put(self, org_id, object_key, content, **options) -> ObjectRecord: ...
    def put_file(self, org_id, object_key, path, **options) -> ObjectRecord: ...
    def get_path(self, org_id, reference) -> Path: ...
    def head(self, org_id, reference) -> ObjectRecord: ...
    def stage_file(self,path,*,expected_sha256=None,reservation_guard=None): ...
    def purge_verified(self, org_id, reference, **options) -> None: ...
    def verify_purged(self, org_id, reference, **options) -> None: ...


KINDS = frozenset({'image','video','audio','recording'})
SYSTEM_REASONS = {'video':'video_version','audio':'imported_audio','recording':'imported_recording'}
ALIAS_KINDS = frozenset({'path','identifier','data_uri_sha256','sha256'})
PURGE_GRACE_SECONDS = 7 * 24 * 60 * 60
LIFECYCLE_EVENTS = "'quarantined','restored','purge_started','purged'"
LIFECYCLE_CTE = (
    f'WITH latest_lifecycle AS (SELECT asset_id,MAX(id) AS id FROM media_catalog_events '
    f'WHERE event IN ({LIFECYCLE_EVENTS}) GROUP BY asset_id) '
)
LIFECYCLE_JOIN = ' LEFT JOIN latest_lifecycle l ON l.asset_id=a.id LEFT JOIN media_catalog_events e ON e.id=l.id '


def canonical(value):
    try:
        result = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        raise MediaCatalogError('MEDIA_INVALID', '媒体元数据须为有限 JSON') from None
    if len(result.encode()) > 65536:
        raise MediaCatalogError('MEDIA_INVALID', '媒体元数据过大')
    return result


def text(value, name, limit=200):
    if not isinstance(value, str) or not value.strip() or len(value)>limit or any(ord(c)<32 for c in value):
        raise MediaCatalogError('MEDIA_INVALID', name+'无效')
    return value


def resolved_path(path):
    value=str(path.resolve())
    # Windows may retain the extended prefix when another process holds a byte
    # lock. Compare equivalent names after resolving, without relaxing link checks.
    if os.name=='nt' and value.startswith('\\\\?\\'):
        value='\\\\'+value[8:] if value.startswith('\\\\?\\UNC\\') else value[4:]
    return Path(value)


class MediaCatalog:
    """Single workspace catalog; reads do not initialize stores or migrate files."""
    def __init__(self, root, *, org_id, storage: Callable[[], MediaStorage], clock=time.time):
        root=Path(root).absolute()
        for part in (root,*root.parents):
            if part.is_symlink() or getattr(part,'is_junction',lambda:False)():
                raise MediaCatalogError('MEDIA_PATH_INVALID','媒体目录不能经过链接或联接')
        self.root=resolved_path(root);self.org_id=text(str(org_id),'工作区',128)
        self.path=self.root/'.local/media-catalog.sqlite3'
        self.storage,self.clock=storage,clock
        self._guard(self.path)

    def _guard(self, path):
        path=Path(path).absolute()
        if not path.is_relative_to(self.root):
            raise MediaCatalogError('MEDIA_PATH_INVALID','媒体路径超出工作区')
        for part in (path,*path.parents):
            if part.is_symlink() or getattr(part,'is_junction',lambda:False)():
                raise MediaCatalogError('MEDIA_PATH_INVALID','媒体路径包含链接或目录联接')
            if part.is_file() and part.stat().st_nlink!=1:
                raise MediaCatalogError('MEDIA_PATH_INVALID','媒体路径不能使用硬链接')
            if part==self.root:break
        if not resolved_path(path).is_relative_to(self.root):
            raise MediaCatalogError('MEDIA_PATH_INVALID','媒体路径超出工作区')
        return path

    @contextmanager
    def mutation(self):
        lock=self._guard(self.root/'.local/media-catalog')
        self._guard(lock.with_name(lock.name+'.lock'))
        with media_reference_guard(self.root/'.local'),state_lock(lock):yield

    @contextmanager
    def _db(self, *, write=False):
        self._guard(self.path)
        for suffix in ('-journal','-wal','-shm'):
            self._guard(self.path.with_name(self.path.name+suffix))
        if not self.path.exists() and not write:
            yield None;return
        if write:self.path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path if write else self.path.as_uri()+'?mode=ro', uri=not write, timeout=30)
        db.row_factory=sqlite3.Row
        try:
            db.execute('PRAGMA foreign_keys=ON')
            if write:db.execute('BEGIN IMMEDIATE')
            version=db.execute('PRAGMA user_version').fetchone()[0]
            if version not in ({0,1} if write else {1}):
                raise MediaCatalogError('MEDIA_SCHEMA_INVALID','媒体登记版本不受支持')
            if version==0:
                for sql in (
                    '''CREATE TABLE media_catalog_assets(
                    id TEXT PRIMARY KEY,org_id TEXT NOT NULL,command_key TEXT NOT NULL,request_hash TEXT NOT NULL,
                    object_ref TEXT NOT NULL,content_hash TEXT NOT NULL,size_bytes INTEGER NOT NULL,
                    content_type TEXT NOT NULL,kind TEXT NOT NULL,provenance_json TEXT NOT NULL,
                    created_at REAL NOT NULL,created_by TEXT NOT NULL,UNIQUE(org_id,command_key),UNIQUE(org_id,object_ref))''',
                    '''CREATE TABLE media_catalog_aliases(asset_id TEXT NOT NULL,kind TEXT NOT NULL,value TEXT NOT NULL,
                    PRIMARY KEY(asset_id,kind,value),FOREIGN KEY(asset_id) REFERENCES media_catalog_assets(id))''',
                    '''CREATE TABLE media_catalog_edges(child_id TEXT NOT NULL,parent_id TEXT NOT NULL,
                    PRIMARY KEY(child_id,parent_id),FOREIGN KEY(child_id) REFERENCES media_catalog_assets(id),
                    FOREIGN KEY(parent_id) REFERENCES media_catalog_assets(id))''',
                    '''CREATE TABLE media_catalog_holds(asset_id TEXT NOT NULL,hold_key TEXT NOT NULL,
                    reason TEXT NOT NULL,actor_id TEXT NOT NULL,created_at REAL NOT NULL,system INTEGER NOT NULL,
                    PRIMARY KEY(asset_id,hold_key),FOREIGN KEY(asset_id) REFERENCES media_catalog_assets(id))''',
                    '''CREATE TABLE media_catalog_events(id INTEGER PRIMARY KEY,asset_id TEXT NOT NULL,
                    event TEXT NOT NULL,actor_id TEXT NOT NULL,created_at REAL NOT NULL,details_json TEXT NOT NULL)''',
                    'CREATE INDEX media_catalog_org ON media_catalog_assets(org_id,created_at)',
                    'CREATE INDEX media_catalog_alias ON media_catalog_aliases(kind,value)',
                ):db.execute(sql)
                for action in ('UPDATE','DELETE'):
                    db.execute(f"CREATE TRIGGER media_catalog_events_no_{action.lower()} BEFORE {action} ON media_catalog_events BEGIN SELECT RAISE(ABORT,'media audit is append-only'); END")
                    for table in ('media_catalog_assets','media_catalog_aliases','media_catalog_edges'):
                        db.execute(f"CREATE TRIGGER {table}_no_{action.lower()} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'media identities are immutable'); END")
                db.execute('PRAGMA user_version=1')
                # Keep a valid empty catalog if the first media transaction
                # later fails; registration data still commits atomically.
                db.commit()
                db.execute('BEGIN IMMEDIATE')
            if write:
                db.execute(f'CREATE INDEX IF NOT EXISTS media_catalog_lifecycle ON media_catalog_events(asset_id,id) WHERE event IN ({LIFECYCLE_EVENTS})')
            yield db
            if write:db.commit()
        except Exception:
            if write:db.rollback()
            raise
        finally:db.close()

    def _event(self, db, identity, event, actor, details):
        db.execute('INSERT INTO media_catalog_events(asset_id,event,actor_id,created_at,details_json) VALUES(?,?,?,?,?)',
                   (identity,event,actor,self.clock(),canonical(details)))

    def _owned(self, db, identity):
        row=db.execute('SELECT * FROM media_catalog_assets WHERE id=? AND org_id=?',(identity,self.org_id)).fetchone() if db else None
        if row is None:raise MediaCatalogError('MEDIA_NOT_FOUND','找不到该工作区的媒体')
        return row

    def register(self, *, command_key, kind, content_type, provenance, actor_id, aliases=(), parents=(), content=None, path=None, expected_sha256=None):
        actor=text(actor_id,'操作者');key=text(command_key,'登记键')
        if kind not in KINDS:raise MediaCatalogError('MEDIA_INVALID','媒体类型无效')
        if (content is None)==(path is None):raise MediaCatalogError('MEDIA_INVALID','须提供唯一媒体输入')
        if content is not None and (not isinstance(content,bytes) or not content or len(content)>12*1024*1024):
            raise MediaCatalogError('MEDIA_INVALID','内联媒体须为非空且不超过 12 MB')
        source=None
        if path is not None:
            source=self._guard(path)
            approved=(self.root/'.local/generated-media',self.root/'apps/web-console/src/assets')
            if not any(source.is_relative_to(base) for base in approved) or not source.is_file() or source.stat().st_size<1:
                raise MediaCatalogError('MEDIA_PATH_INVALID','只登记已导入或已生成的工作区素材')
        normalized=[]
        for alias_kind,value in aliases:
            if alias_kind not in ALIAS_KINDS:raise MediaCatalogError('MEDIA_INVALID','媒体关联类型无效')
            normalized.append((alias_kind,text(value,'媒体关联',1200)))
        if source:normalized.append(('path',source.relative_to(self.root).as_posix()))
        normalized=sorted(set(normalized));parent_ids=sorted(set(parents))
        if len(normalized)>32 or len(parent_ids)>32:raise MediaCatalogError('MEDIA_INVALID','媒体关联过多')
        provenance_json=canonical(provenance)
        if not isinstance(provenance,dict):raise MediaCatalogError('MEDIA_INVALID','媒体来源须为对象')
        if expected_sha256 is not None:
            if not isinstance(expected_sha256,str) or len(expected_sha256)!=64 or any(c not in '0123456789abcdef' for c in expected_sha256):
                raise MediaCatalogError('MEDIA_INTEGRITY_FAILED','媒体校验和无效')
            if source is None and sha256(content).hexdigest()!=expected_sha256:
                raise MediaCatalogError('MEDIA_INTEGRITY_FAILED','素材字节与已保存的校验和不一致')
        identity=str(uuid5(NAMESPACE_URL,self.org_id+':media:'+key))
        request_hash=sha256(canonical([kind,content_type,provenance,normalized,parent_ids,expected_sha256]).encode()).hexdigest()
        storage=self.storage()
        @contextmanager
        def checked_stage():
            with storage.stage_file(source,reservation_guard=self.mutation()) as staged:
                if expected_sha256 is not None and staged.content_hash!=expected_sha256:
                    raise MediaCatalogError('MEDIA_INTEGRITY_FAILED','素材字节与已保存的校验和不一致')
                yield staged
        prepared=checked_stage() if source else nullcontext(None)
        with prepared as staged,self.mutation():
            if source:
                self._guard(source)
                staged.validate()
            with self._db(write=True) as db:
                previous=db.execute('SELECT * FROM media_catalog_assets WHERE org_id=? AND command_key=?',(self.org_id,key)).fetchone()
                if previous is not None and previous['request_hash']!=request_hash:
                    raise MediaCatalogError('MEDIA_CONFLICT','登记键已对应不同来源或媒体关联')
                if previous is not None:
                    self.require_active(self._lifecycle(db, identity))
                for parent in parent_ids:
                    self._owned(db,parent)
                    self.require_active(self._lifecycle(db,parent))
                options={'content_type':content_type,'idempotency_key':'media:'+identity}
                if source:
                    obj=staged.commit(self.org_id,'media/'+identity,**options)
                else:
                    if expected_sha256 is not None:options['expected_sha256']=expected_sha256
                    obj=storage.put(self.org_id,'media/'+identity,content,**options)
                if expected_sha256 is not None and expected_sha256!=obj.content_hash:
                    raise MediaCatalogError('MEDIA_INTEGRITY_FAILED','素材字节与已保存的校验和不一致')
                if previous is not None:
                    if (previous['object_ref'],previous['content_hash'],previous['size_bytes'])!=(obj.storage_object_ref,obj.content_hash,obj.size_bytes):
                        raise MediaCatalogError('MEDIA_CONFLICT','已登记的媒体字节发生变化')
                    return self._record(db,previous)
                db.execute('INSERT INTO media_catalog_assets VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                           (identity,self.org_id,key,request_hash,obj.storage_object_ref,obj.content_hash,obj.size_bytes,obj.content_type,kind,provenance_json,self.clock(),actor))
                db.executemany('INSERT INTO media_catalog_aliases VALUES(?,?,?)',[(identity,*a) for a in normalized])
                db.executemany('INSERT INTO media_catalog_edges VALUES(?,?)',[(identity,parent) for parent in parent_ids])
                if kind in SYSTEM_REASONS:
                    reason=SYSTEM_REASONS[kind]
                    db.execute('INSERT INTO media_catalog_holds VALUES(?,?,?,?,?,1)',(identity,reason,reason,actor,self.clock()))
                self._event(db,identity,'registered',actor,{'kind':kind,'content_hash':obj.content_hash})
                return self._record(db,self._owned(db,identity))

    @staticmethod
    def _lifecycle(db, identity):
        event = db.execute(f"SELECT id,event,created_at FROM media_catalog_events WHERE asset_id=? AND event IN ({LIFECYCLE_EVENTS}) ORDER BY id DESC LIMIT 1",
                           (identity,)).fetchone()
        state = {'quarantined': 'quarantined', 'purge_started': 'purging', 'purged': 'purged'}.get(event['event'], 'active') if event else 'active'
        return {'lifecycle_state': state,
                'lifecycle_revision': event['id'] if event else 0,
                'quarantined_at': event['created_at'] if state == 'quarantined' else None}

    @staticmethod
    def require_active(record):
        if record['lifecycle_state'] in {'purging', 'purged'}:
            raise MediaCatalogError('MEDIA_PURGED','媒体正在清除或已永久清除，无法访问')
        if record['lifecycle_state'] != 'active':
            raise MediaCatalogError('MEDIA_QUARANTINED','媒体已隔离，请先恢复后再访问')

    @staticmethod
    def _record(db,row):
        record={k:row[k] for k in ('id','org_id','object_ref','content_hash','size_bytes','content_type','kind','created_at','created_by')}
        record.update(MediaCatalog._lifecycle(db,row['id']))
        try:record['provenance']=json.loads(row['provenance_json'])
        except (ValueError,TypeError,RecursionError):raise MediaCatalogError('MEDIA_SCHEMA_INVALID','媒体来源登记损坏') from None
        if not isinstance(record['provenance'],dict):raise MediaCatalogError('MEDIA_SCHEMA_INVALID','媒体来源登记不完整')
        record['aliases']=[dict(r) for r in db.execute('SELECT kind,value FROM media_catalog_aliases WHERE asset_id=? ORDER BY kind,value',(row['id'],))]
        record['parents']=[r[0] for r in db.execute('SELECT parent_id FROM media_catalog_edges WHERE child_id=? ORDER BY parent_id',(row['id'],))]
        record['children']=[r[0] for r in db.execute('SELECT child_id FROM media_catalog_edges WHERE parent_id=? ORDER BY child_id',(row['id'],))]
        record['holds']=[dict(r) for r in db.execute('SELECT hold_key,reason,actor_id,created_at,system FROM media_catalog_holds WHERE asset_id=? ORDER BY created_at,hold_key',(row['id'],))]
        return record

    def get(self,identity):
        with self._db() as db:return self._record(db,self._owned(db,identity))

    def list(self, *, limit=100, before=None):
        if type(limit) is not int or not 1<=limit<=200:raise MediaCatalogError('MEDIA_INVALID','媒体列表上限无效')
        with self._db() as db:
            if before is None:
                rows=[] if db is None else db.execute('SELECT * FROM media_catalog_assets WHERE org_id=? ORDER BY created_at DESC,id LIMIT ?',(self.org_id,limit))
            else:
                if not isinstance(before,str) or not before or len(before)>100:raise MediaCatalogError('MEDIA_INVALID','媒体分页标识无效')
                anchor=self._owned(db,before)
                rows=db.execute('SELECT * FROM media_catalog_assets WHERE org_id=? AND (created_at<? OR (created_at=? AND id>?)) ORDER BY created_at DESC,id LIMIT ?',
                                (self.org_id,anchor['created_at'],anchor['created_at'],anchor['id'],limit))
            return [self._record(db,r) for r in rows]

    def summary(self):
        with self._db() as db:
            if db is None:return {'total_assets':0,'total_bytes':0}
            row=db.execute("SELECT COUNT(*),COALESCE(SUM(CASE WHEN id NOT IN (SELECT asset_id FROM media_catalog_events WHERE event='purged') THEN size_bytes ELSE 0 END),0) FROM media_catalog_assets WHERE org_id=?",(self.org_id,)).fetchone()
            return {'total_assets':row[0],'total_bytes':row[1]}

    def reference_preview(self,snapshot,recheck,*,limit=2000):
        """Bounded informational snapshot; never grants a cleanup transition."""
        if type(limit) is not int or not 1<=limit<=2000:raise MediaCatalogError('MEDIA_INVALID','预览上限无效')
        with self._db() as db:
            if db is None:
                if recheck().fingerprint!=snapshot.fingerprint or self.path.exists():
                    raise MediaCatalogError('MEDIA_PREVIEW_STALE','引用或媒体登记发生变化，请重新预览')
                return {'items':[],'protected':0,'observed_unmatched':0,'total_bytes':0,'cleanup_authorized':False}
            identity=self.path.stat()
            initial_version=db.execute('PRAGMA data_version').fetchone()[0]
            db.execute('BEGIN')
            rows=db.execute('SELECT * FROM media_catalog_assets WHERE org_id=? ORDER BY created_at DESC,id LIMIT ?',(self.org_id,limit+1)).fetchall()
            if len(rows)>limit:raise MediaCatalogError('MEDIA_PREVIEW_LIMIT','媒体对象超过单次预览上限，请勿据此清理')
            records=[self._record(db,row) for row in rows]
            normalized_paths={os.path.normcase(path) for path in snapshot.paths}
            items=[{'id':row['id'],'kind':row['kind'],'size_bytes':row['size_bytes'],
                    'lifecycle_state':row['lifecycle_state'],
                    'protection_reasons':self.protections(row,snapshot,normalized_paths=normalized_paths)} for row in records]
            db.rollback()
            again=recheck()
            current=self.path.stat()
            if (initial_version!=db.execute('PRAGMA data_version').fetchone()[0] or
                (identity.st_dev,identity.st_ino)!=(current.st_dev,current.st_ino) or
                again.fingerprint!=snapshot.fingerprint):
                raise MediaCatalogError('MEDIA_PREVIEW_STALE','引用或媒体登记发生变化，请重新预览')
            protected=sum(bool(item['protection_reasons']) for item in items)
            return {'items':items,'protected':protected,'observed_unmatched':len(items)-protected,
                    'total_bytes':sum(item['size_bytes'] for item in items),'cleanup_authorized':False}

    def hold(self,identity,*,reason,actor_id):
        reason=text(reason,'保留说明',1000);actor=text(actor_id,'操作者')
        self.get(identity)
        with self.mutation(),self._db(write=True) as db:
            self._owned(db,identity)
            db.execute('INSERT INTO media_catalog_holds VALUES(?,?,?,?,?,0) ON CONFLICT(asset_id,hold_key) DO UPDATE SET reason=excluded.reason',
                       (identity,'operator:'+actor,reason,actor,self.clock()))
            self._event(db,identity,'retained',actor,{'reason':reason})
            return self._record(db,self._owned(db,identity))

    def release_hold(self,identity,*,actor_id):
        actor=text(actor_id,'操作者')
        self.get(identity)
        with self.mutation(),self._db(write=True) as db:
            self._owned(db,identity)
            changed=db.execute('DELETE FROM media_catalog_holds WHERE asset_id=? AND hold_key=? AND system=0',(identity,'operator:'+actor)).rowcount
            if changed:self._event(db,identity,'retention_released',actor,{})
            return self._record(db,self._owned(db,identity))

    def verified_path(self,identity):
        return self.verified_asset(identity)[1]

    def verified_asset(self, identity, *, authorize=None):
        """Authorize and verify the same record before handing off its bytes."""
        record=self.get(identity)
        self.require_active(record)
        if authorize is not None:
            authorize(record)
        return record,self._verified_record_path(record)

    def _verified_record_path(self, record):
        storage=self.storage();obj=storage.head(self.org_id,record['object_ref'])
        if (obj.content_hash,obj.size_bytes,obj.content_type)!=(record['content_hash'],record['size_bytes'],record['content_type']):
            raise MediaCatalogError('MEDIA_INTEGRITY_FAILED','媒体对象与登记信息不一致')
        return storage.get_path(self.org_id,record['object_ref'])

    def _quarantine_preview(self, record, snapshot, *, include_fingerprint=True):
        reasons = self.protections(record, snapshot)
        eligible = record['lifecycle_state'] == 'active' and not reasons
        fingerprint = sha256(canonical([snapshot.fingerprint, record]).encode()).hexdigest() if include_fingerprint else None
        return {'id': record['id'], 'lifecycle_state': record['lifecycle_state'],
                'lifecycle_revision': record['lifecycle_revision'], 'eligible': eligible,
                'protection_reasons': reasons, 'preview_fingerprint': fingerprint}

    def preview_quarantine(self, identity, *, scan):
        with self.mutation():
            return self._quarantine_preview(self.get(identity), scan())

    def quarantine(self, identity, *, expected_preview, scan, actor_id, reason):
        expected_preview = text(expected_preview,'隔离预览指纹',64)
        actor, reason = text(actor_id,'操作者'), text(reason,'隔离说明',1000)
        self.get(identity)
        with self.mutation(), self._db(write=True) as db:
            record = self._record(db, self._owned(db, identity))
            self.require_active(record)
            snapshot = scan()
            preview = self._quarantine_preview(record, snapshot)
            if not preview['eligible']:
                raise MediaCatalogError('MEDIA_PROTECTED','媒体仍有引用或保留，不能隔离')
            if expected_preview != preview['preview_fingerprint']:
                raise MediaCatalogError('MEDIA_PREVIEW_STALE','引用或对象版本已变化，请重新预览')
            self._verified_record_path(record)
            if scan().fingerprint != snapshot.fingerprint:
                raise MediaCatalogError('MEDIA_PREVIEW_STALE','隔离前的引用检查已变化，请重新预览')
            self._event(db,identity,'quarantined',actor,{'reason':reason,'preview_fingerprint':expected_preview})
            return self._record(db,self._owned(db,identity))

    def restore_quarantined(self, identity, *, expected_revision, check_idle, actor_id, reason):
        actor, reason = text(actor_id,'操作者'), text(reason,'恢复说明',1000)
        if type(expected_revision) is not int or expected_revision < 1:
            raise MediaCatalogError('MEDIA_INVALID','请提供当前隔离版本')
        self.get(identity)
        with self.mutation(), self._db(write=True) as db:
            record = self._record(db, self._owned(db, identity))
            if record['lifecycle_state'] != 'quarantined' or record['lifecycle_revision'] != expected_revision:
                raise MediaCatalogError('MEDIA_CONFLICT','当前隔离版本已变化，请刷新后恢复')
            check_idle()
            self._verified_record_path(record)
            self._event(db,identity,'restored',actor,{'reason':reason,'quarantine_revision':expected_revision})
            return self._record(db,self._owned(db,identity))

    def _purge_preview(self, record, snapshot, *, include_fingerprint=True):
        state = record['lifecycle_state']
        available_at = record['quarantined_at'] + PURGE_GRACE_SECONDS if state == 'quarantined' else None
        reasons = self.protections(record, snapshot)
        if state not in {'quarantined', 'purging'}:
            reasons.append('purge_requires_quarantine')
        elif available_at is not None and not self.clock() >= available_at:
            reasons.append('purge_grace_period')
        return {'id': record['id'], 'lifecycle_state': state, 'lifecycle_revision': record['lifecycle_revision'],
                'eligible': not reasons, 'purge_available_at': available_at, 'protection_reasons': reasons,
                'preview_fingerprint': None if reasons or not include_fingerprint else sha256(canonical(['purge', snapshot.fingerprint, record]).encode()).hexdigest()}

    def preview_purge(self, identity, *, scan):
        with self.mutation():
            return self._purge_preview(self.get(identity), scan())

    def cleanup_assessment(self, record, snapshot):
        """Summarize the offline rules without handing out a submission fingerprint."""
        state = record['lifecycle_state']
        if state == 'purged':
            return None
        if state == 'active':
            operation, preview = 'quarantine', self._quarantine_preview(record, snapshot, include_fingerprint=False)
        else:
            operation, preview = 'purge', self._purge_preview(record, snapshot, include_fingerprint=False)
        return {'operation': operation, 'eligible': preview['eligible'], 'blocking_reasons': preview['protection_reasons']}

    def purge_quarantined(self, identity, *, expected_preview, scan, actor_id, reason):
        expected_preview = text(expected_preview, '清除预览指纹', 64)
        actor, reason = text(actor_id, '操作者'), text(reason, '清除说明', 1000)
        self.get(identity)
        with self.mutation():
            with self._db(write=True) as db:
                record = self._record(db, self._owned(db, identity))
                snapshot = scan()
                preview = self._purge_preview(record, snapshot)
                if not preview['eligible']:
                    raise MediaCatalogError('MEDIA_PURGE_BLOCKED', '媒体仍受引用、保留、状态或宽限期保护')
                if expected_preview != preview['preview_fingerprint']:
                    raise MediaCatalogError('MEDIA_PREVIEW_STALE', '引用或对象版本已变化，请重新预览')
                if record['lifecycle_state'] == 'quarantined':
                    self._verified_record_path(record)
                    if scan().fingerprint != snapshot.fingerprint:
                        raise MediaCatalogError('MEDIA_PREVIEW_STALE', '清除前的引用检查已变化，请重新预览')
                    self._event(db, identity, 'purge_started', actor, {
                        'reason': reason, 'quarantine_revision': record['lifecycle_revision'],
                        'preview_fingerprint': expected_preview,
                    })
            # The intent survives faults between the catalog and byte store.
            if scan().fingerprint != snapshot.fingerprint:
                raise MediaCatalogError('MEDIA_PREVIEW_STALE', '清除前的引用检查已变化，请重新预览')
            storage = self.storage()
            options = {'expected_key': 'media/' + identity, 'digest': record['content_hash'],
                       'size': record['size_bytes'], 'content_type': record['content_type']}
            storage.purge_verified(self.org_id, record['object_ref'], **options)
            storage.verify_purged(self.org_id, record['object_ref'], **options)
            with self._db(write=True) as db:
                intent = self._lifecycle(db, identity)
                self._event(db, identity, 'purged', actor, {
                    'reason': reason, 'purge_intent_revision': intent['lifecycle_revision'],
                })
                return self._record(db, self._owned(db, identity))

    def resolve_alias(self,kind,value):
        with self._db() as db:
            if db is None:return []
            query = 'SELECT a.id,x.value FROM media_catalog_assets a JOIN media_catalog_aliases x ON x.asset_id=a.id WHERE a.org_id=? AND x.kind=?'
            if kind == 'path' and os.name == 'nt':
                key = os.path.normcase(value)
                return list(dict.fromkeys(row[0] for row in db.execute(query+' ORDER BY a.created_at,a.id', (self.org_id, kind))
                                          if os.path.normcase(row[1]) == key))
            return [row[0] for row in db.execute(query+' AND x.value=? ORDER BY a.created_at,a.id', (self.org_id,kind,value))]

    def bind_backup_path_aliases(self, bindings):
        """Record old paths on an exclusively owned, unpublished catalog copy."""
        with self._db(write=True) as db:
            db.executemany('INSERT OR IGNORE INTO media_catalog_aliases(asset_id,kind,value) '
                           'SELECT id,?,? FROM media_catalog_assets WHERE org_id=? AND object_ref=?',
                           ((RESTORED_PATH_ALIAS, key, self.org_id, ref) for key, ref in bindings))

    def add_parent(self,identity,parent_id,*,actor_id):
        actor=text(actor_id,'操作者')
        self.get(identity);self.get(parent_id)
        with self.mutation(),self._db(write=True) as db:
            self._owned(db,identity);self._owned(db,parent_id)
            self.require_active(self._lifecycle(db,identity))
            self.require_active(self._lifecycle(db,parent_id))
            cycle=db.execute('WITH RECURSIVE ancestors(id) AS (SELECT ? UNION SELECT e.parent_id FROM media_catalog_edges e JOIN ancestors a ON e.child_id=a.id) SELECT 1 FROM ancestors WHERE id=? LIMIT 1',(parent_id,identity)).fetchone()
            if cycle:raise MediaCatalogError('MEDIA_LINEAGE_CYCLE','媒体派生关系不能形成循环')
            changed=db.execute('INSERT OR IGNORE INTO media_catalog_edges VALUES(?,?)',(identity,parent_id)).rowcount
            if changed:self._event(db,identity,'parent_linked',actor,{'parent_id':parent_id,'verification':'declared_relationship'})

    def protections(self,record,snapshot,*,normalized_paths=None):
        reasons=[]
        if record['holds']:reasons.append('retained')
        if record['children']:reasons.append('derived_reference')
        if record['object_ref'] in snapshot.object_refs:reasons.append('object_reference')
        if record['content_hash'] in snapshot.hashes:reasons.append('content_reference')
        if record['id'] in snapshot.identifiers:reasons.append('asset_reference')
        for alias in record['aliases']:
            kind,value=alias['kind'],alias['value']
            if kind=='path' and os.path.normcase(os.path.abspath(self.root/value)) in (normalized_paths if normalized_paths is not None else {os.path.normcase(p) for p in snapshot.paths}):reasons.append('legacy_path_reference')
            if kind==RESTORED_PATH_ALIAS and value in snapshot.path_digests:reasons.append('legacy_path_reference')
            if kind in {'sha256','data_uri_sha256'} and value in snapshot.hashes:reasons.append('history_reference')
            if kind=='data_uri_sha256' and value in snapshot.redacted_uri_hashes:reasons.append('history_reference')
            if kind=='identifier' and value in snapshot.identifiers:reasons.append('identifier_reference')
        return sorted(set(reasons))
