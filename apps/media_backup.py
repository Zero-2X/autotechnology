"""Offline media and linked business/media snapshots into new directories.

Media-only packages exclude business state. Paired packages use the existing A12
backup; neither mode authorizes deletion. Stop all writers before creating one.
"""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
from uuid import uuid4

from apps.media_workspace import WorkspaceMedia
from infra.foundation.local_storage import LocalStorage, sha256_stream
from modules.media.catalog import LIFECYCLE_CTE, LIFECYCLE_JOIN
from packages.contracts.workspace_identity import LOCAL_ORG_ID
from modules.media.workspace_references import RESTORED_PATH_ALIAS, WorkspaceMediaReferences, media_path_digest
from packages.local_state.media_coordination import media_reference_guard, require_media_writes_idle
from modules.operations.offline_backup import create_offline_backup, offline_source_signature, restore_offline_backup


class MediaBackupError(ValueError):
    pass


RECORDING_ALIAS = re.compile(r'\.local/generated-media/(recording-[0-9a-f]{16})\.mp4')
RECORDING_FIELDS = {'recording_id', 'source', 'sha256', 'origin_verified', 'duration_seconds', 'width', 'height', 'audio_present'}
MEDIA_MANIFEST_LIMIT = 20 * 1024 * 1024


def _safe(path):
    path=Path(path).absolute()
    for part in (path,*path.parents):
        if part.is_symlink() or getattr(part,'is_junction',lambda:False)():
            raise MediaBackupError('备份路径不能包含链接或目录联接')
        if part.is_file() and part.stat().st_nlink!=1:
            raise MediaBackupError('备份路径不能包含硬链接文件')
    return path


def _digest(path):
    _safe(path)
    with path.open('rb') as stream:return sha256_stream(stream)


def _check_database(path,expected,*,packaged=False,optional=()):
    _safe(path)
    if not path.is_file():raise MediaBackupError('媒体数据库缺失')
    for suffix in ('-wal','-shm','-journal'):
        companion=_safe(path.with_name(path.name+suffix))
        if packaged and companion.exists():raise MediaBackupError('媒体备份包含未登记的数据库临时文件')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA user_version').fetchone()[0]!=1:
            raise MediaBackupError('媒体数据库损坏或版本不受支持')
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if not expected <= tables <= expected.union(optional) or db.execute('PRAGMA foreign_key_check').fetchone():
            raise MediaBackupError('媒体数据库结构或引用不完整')


def _recording_sidecars(root, db):
    """Keep the fixed import metadata needed by the recording editor."""
    def unique_fields(pairs):
        record = dict(pairs)
        if len(record) != len(pairs):
            raise ValueError('duplicate recording metadata fields')
        return record

    rows = db.execute(LIFECYCLE_CTE + 'SELECT x.value,a.content_hash FROM media_catalog_aliases x '
                      'JOIN media_catalog_assets a ON a.id=x.asset_id' + LIFECYCLE_JOIN +
                      "WHERE x.kind='path' AND a.kind='recording' AND a.content_type='video/mp4' "
                      "AND COALESCE(e.event,'') NOT IN ('purged','purge_started')")
    recordings = {}
    for index, (alias, digest) in enumerate(rows):
        if index >= 100000:
            raise MediaBackupError('实录编辑元数据数量超过限制')
        if isinstance(alias, str) and (match := RECORDING_ALIAS.fullmatch(alias)):
            recordings.setdefault(match[1], set()).add(digest)

    paths = []
    for identity, digests in recordings.items():
        path = _safe(root / '.local/generated-media' / (identity + '.json'))
        if not path.exists():
            continue  # Earlier media packages carried only the recording bytes.
        if not path.is_file():
            raise MediaBackupError('实录编辑元数据路径无效')
        with path.open('rb') as stream:
            raw = stream.read(4097)
        if len(raw) > 4096:
            raise MediaBackupError('实录编辑元数据超过大小限制')
        try:
            record = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_fields)
        except (ValueError, RecursionError) as exc:
            raise MediaBackupError('实录编辑元数据损坏') from exc
        if (not isinstance(record, dict) or set(record) != RECORDING_FIELDS
                or record['recording_id'] != identity or record['source'] != 'operator_recording_import'
                or record['origin_verified'] is not False or type(record['audio_present']) is not bool
                or not isinstance(record['sha256'], str) or record['sha256'] not in digests
                or type(record['duration_seconds']) not in (int, float) or not 2 <= record['duration_seconds'] <= 3600
                or any(type(record[key]) is not int or record[key] < 1 for key in ('width', 'height'))):
            raise MediaBackupError('实录编辑元数据与已登记素材不一致')
        paths.append(path)
    return paths, len(recordings) - len(paths)


def inspect_media_tree(root,*,packaged=False):
    """Verify private objects and editor metadata, then report fixed paths and missing sidecars."""
    root=_safe(root)
    catalog=root/'.local/media-catalog.sqlite3';objects=root/'.local/media-objects/objects.sqlite3'
    _check_database(catalog,{'media_catalog_assets','media_catalog_aliases','media_catalog_edges','media_catalog_holds','media_catalog_events'},packaged=packaged)
    tombstone_table = 'local_storage_permanent_purges'
    _check_database(objects,{'local_storage_objects','local_storage_commands'},packaged=packaged,optional=(tombstone_table,))
    with closing(sqlite3.connect(catalog.as_uri()+'?mode=ro',uri=True)) as db:
        rows=db.execute(LIFECYCLE_CTE + 'SELECT a.id,a.org_id,a.object_ref,a.content_hash,a.size_bytes,a.content_type,e.event '
                        'FROM media_catalog_assets a' + LIFECYCLE_JOIN + 'ORDER BY a.id LIMIT 100001').fetchall()
        if len(rows)>100000 or any(row[1]!=str(LOCAL_ORG_ID) for row in rows):
            raise MediaBackupError('媒体数量超过限制或包含其他工作区对象')
        if any(row[-1]=='purge_started' for row in rows):
            raise MediaBackupError('存在未完成的媒体清除，请核对后再备份')
        sidecars, missing_sidecars = _recording_sidecars(root, db)
    storage=LocalStorage(objects.parent,initialize=False)
    expected_states = {row[2]: 'deleted' if row[-1]=='purged' else 'active' for row in rows}
    purged = {reference for reference, state in expected_states.items() if state=='deleted'}
    with closing(sqlite3.connect(objects.as_uri()+'?mode=ro',uri=True)) as db:
        stored = db.execute('SELECT storage_object_ref,state,org_id FROM local_storage_objects LIMIT 100001').fetchall()
        if len(stored)!=len(rows) or len(expected_states)!=len(rows) or {ref:state for ref,state,_ in stored}!=expected_states or any(org!=str(LOCAL_ORG_ID) for _,_,org in stored):
            raise MediaBackupError('媒体登记和对象索引不一致')
        if db.execute('SELECT 1 FROM sqlite_master WHERE name=? AND type=\'table\'',(tombstone_table,)).fetchone():
            recorded = {r[0] for r in db.execute('SELECT storage_object_ref FROM local_storage_permanent_purges LIMIT 100001')}
        else:
            recorded = set()
        if recorded != purged:
            raise MediaBackupError('媒体清除记录与字节索引不一致')
        if db.execute('SELECT 1 FROM local_storage_commands c LEFT JOIN local_storage_objects o ON o.org_id=c.org_id AND o.storage_object_ref=c.storage_object_ref WHERE o.storage_object_ref IS NULL LIMIT 1').fetchone():
            raise MediaBackupError('对象幂等记录引用缺失')
    paths=[catalog,objects,*sidecars]
    for identity,org,ref,digest,size,mime,lifecycle in rows:
        if lifecycle=='purged':
            storage.verify_purged(org,ref,expected_key='media/'+identity,digest=digest,size=size,content_type=mime)
            continue
        obj=storage.head(org,ref)
        if (obj.content_hash,obj.size_bytes,obj.content_type)!=(digest,size,mime):
            raise MediaBackupError('媒体登记与对象元数据不一致')
        paths.append(storage.get_path(org,ref))
    return [p.relative_to(root).as_posix() for p in paths], missing_sidecars


def _snapshot_database(source,target):
    _safe(source);target.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst,pages=128,sleep=.05)


def _stage(destination,source):
    destination=_safe(destination);source=_safe(source)
    resolved_destination=destination.resolve();resolved_source=source.resolve()
    if destination.exists() or resolved_destination.is_relative_to(resolved_source) or resolved_source.is_relative_to(resolved_destination):
        raise MediaBackupError('目标须为源目录之外不存在的新目录')
    destination.parent.mkdir(parents=True,exist_ok=True)
    # Keep nested recovery paths below Windows' legacy MAX_PATH where possible.
    stage=destination.with_name('.mb-'+uuid4().hex[:16])
    stage.mkdir()
    return destination,stage


def _copy_verified(source,target,expected=None):
    source=_safe(source);target.parent.mkdir(parents=True,exist_ok=True)
    digest=sha256();size=0
    with source.open('rb') as reader,target.open('xb') as writer:
        while chunk:=reader.read(1024*1024):
            writer.write(chunk);digest.update(chunk);size+=len(chunk)
        writer.flush();os.fsync(writer.fileno())
    result=(digest.hexdigest(),size)
    if expected is not None and result!=expected:raise MediaBackupError('媒体文件校验失败')
    return result


def _require_no_incoming(root):
    try:
        require_media_writes_idle(root/'.local')
    except OSError as exc:
        raise MediaBackupError(str(exc)) from exc
    directory=_safe(root/'.local/media-objects/incoming')
    if not directory.exists():return
    if not directory.is_dir() or next(directory.iterdir(),None) is not None:
        raise MediaBackupError('媒体暂存目录非空，请确认所有写入者已停止并核对暂存文件')


def _media_source_signature(root):
    _require_no_incoming(root)
    paths,_=inspect_media_tree(root)
    result={rel:_digest(root/rel) for rel in paths}
    for digest,size,alias,_,_ in _generated_alias_plan(root).values():
        path=_safe(root/alias)
        value=_digest(path) if path.exists() else None
        if value is not None and value!=(digest,size):
            raise MediaBackupError('已登记媒体与现存原文件不一致')
        result['original:'+alias]=value
    for rel in ('.local/media-catalog.sqlite3','.local/media-objects/objects.sqlite3'):
        for suffix in ('-wal','-journal'):
            path=_safe(root/(rel+suffix))
            result[rel+suffix]=_digest(path) if path.exists() else None
    return result


def create_paired_backup(root,destination,*,offline=False):
    """Create a linked offline pair and reject observed source changes."""
    if offline is not True:raise MediaBackupError('须先停止所有服务与写入者并确认离线')
    root=_safe(root)
    if not (root / '.local').is_dir():raise MediaBackupError('工作区本地数据目录缺失')
    with media_reference_guard(root / '.local'):
        return _create_paired_backup(root, destination)


def _create_paired_backup(root, destination):
    before_business=offline_source_signature(root)
    before_media=_media_source_signature(root)
    before_references,_,_=_verify_reference_links(root,require_recoverable_paths=True)
    image_receipts = {}
    for record in before_references.browser_images:
        projection = (record.job_id, record.account_key, record.hashes)
        if image_receipts.setdefault(record.receipt, projection) != projection:
            raise MediaBackupError('浏览器配图回执包含冲突的指纹')
    destination,stage=_stage(destination,root)
    create_offline_backup(root,stage/'business',offline=True,browser_image_references=image_receipts)
    create_media_backup(root,stage/'media',offline=True,bind_source_paths=True)
    after_media=_media_source_signature(root)
    after_references,_,_=_verify_reference_links(root,require_recoverable_paths=True)
    after_business=offline_source_signature(root)
    if before_business!=after_business or before_media!=after_media or before_references.fingerprint!=after_references.fingerprint:
        raise MediaBackupError('配对备份期间源数据发生变化，结果未提交')
    manifest={'kind':'workspace-paired-offline','version':1,
              'business_manifest_sha256':_digest(stage/'business/manifest.json')[0],
              'media_manifest_sha256':_digest(stage/'media/manifest.json')[0],
              'source_reference_fingerprint':before_references.fingerprint}
    with (stage/'manifest.json').open('x',encoding='utf-8') as output:
        json.dump(manifest,output,ensure_ascii=False,indent=2);output.flush();os.fsync(output.fileno())
    os.rename(stage,destination)
    return manifest


def restore_paired_bundle(bundle,destination):
    """Verify the pair binding before restoring into a new stopped workspace."""
    bundle=_safe(bundle);destination=_safe(destination)
    source=bundle.resolve();target=destination.resolve()
    if target.is_relative_to(source) or source.is_relative_to(target):
        raise MediaBackupError('恢复目标不能与配对备份目录互相包含')
    manifest_path=_safe(bundle/'manifest.json')
    if manifest_path.stat().st_size>4096:raise MediaBackupError('配对备份清单过大')
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    if not isinstance(manifest,dict) or set(manifest)!={'kind','version','business_manifest_sha256','media_manifest_sha256','source_reference_fingerprint'} or manifest.get('kind')!='workspace-paired-offline' or type(manifest.get('version')) is not int or manifest['version']!=1 or not isinstance(manifest.get('source_reference_fingerprint'),str) or not re.fullmatch('[0-9a-f]{64}',manifest['source_reference_fingerprint']):
        raise MediaBackupError('配对备份清单无效')
    for name in ('business','media'):
        digest=manifest.get(name+'_manifest_sha256')
        if not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest) or _digest(bundle/name/'manifest.json')[0]!=digest:
            raise MediaBackupError('配对备份清单绑定校验失败')
    return restore_paired_backups(bundle/'business',bundle/'media',destination,
                                  bound_manifests={name:manifest[name+'_manifest_sha256'] for name in ('business','media')})


def create_media_backup(root,destination,*,offline=False,bind_source_paths=False):
    if offline is not True:raise MediaBackupError('须先停止所有服务与写入者并确认离线')
    root=_safe(root);workspace=WorkspaceMedia(root)
    destination,stage=_stage(destination,root)
    with workspace.catalog.mutation():
        _require_no_incoming(root)
        paths,_=inspect_media_tree(root)
        for rel in paths:
            source=root/rel;target=stage/'workspace'/rel
            if source.suffix=='.sqlite3':_snapshot_database(source,target)
            else:_copy_verified(source,target,_digest(source))
        if bind_source_paths:
            _bind_source_paths(root,stage/'workspace')
        copied,_=inspect_media_tree(stage/'workspace',packaged=True)
        if set(copied)!=set(paths):raise MediaBackupError('备份期间媒体索引发生变化')
        _require_no_incoming(root)
        entries=[{'path':rel,'sha256':digest,'size':size} for rel in sorted(copied) for digest,size in [_digest(stage/'workspace'/rel)]]
        version = 2 if any(rel.endswith('.json') for rel in copied) else 1
        manifest={'kind':'workspace-media-only','version':version,'files':entries,'excludes':['business_state','unregistered_media','browser_sessions']}
        encoded = json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8')
        if len(encoded) > MEDIA_MANIFEST_LIMIT:
            raise MediaBackupError('媒体清单过大')
        with (stage/'manifest.json').open('xb') as output:
            output.write(encoded)
            output.flush();os.fsync(output.fileno())
        os.rename(stage,destination)
    return manifest


def restore_media_backup(backup,destination):
    backup=_safe(backup)
    manifest_path=_safe(backup/'manifest.json')
    if manifest_path.stat().st_size>MEDIA_MANIFEST_LIMIT:raise MediaBackupError('媒体清单过大')
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    if not isinstance(manifest,dict) or manifest.get('kind')!='workspace-media-only' or type(manifest.get('version')) is not int or manifest['version'] not in {1,2} or not isinstance(manifest.get('files'),list):
        raise MediaBackupError('媒体备份清单无效')
    paths,_=inspect_media_tree(backup/'workspace',packaged=True)
    if manifest['version'] != (2 if any(rel.endswith('.json') for rel in paths) else 1):
        raise MediaBackupError('媒体备份版本与实录编辑元数据不一致')
    entries=manifest['files']
    if len(entries)!=len(paths) or any(not isinstance(r,dict) or set(r)!={'path','sha256','size'} or not isinstance(r.get('path'),str) or not isinstance(r.get('sha256'),str) or not re.fullmatch('[0-9a-f]{64}',r['sha256']) or type(r.get('size')) is not int or r['size']<0 for r in entries) or {r['path'] for r in entries}!=set(paths):raise MediaBackupError('媒体清单与对象集合不一致')
    expected={r['path']:(r.get('sha256'),r.get('size')) for r in entries}
    for rel in paths:
        if _digest(backup/'workspace'/rel)!=expected[rel]:raise MediaBackupError('媒体备份文件校验失败')
    destination,stage=_stage(destination,backup)
    for rel in paths:_copy_verified(backup/'workspace'/rel,stage/rel,expected[rel])
    copied,_=inspect_media_tree(stage,packaged=True)
    if set(copied)!=set(paths):raise MediaBackupError('恢复后媒体核验失败')
    os.rename(stage,destination)
    return {'file_count':len(paths),'kind':'workspace-media-only','business_state_included':False}


def _generated_alias_plan(workspace):
    """Validate generated-media aliases and detect ambiguous identities."""
    database=workspace/'.local/media-catalog.sqlite3'
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro',uri=True)) as db:
        rows=db.execute(LIFECYCLE_CTE + 'SELECT x.value,a.org_id,a.object_ref,a.content_hash,a.size_bytes,a.content_type '
                        'FROM media_catalog_aliases x JOIN media_catalog_assets a ON a.id=x.asset_id' + LIFECYCLE_JOIN +
                        "WHERE x.kind='path' AND COALESCE(e.event,'') NOT IN ('purged','purge_started') ORDER BY x.value,a.id").fetchall()
    plan={}
    extensions={'video/mp4':{'.mp4'},'audio/wav':{'.wav'},'image/png':{'.png'},'image/jpeg':{'.jpg','.jpeg'},'image/webp':{'.webp'}}
    for alias,org,ref,digest,size,mime in rows:
        if not isinstance(alias,str):raise MediaBackupError('媒体原路径格式无效')
        if not alias.startswith('.local/generated-media/'):continue
        parts=PurePosixPath(alias).parts
        if (PurePosixPath(alias).as_posix()!=alias or len(parts)<3 or '\\' in alias or
            any(part in {'.','..'} or not part or part.endswith(('.', ' ')) or
                re.search(r'[<>:"|?*\x00-\x1f]',part) or
                re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',part,re.I) for part in parts) or
            PurePosixPath(alias).suffix.lower() not in extensions.get(mime,set())):
            raise MediaBackupError('登记的媒体原路径不安全或与格式不匹配')
        target=_safe(workspace.joinpath(*parts))
        if not target.resolve().is_relative_to((workspace/'.local/generated-media').resolve()):
            raise MediaBackupError('媒体原路径超出生成素材目录')
        identity=alias.casefold()
        if identity in plan:
            if plan[identity][:2]!=(digest,size):raise MediaBackupError('多个不同媒体对象占用同一原路径')
            continue
        plan[identity]=(digest,size,alias,org,ref)
    return plan


def _restore_generated_paths(workspace):
    """Materialize validated generated-media aliases, without overwrites."""
    plan=_generated_alias_plan(workspace)
    storage=LocalStorage(workspace/'.local/media-objects',initialize=False)
    restored={}
    for identity,(digest,size,alias,org,ref) in plan.items():
        target=_safe(workspace.joinpath(*PurePosixPath(alias).parts))
        if target.exists():raise MediaBackupError('恢复目标中的媒体路径已存在')
        source=storage.get_path(org,ref)
        _copy_verified(source,target,(digest,size))
        restored[identity]=(digest,size,alias)
    return restored


def _bind_source_paths(source, snapshot):
    """Pin source path identities in the package copy only."""
    plan = _generated_alias_plan(snapshot)
    bindings = [(media_path_digest(source / alias), ref)
                for _, _, alias, _, ref in plan.values()]
    database = snapshot / '.local/media-catalog.sqlite3'
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
        existing = _restored_path_references(db, {key for key, _ in bindings}, plan)
    WorkspaceMedia(snapshot).catalog.bind_backup_path_aliases((key, ref) for key, ref in bindings if key not in existing)


def _restored_path_references(db, path_digests, plan):
    """Check the recorded path identities that the current records actually use."""
    owners = {}
    verified = set()
    rows = db.execute(LIFECYCLE_CTE + 'SELECT x.value,a.id,a.content_hash,a.size_bytes,p.value,e.event '
                      'FROM media_catalog_aliases x JOIN media_catalog_assets a ON a.id=x.asset_id '
                      "LEFT JOIN media_catalog_aliases p ON p.asset_id=a.id AND p.kind='path'" + LIFECYCLE_JOIN +
                      'WHERE x.kind=?',
                      (RESTORED_PATH_ALIAS,))
    for key, identity, digest, size, alias, event in rows:
        if key not in path_digests:
            continue
        if owners.setdefault(key, identity) != identity:
            raise MediaBackupError('旧素材路径对应的媒体不可恢复或存在冲突')
        if event not in {'purged', 'purge_started'} and alias and plan.get(alias.casefold(), ())[:2] == (digest, size):
            verified.add(key)
    if owners.keys() - verified:
        raise MediaBackupError('旧素材路径对应的媒体不可恢复或存在冲突')
    return verified


def _verified_embedded_source_refs(workspace, missing):
    """Resolve only source references backed by checked bytes in the business package."""
    supported = {ref for ref in missing if ref.startswith(('private://source-snapshots/', 'private://source-library/terms/'))}
    if not supported:
        return set()
    path = _safe(workspace / '.local/source-library.sqlite3')
    if not path.is_file():
        return set()
    verified = set()
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='studio_source_materials'").fetchone():
            return verified
        rows = db.execute('SELECT p.storage_object_ref,p.terms_snapshot_ref,p.content_hash,m.content_hash,m.material_json '
                          'FROM source_snapshots p JOIN studio_source_materials m ON m.snapshot_id=p.id AND m.source_id=p.source_id '
                          'WHERE p.org_id=?', (str(LOCAL_ORG_ID),))
        for source_ref, terms_ref, snapshot_hash, material_hash, raw in rows:
            if source_ref not in supported and terms_ref not in supported:
                continue
            if not isinstance(raw, str) or sha256(raw.encode('utf-8')).hexdigest() != material_hash or snapshot_hash != material_hash:
                continue
            try:
                material = json.loads(raw)
            except (ValueError, RecursionError):
                continue
            if not isinstance(material, dict):
                continue
            if source_ref == f'private://source-snapshots/{snapshot_hash}':
                verified.add(source_ref)
            if terms_ref in supported:
                excerpt = material.get('terms_excerpt')
                if isinstance(excerpt, str) and excerpt and terms_ref == 'private://source-library/terms/' + sha256(excerpt.encode('utf-8')).hexdigest():
                    verified.add(terms_ref)
    return verified & supported


def _verify_reference_links(workspace,*,require_recoverable_paths=False):
    references=WorkspaceMediaReferences(workspace).collect()
    plan = _generated_alias_plan(workspace)
    with closing(sqlite3.connect((workspace/'.local/media-catalog.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        available = "COALESCE(e.event,'') NOT IN ('purged','purge_started')"
        rows=db.execute(LIFECYCLE_CTE + 'SELECT a.id,a.object_ref FROM media_catalog_assets a' + LIFECYCLE_JOIN + f'WHERE {available}').fetchall()
        image_objects = {}
        image_rows = db.execute(LIFECYCLE_CTE + 'SELECT x.value,a.content_hash,a.size_bytes FROM media_catalog_aliases x '
                                'JOIN media_catalog_assets a ON a.id=x.asset_id' + LIFECYCLE_JOIN +
                                f"WHERE x.kind='data_uri_sha256' AND a.kind='image' AND {available}")
        for uri_hash, digest, size in image_rows:
            image_objects.setdefault(uri_hash, set()).add((digest, size))
        identifier_rows = db.execute(LIFECYCLE_CTE + 'SELECT x.value,e.event FROM media_catalog_aliases x '
                                     'JOIN media_catalog_assets a ON a.id=x.asset_id' + LIFECYCLE_JOIN + "WHERE x.kind='identifier'").fetchall()
        unavailable_ids = {row[0] for row in db.execute(LIFECYCLE_CTE + 'SELECT a.id FROM media_catalog_assets a' + LIFECYCLE_JOIN +
                                                       "WHERE e.event IN ('purged','purge_started')")}
        restored_path_refs = _restored_path_references(db, references.path_digests, plan)
    unavailable = {'purged', 'purge_started'}
    available_aliases = {value for value, event in identifier_rows if event not in unavailable}
    retired_aliases = {value for value, event in identifier_rows if event in unavailable}
    missing_refs = references.object_refs - {row[1] for row in rows}
    embedded_refs = _verified_embedded_source_refs(workspace, missing_refs)
    if references.media_ids-{row[0] for row in rows} or missing_refs-embedded_refs:
        raise MediaBackupError('业务记录引用了媒体包中缺失的对象')
    if references.identifiers & (unavailable_ids | (retired_aliases - available_aliases)):
        raise MediaBackupError('业务记录引用了已清除的媒体标识')
    if references.redacted_uri_hashes - image_objects.keys():
        raise MediaBackupError('历史记录引用了媒体包中缺失的内联图片')
    for job in references.browser_images:
        if set(job.hashes) - image_objects.keys():
            raise MediaBackupError('浏览器配图缺少可恢复的登记原图')
        for path, uri_hash in zip(job.paths, job.hashes):
            path = _safe(path)
            if not path.exists():
                continue
            candidates = image_objects[uri_hash]
            if (not path.is_file() or path.stat().st_size not in {size for _, size in candidates}
                    or _digest(path) not in candidates):
                raise MediaBackupError('浏览器临时配图与登记原图不一致')
    if require_recoverable_paths:
        recoverable={media_path_digest(workspace/alias) for _,_,alias,_,_ in plan.values()} | restored_path_refs
        extensions={'.mp4','.wav','.png','.jpg','.jpeg','.webp','.gif','.webm','.mov','.mp3','.m4a','.aac','.flac','.ogg','.mkv'}
        missing={path for path in references.paths if os.path.splitext(path)[1].lower() in extensions and media_path_digest(path) not in recoverable}
        if missing:raise MediaBackupError('存在未登记或不可恢复的媒体路径，请先登记素材')
    return references, len(embedded_refs), restored_path_refs


def restore_paired_backups(business_backup,media_backup,destination,*,bound_manifests=None):
    """Restore both packages into a new stopped workspace and check explicit references."""
    business_backup=_safe(business_backup);media_backup=_safe(media_backup)
    destination=_safe(destination)
    for source in (business_backup,media_backup):
        target=destination.resolve();origin=source.resolve()
        if target.is_relative_to(origin) or origin.is_relative_to(target):
            raise MediaBackupError('恢复目标不能与备份目录互相包含')
    destination,stage=_stage(destination,business_backup)
    business=stage/'b';media=stage/'m'
    restore_offline_backup(business_backup,business)
    restore_media_backup(media_backup,media)
    local=business/'.local';media_local=media/'.local'
    media_entries = ['media-catalog.sqlite3','media-objects']
    if (media_local/'generated-media').exists():
        media_entries.append('generated-media')
    for name in media_entries:
        target=local/name
        if target.exists():raise MediaBackupError('业务恢复目录已包含媒体数据')
        os.rename(media_local/name,target)
    media_local.rmdir();media.rmdir()
    paths, missing_sidecars=inspect_media_tree(business,packaged=True)
    references, embedded_source_refs, restored_path_refs=_verify_reference_links(business)
    restored_paths=_restore_generated_paths(business)
    resolved_paths={media_path_digest(business/alias) for _,_,alias in restored_paths.values()}
    unresolved_paths=references.path_digests - resolved_paths - restored_path_refs
    report={'kind':'paired-offline-recovery','media_files':len(paths),'verified_media_ids':len(references.media_ids),
            'verified_object_refs':len(references.object_refs)-embedded_source_refs,'verified_history_images':len(references.redacted_uri_hashes),
            'verified_browser_image_references':sum(len(job.hashes) for job in references.browser_images),
            'verified_embedded_source_refs':embedded_source_refs,
            'verified_relocated_path_references':len(restored_path_refs - resolved_paths),
            'restored_recording_metadata':sum(rel.endswith('.json') for rel in paths),
            'recording_metadata_to_review':missing_sidecars,
            'restored_generated_paths':len(restored_paths),'legacy_path_references_to_review':len(unresolved_paths),
            'requires_review':True,'unregistered_media_included':False}
    review_path=local/'restore-review.json'
    review=json.loads(review_path.read_text(encoding='utf-8'))
    review['note']='业务包、已登记媒体私有副本及安全的生成素材相对路径已恢复；未登记原件、未匹配路径、服务配置、用户和浏览器登录仍需人工核对。未知投递和回复事实保持原样，不要重发。'
    with review_path.open('w',encoding='utf-8') as output:
        json.dump(review,output,ensure_ascii=False,indent=2);output.flush();os.fsync(output.fileno())
    with (local/'media-restore-review.json').open('x',encoding='utf-8') as output:
        json.dump(report,output,ensure_ascii=False,indent=2);output.flush();os.fsync(output.fileno())
    if bound_manifests is not None:
        for name,source in (('business',business_backup),('media',media_backup)):
            if _digest(source/'manifest.json')[0]!=bound_manifests[name]:
                raise MediaBackupError('恢复期间配对备份清单发生变化，结果未提交')
    os.rename(business,destination)
    try:stage.rmdir()
    except OSError:pass  # A committed recovery must not be reported as failed for an empty stage.
    return report
