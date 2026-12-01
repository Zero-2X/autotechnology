"""Conservative, read-only media reference inventory for one workspace.

This collects evidence for a future lifecycle decision; it never deletes or
rewrites files. Callers must still coordinate writers and revalidate this
snapshot immediately before a destructive transition.
"""
from __future__ import annotations

from dataclasses import dataclass
import base64
from functools import cached_property
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3

from packages.contracts.workspace_persistence import WORKSPACE_DATABASE_TABLES as DATABASES
from packages.contracts.placeholder_svg import placeholder_data_uri
from packages.contracts.browser_media import BACKUP_IMAGE_HASHES, checked_image_hashes
from packages.local_state.media_coordination import MediaCoordinationError, require_media_writes_idle


class MediaReferenceError(ValueError):pass


SOURCES={
    'content-generation.sqlite3':{'jobs','batches'},
    'recording-renders.sqlite3':{'jobs','batches'},
    'draft-revisions.sqlite3':{'local_draft_revisions'},
    'content-publish-queue.sqlite3':{'queue'},
    'browser-publish-reservations.sqlite3':{'browser_publish_reservations'},
    'source-library.sqlite3':{'sources','source_snapshots'},
}
JSON_ROOTS=('generated-media','platform-browser-jobs','xhs-jobs','xhs-launches')
HASH=re.compile(r'^[0-9a-fA-F]{64}$')
MEDIA_PATH_KEYS={'video_path','output_path','audio_path','cover_path','image_paths','provenance_path','recording_path','file_path'}
MEDIA_ID_KEYS={'id','object_id','media_object_id','asset_id','asset_ids','manifest_asset_id',
               'version_id','parent_version_id','recording_id','audio_id'}
JSON_COLUMNS={'command','result'}
RESTORED_PATH_ALIAS='restored_path_sha256'


def media_path_digest(path):
    """Hash a local path lexically, without opening or resolving it."""
    return sha256(os.path.normcase(os.path.abspath(path)).encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class BrowserImageReferences:
    receipt: str
    job_id: str
    account_key: str
    hashes: tuple[str, ...]
    paths: tuple[Path, ...] = ()


@dataclass(frozen=True)
class MediaReferenceSnapshot:
    object_refs:frozenset[str]
    paths:frozenset[str]
    hashes:frozenset[str]
    identifiers:frozenset[str]
    manifest:tuple[tuple[str,str],...]
    fingerprint:str
    media_ids:frozenset[str]=frozenset()
    redacted_uri_hashes:frozenset[str]=frozenset()
    browser_images:tuple[BrowserImageReferences, ...]=()

    @cached_property
    def path_digests(self):
        return frozenset(media_path_digest(path) for path in self.paths)


def quoted(identifier):return '"'+identifier.replace('"','""')+'"'


def json_data(value):
    def invalid(constant):raise ValueError('non-finite JSON number')
    return json.loads(value,parse_constant=invalid)


def _reproduces_placeholder(asset, digest, length):
    if asset is None:
        return False
    title, platform = asset.get('alt'), asset.get('platform')
    width, height = asset.get('width'), asset.get('height')
    if (not isinstance(title, str) or len(title) > 36 or not isinstance(platform, str) or len(platform) > 32
            or any(type(value) is not int or not 1 <= value <= 10000 for value in (width, height))):
        return False
    encoded = placeholder_data_uri(title, platform, width, height).encode('utf-8')
    return length == len(encoded) and digest == sha256(encoded).hexdigest()


class WorkspaceMediaReferences:
    def __init__(self,root,*,state_path=None,max_bytes=512*1024**2,max_files=10000,max_rows=100000,max_nodes=1000000):
        root=Path(root).absolute()
        for part in (root,*root.parents):
            if part.is_symlink() or getattr(part,'is_junction',lambda:False)():
                raise MediaReferenceError('工作区引用路径包含链接或目录联接')
        self.root=root.resolve();self.local=self.root/'.local'
        self.state_path=Path(state_path) if state_path else self.local/'workflow-state.json'
        self.max_bytes,self.max_files,self.max_rows,self.max_nodes=max_bytes,max_files,max_rows,max_nodes
        if any(type(n) is not int or n<1 for n in (max_bytes,max_files,max_rows,max_nodes)):
            raise ValueError('reference scan limits must be positive integers')
        self._guard(self.state_path)

    def _guard(self,path):
        path=Path(path).absolute()
        if not path.is_relative_to(self.root):raise MediaReferenceError('引用来源不属于当前工作区')
        for part in (path,*path.parents):
            if part.is_symlink() or getattr(part,'is_junction',lambda:False)():
                raise MediaReferenceError('引用来源包含链接或目录联接，扫描未完成')
            if part.is_file() and part.stat().st_nlink!=1:
                raise MediaReferenceError('引用来源存在硬链接，不能据此判断清理')
            if part==self.root:break
        if not path.resolve().is_relative_to(self.root):raise MediaReferenceError('引用来源超出工作区')
        return path

    def _files(self):
        files=[]
        for name in JSON_ROOTS:
            directory=self._guard(self.local/name)
            if not directory.exists():continue
            if not directory.is_dir():raise MediaReferenceError('媒体引用目录形态不正确')
            pending=[directory]
            while pending:
                current=pending.pop()
                for path in current.iterdir():
                    self._guard(path)
                    if path.is_dir():pending.append(path)
                    elif path.suffix=='.json':files.append(path)
                    if len(files)+len(pending)>self.max_files:raise MediaReferenceError('媒体引用文件数量超过扫描上限')
        return tuple(sorted(files))

    def _browser_image_record(self, path, record):
        """Classify only exact job-local copies or a restored receipt projection."""
        parts = path.relative_to(self.local).parts
        generic = len(parts) == 4 and parts[0] == 'platform-browser-jobs' and parts[-1] == 'job.json'
        xhs_job = len(parts) == 3 and parts[0] == 'xhs-jobs' and parts[-1] == 'job.json'
        xhs_receipt = len(parts) == 2 and parts[0] == 'xhs-launches'
        if not (generic or xhs_job or xhs_receipt) or not isinstance(record, dict):
            return None, None
        job_id = path.stem if xhs_receipt else path.parent.name
        receipt = f'xhs-launches/{job_id}.json' if xhs_job else path.relative_to(self.local).as_posix()
        account = record.get('account_key')
        path_key = None
        copies = ()
        if BACKUP_IMAGE_HASHES in record and not xhs_job:
            values = record[BACKUP_IMAGE_HASHES]
        elif generic and 'image_data_uri_sha256' in record:
            values = record['image_data_uri_sha256']
            path_key, copies = 'image_paths', record.get('image_paths')
        elif xhs_job and 'cover_data_uri_sha256' in record:
            values = [record['cover_data_uri_sha256']]
            path_key, copies = 'cover_path', [record.get('cover_path')]
        else:
            return None, None
        try:
            hashes = checked_image_hashes(values)
        except ValueError as exc:
            raise MediaReferenceError(str(exc)) from exc
        if record.get('job_id') != job_id or not isinstance(account, str) or not account.strip():
            raise MediaReferenceError('浏览器任务配图与回执身份不一致')
        if (not xhs_job and record.get('target') != 'publish') or (generic and record.get('platform') != parts[1]):
            raise MediaReferenceError('浏览器配图引用不属于发布任务')
        if path_key is None:
            return BrowserImageReferences(receipt, job_id, account, hashes), None
        if not isinstance(copies, list) or len(copies) != len(hashes):
            raise MediaReferenceError('浏览器任务配图数量与指纹不一致')
        pattern = r'media/(?:[1-4]/)?cover\.(?:png|jpg|webp)' if generic else r'cover\.(?:png|jpg|webp)'
        paths = []
        for value in copies:
            if not isinstance(value, str) or not Path(value).is_absolute():
                raise MediaReferenceError('浏览器任务配图路径无效')
            candidate = Path(os.path.abspath(value))
            if (not candidate.is_relative_to(path.parent)
                    or not re.fullmatch(pattern, candidate.relative_to(path.parent).as_posix())):
                raise MediaReferenceError('浏览器任务配图超出专用目录')
            paths.append(candidate)
        return BrowserImageReferences(receipt, job_id, account, hashes, tuple(paths)), path_key

    def collect(self, *, require_state=False):
        objects,paths,hashes,identifiers,media_ids,redacted_uri_hashes=set(),set(),set(),set(),set(),set()
        browser_images = []
        manifest=[('workspace',sha256(os.path.normcase(str(self.root)).encode()).hexdigest())]
        connections=[];json_files={};absent=set();database_files={};total_bytes=0;row_count=0;node_count=0

        def budget(size):
            nonlocal total_bytes
            total_bytes+=size
            if total_bytes>self.max_bytes:raise MediaReferenceError('媒体引用数据超过扫描上限；未作清理判断')

        def walk(value,key='',depth=0,*,placeholder=None):
            nonlocal node_count
            node_count+=1
            if node_count>self.max_nodes:raise MediaReferenceError('媒体引用节点超过扫描上限')
            if depth>100:raise MediaReferenceError('媒体引用嵌套过深，扫描未完成')
            if isinstance(value,dict):
                if key in {'data_uri','dataUri'}:
                    digest=value.get('sha256')
                    if not isinstance(digest,str) or not HASH.fullmatch(digest):
                        raise MediaReferenceError('历史素材引用校验和无效')
                    if not _reproduces_placeholder(placeholder, digest.lower(), value.get('bytes')):
                        redacted_uri_hashes.add(digest.lower())
                svg_asset = value if value.get('source') == 'placeholder_svg' and value.get('mime_type') == 'image/svg+xml' else None
                for name,item in value.items():
                    if name=='media_object_id' and item is not None and not isinstance(item,str):
                        raise MediaReferenceError('媒体对象标识格式无效，引用扫描未完成')
                    walk(item,str(name),depth+1,placeholder=svg_asset)
            elif isinstance(value,list):
                for item in value:walk(item,key,depth+1)
            elif isinstance(value,str):
                if value.startswith('private://'):objects.add(value)
                if HASH.fullmatch(value):hashes.add(value.lower())
                if key in {'data_uri','dataUri'} and value.startswith('data:'):
                    hashes.add(sha256(value.encode('utf-8')).hexdigest())
                    if ';base64,' in value:
                        try:hashes.add(sha256(base64.b64decode(value.split(',',1)[1],validate=True)).hexdigest())
                        except ValueError:raise MediaReferenceError('素材内联数据损坏，引用扫描未完成') from None
                if key in MEDIA_PATH_KEYS:
                    if value and not value.startswith(('http://','https://','private://','data:')):
                        path=Path(value)
                        normalized=str(path if path.is_absolute() else self.root/path)
                        # Never stat/resolve an untrusted path (including UNC
                        # paths); reference collection must not contact a share.
                        paths.add(os.path.abspath(os.path.normpath(normalized)))
                if key in MEDIA_ID_KEYS and value:
                    identifiers.add(value)
                    if key=='media_object_id':media_ids.add(value)
                    if key in {'recording_id','audio_id'} and re.fullmatch(r'[A-Za-z0-9_-]{1,100}',value):
                        extension='.mp4' if key=='recording_id' else '.wav'
                        paths.add(str(self.local/'generated-media'/(value+extension)))

        def read_json(path,*,state=False):
            self._guard(path)
            if path.stat().st_size>self.max_bytes-total_bytes:raise MediaReferenceError('媒体引用文件超过扫描上限')
            with path.open('rb') as stream:data=stream.read(self.max_bytes-total_bytes+1)
            budget(len(data))
            try:record=json_data(data)
            except (ValueError,UnicodeError,RecursionError):raise MediaReferenceError('媒体引用 JSON 损坏，扫描未完成') from None
            if state and (not isinstance(record,dict) or not isinstance(record.get('state'),dict)):
                raise MediaReferenceError('工作区快照缺少完整 state，扫描未完成')
            if state and require_state:
                contents = record['state'].get('contents')
                if not isinstance(contents, list) or any(not isinstance(row, dict) for row in contents):
                    raise MediaReferenceError('工作区快照缺少可核验的稿件清单，扫描未完成')
            image_record, path_key = self._browser_image_record(path, record) if not state else (None, None)
            if image_record is not None:
                browser_images.append(image_record)
                hashes.update(image_record.hashes)
            if path_key is not None:
                record = {key: value for key, value in record.items() if key != path_key}
            walk(record);digest=sha256(data).hexdigest();json_files[path]=digest
            manifest.append((str(path.relative_to(self.root)),digest))

        try:
            require_media_writes_idle(self.local)
            initial_files=self._files()
            state_present=self.state_path.exists()
            if require_state and not state_present:
                raise MediaReferenceError('缺少工作区快照，无法核对现有稿件引用')
            if state_present:read_json(self.state_path,state=True)
            else:manifest.append((str(self.state_path.relative_to(self.root)),'absent'))
            for path in initial_files:read_json(path)
            for name,required in SOURCES.items():
                path=self._guard(self.local/name)
                if not path.exists():
                    manifest.append((str(path.relative_to(self.root)),'absent'));absent.add(path);continue
                info=path.stat();database_files[path]=(info.st_dev,info.st_ino)
                for suffix in ('-journal','-wal','-shm'):
                    self._guard(path.with_name(path.name+suffix))
                db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=3)
                connections.append((path,db,None))
                db.execute('PRAGMA query_only=ON')
                version=db.execute('PRAGMA data_version').fetchone()[0]
                db.execute('BEGIN')
                connections[-1]=(path,db,version)
                tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not required<=tables:raise MediaReferenceError('媒体引用数据库结构不完整：'+name)
                digest=sha256()
                # Fixed per-database business allowlist; never inspect unknown
                # tables, login stores, browser profiles or credential files.
                for table in sorted(DATABASES[name]&tables):
                    columns=list(db.execute('PRAGMA table_info('+quoted(table)+')'))
                    digest.update(json.dumps(columns,ensure_ascii=False,separators=(',',':')).encode('utf-8'))
                    primary=[c[1] for c in sorted(columns,key=lambda c:c[5]) if c[5]]
                    order=','.join(quoted(c) for c in primary) if primary else 'rowid'
                    cursor=db.execute('SELECT '+','.join(quoted(c[1]) for c in columns)+' FROM '+quoted(table)+' ORDER BY '+order)
                    digest.update(table.encode())
                    while rows:=cursor.fetchmany(100):
                        for row in rows:
                            row_count+=1
                            if row_count>self.max_rows:raise MediaReferenceError('媒体引用行数超过扫描上限')
                            for column,value in zip(columns,row):
                                if value is None:digest.update(b'N');continue
                                if isinstance(value,bytes):raise MediaReferenceError('引用数据库出现未支持的二进制字段')
                                raw=str(value).encode('utf-8');budget(len(raw));digest.update(str(len(raw)).encode()+b':'+raw)
                                if not isinstance(value,str):continue
                                declared=column[1].endswith('_json') or (name in {'content-generation.sqlite3','recording-renders.sqlite3','content-publish-queue.sqlite3'} and column[1] in JSON_COLUMNS)
                                if declared:
                                    try:parsed=json_data(value)
                                    except (ValueError,RecursionError):raise MediaReferenceError('引用数据库 JSON 字段损坏：'+name) from None
                                    walk(parsed,column[1])
                                elif value.startswith(('{','[')):
                                    try:parsed=json_data(value)
                                    except (ValueError,RecursionError):walk(value,column[1])
                                    else:walk(parsed,column[1])
                                else:walk(value,column[1])
                manifest.append((str(path.relative_to(self.root)),digest.hexdigest()))
            final_files=self._files()
            if state_present!=self.state_path.exists() or initial_files!=final_files or any(path.exists() for path in absent):
                raise MediaReferenceError('引用来源在扫描期间变化，请重新核对')
            for path,digest in json_files.items():
                self._guard(path)
                current=sha256();size=0
                with path.open('rb') as stream:
                    while chunk:=stream.read(1024*1024):
                        size+=len(chunk)
                        if size>self.max_bytes:raise MediaReferenceError('引用文件在扫描期间变化')
                        current.update(chunk)
                if current.hexdigest()!=digest:
                    raise MediaReferenceError('引用文件在扫描期间变化，请重新核对')
            for path,db,version in connections:
                db.rollback()
                self._guard(path)
                info=path.stat()
                if (info.st_dev,info.st_ino)!=database_files[path] or db.execute('PRAGMA data_version').fetchone()[0]!=version:
                    raise MediaReferenceError('引用数据库在扫描期间变化，请重新核对')
            require_media_writes_idle(self.local)
            manifest=tuple(sorted(manifest))
            fingerprint=sha256(json.dumps(manifest,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            return MediaReferenceSnapshot(frozenset(objects),frozenset(paths),frozenset(hashes),frozenset(identifiers),manifest,fingerprint,frozenset(media_ids),frozenset(redacted_uri_hashes),tuple(browser_images))
        except MediaCoordinationError as exc:
            raise MediaReferenceError(str(exc)) from exc
        except (OSError,sqlite3.Error,RecursionError) as exc:
            raise MediaReferenceError('媒体引用读取失败；不能据此判定素材未被使用：'+type(exc).__name__) from None
        finally:
            for path,db,version in connections:db.close()
