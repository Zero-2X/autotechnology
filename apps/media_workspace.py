"""Media composition for saved drafts and server-created files. Never publishes."""
from __future__ import annotations

import base64
from collections.abc import Mapping
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3

from infra.foundation.local_storage import LocalStorage, sha256_stream
from infra.foundation.storage import StorageError
from modules.media.catalog import MediaCatalog, MediaCatalogError, PURGE_GRACE_SECONDS, canonical
from modules.media.image_manifest import inspect_raster, ImageManifestError
from modules.media.workspace_references import RESTORED_PATH_ALIAS, WorkspaceMediaReferences, MediaReferenceError, media_path_digest
from packages.contracts.workspace_identity import LOCAL_ORG_ID
from packages.local_state.media_coordination import require_media_writes_idle


class _PrivateBytes:
    def __init__(self, root):self.root=root
    def _backend(self, *, create=False):
        if not create and not (self.root/'objects.sqlite3').is_file():
            raise MediaCatalogError('MEDIA_BYTES_UNAVAILABLE','私有媒体存储缺失，未自动重建')
        return LocalStorage(self.root,initialize=create)
    def put(self,*args,**kwargs):return self._backend(create=True).put(*args,**kwargs)
    def put_file(self,*args,**kwargs):return self._backend(create=True).put_file(*args,**kwargs)
    def stage_file(self,*args,**kwargs):return self._backend(create=True).stage_file(*args,**kwargs)
    def head(self,*args,**kwargs):return self._backend().head(*args,**kwargs)
    def get_path(self,*args,**kwargs):return self._backend().get_path(*args,**kwargs)
    def purge_verified(self,*args,**kwargs):return self._backend().purge_verified(*args,**kwargs)
    def verify_purged(self,*args,**kwargs):return self._backend().verify_purged(*args,**kwargs)


DECLARATIONS=('source','origin','production_method','generation_tool','source_attestation','image_request_id',
              'manifest_asset_id','version_id','parent_version_id','audio_id','recording_id','input_sha256','output_sha256','model_confirmed')
RASTER_URI_PREFIXES = ('data:image/png;base64,', 'data:image/jpeg;base64,', 'data:image/webp;base64,')


class WorkspaceMedia:
    def __init__(self, root, *, state_path=None, org_id=LOCAL_ORG_ID):
        self.root=Path(root).absolute()
        self.state_path=Path(state_path) if state_path else self.root/'.local/workflow-state.json'
        self.catalog=MediaCatalog(self.root,org_id=org_id,storage=lambda:_PrivateBytes(self.root/'.local/media-objects'))

    @staticmethod
    def _provenance(record,method):
        declared={k:record[k] for k in DECLARATIONS if isinstance(record.get(k),(str,bool))}
        if any(isinstance(v,str) and len(v)>1000 for v in declared.values()):
            raise MediaCatalogError('MEDIA_INVALID','来源声明过长')
        return {'registration_method':method,'origin_verification':'operator_declared' if method=='saved_draft' else 'server_file',
                'declared':declared,'model_confirmed':False}

    def _path(self,value):
        if not isinstance(value,str):raise MediaCatalogError('MEDIA_PATH_INVALID','媒体路径无效')
        path=Path(value)
        path=Path(os.path.abspath(path if path.is_absolute() else self.root/path))
        # Reject UNC/outside locations lexically before resolving filesystem links.
        if not any(path.is_relative_to(base) for base in (self.root/'.local/generated-media',self.root/'apps/web-console/src/assets')):
            raise MediaCatalogError('MEDIA_PATH_INVALID','媒体未位于已生成或已导入的工作区目录')
        return self.catalog._guard(path)

    def resolve_registered_video(self, value, video):
        """Check registered bytes against the approved path and any saved version pin."""
        path = Path(value).expanduser()
        local = Path(os.path.abspath(path if path.is_absolute() else self.root / path))
        assembly = video.get('assembly')
        assembly = assembly if isinstance(assembly, Mapping) else {}
        identity = video.get('media_object_id') or assembly.get('media_object_id')
        digest = video.get('output_sha256') or assembly.get('output_sha256')
        if (assembly.get('media_object_id') not in (None, '', identity)
                or assembly.get('output_sha256') not in (None, '', digest)):
            raise MediaCatalogError('MEDIA_INTEGRITY_FAILED', '稿件中的视频版本记录不一致')
        try:
            if not identity and not self.catalog.path.exists():
                return None
            with self.catalog.mutation():
                restored = self.catalog.resolve_alias(RESTORED_PATH_ALIAS, media_path_digest(path)) if path.is_absolute() else []
                if len(restored) > 1:
                    raise MediaCatalogError('MEDIA_PATH_INVALID', '旧视频路径对应多个媒体对象')
                relative = local.relative_to(self.root).as_posix() if local.is_relative_to(self.root) else None
                identities = restored or (self.catalog.resolve_alias('path', relative) if relative else [])
                if identity and identity not in identities:
                    raise MediaCatalogError('MEDIA_INTEGRITY_FAILED', '稿件中的媒体对象与视频路径不匹配')
                if not identities:
                    return None
                records = [self.catalog.get(asset) for asset in ([identity] if identity else identities)]
                versions = {(record['content_hash'], record['size_bytes']) for record in records
                            if record['content_type'] == 'video/mp4' and (not digest or record['content_hash'] == digest)}
                if len(versions) != 1:
                    raise MediaCatalogError('MEDIA_INTEGRITY_FAILED', '视频路径缺少唯一且匹配稿件的登记版本')
                expected = versions.pop()
                matches = [record for record in records if (record['content_hash'], record['size_bytes']) == expected
                           and record['content_type'] == 'video/mp4']
                record = next((row for row in matches if row['lifecycle_state'] == 'active'), matches[0])
                self.catalog.require_active(record)
                if restored:
                    relative = next((alias['value'] for alias in record['aliases'] if alias['kind'] == 'path'
                                     and alias['value'].startswith('.local/generated-media/')), None)
                candidate = self._path(relative)
                if (candidate.suffix.lower() != '.mp4' or not candidate.is_file()
                        or (restored and not candidate.is_relative_to(self.root / '.local/generated-media'))):
                    raise MediaCatalogError('MEDIA_PATH_INVALID', '登记视频路径无效')
            with candidate.open('rb') as stream:
                size = os.fstat(stream.fileno()).st_size
                if size != expected[1] or not 0 < size <= 4 * 1024 ** 3:
                    raise MediaCatalogError('MEDIA_INTEGRITY_FAILED', '视频大小无效或与登记不一致')
                if sha256_stream(stream) != expected:
                    raise MediaCatalogError('MEDIA_INTEGRITY_FAILED', '视频与登记字节不一致')
            return candidate, expected[0], expected[1]
        except (OSError, sqlite3.Error) as exc:
            raise MediaCatalogError('MEDIA_BYTES_UNAVAILABLE', '无法核验已登记视频，请核对文件和媒体登记') from exc

    def register_file(self,value,record,*,actor_id,method='saved_draft',kind=None):
        path=self._path(str(value))
        if not path.is_file():raise MediaCatalogError('MEDIA_NOT_FOUND','原媒体文件缺失')
        with path.open('rb') as source:header=source.read(32)
        if path.suffix.lower()=='.mp4' and len(header)>=12 and header[4:8]==b'ftyp':
            actual='video/mp4';kind=kind or 'video'
        elif path.suffix.lower()=='.wav' and header[:4]==b'RIFF' and header[8:12]==b'WAVE':
            actual='audio/wav';kind='audio'
        elif path.suffix.lower() in {'.jpg','.jpeg','.png','.webp'} and path.stat().st_size<=12*1024*1024:
            info=inspect_raster(path.read_bytes());actual=info['mime_type'];kind='image'
        else:raise MediaCatalogError('MEDIA_FORMAT_INVALID','媒体签名与支持的格式不匹配')
        provenance=self._provenance(record,method)
        aliases=[('identifier',str(record[k])) for k in ('asset_id','version_id','audio_id','recording_id') if isinstance(record.get(k),str) and record[k]]
        relative=path.relative_to(self.root).as_posix()
        key='file:'+sha256(canonical([relative,provenance]).encode()).hexdigest()
        expected=record.get('output_sha256') if 'output_sha256' in record else record.get('sha256')
        if expected is not None and (not isinstance(expected,str) or not re.fullmatch('[0-9a-f]{64}',expected)):
            raise MediaCatalogError('MEDIA_INTEGRITY_FAILED','已保存的媒体校验和无效')
        return self.catalog.register(command_key=key,kind=kind,content_type=actual,provenance=provenance,
                                     actor_id=actor_id,aliases=aliases,path=path,expected_sha256=expected)

    def register_image(self,uri,record,*,actor_id):
        if not isinstance(uri,str) or len(uri)>17_000_000:
            raise MediaCatalogError('MEDIA_FORMAT_INVALID','内联图片超过登记上限')
        match=re.fullmatch(r'data:(image/(?:png|jpeg|webp));base64,(.+)',uri,re.S)
        if not match:raise MediaCatalogError('MEDIA_FORMAT_INVALID','图片须为实际 PNG、JPEG 或 WebP；提示词和 SVG 占位图不能登记')
        try:data=base64.b64decode(match[2],validate=True)
        except ValueError:raise MediaCatalogError('MEDIA_FORMAT_INVALID','图片编码无效') from None
        if not data or len(data)>12*1024*1024:raise MediaCatalogError('MEDIA_FORMAT_INVALID','图片超过 12 MB')
        info=inspect_raster(data)
        if info['mime_type']!=match[1] or info['width']*info['height']>40_000_000:
            raise MediaCatalogError('MEDIA_FORMAT_INVALID','图片格式或尺寸不符合登记要求')
        provenance=self._provenance(record,'saved_draft');uri_hash=sha256(uri.encode()).hexdigest()
        key='inline:'+sha256(canonical([uri_hash,provenance]).encode()).hexdigest()
        aliases=[('data_uri_sha256',uri_hash)]
        if isinstance(record.get('asset_id'),str) and record['asset_id']:aliases.append(('identifier',record['asset_id']))
        return self.catalog.register(command_key=key,kind='image',content_type=match[1],provenance=provenance,
                                     actor_id=actor_id,content=data,aliases=aliases,expected_sha256=record.get('sha256'))

    def preserve_revision_images(self, before, after, *, actor_id):
        """Retain raster bytes before the saved draft can lose its inline copy."""
        def images(state):
            found = {}
            pending = list(state.get('contents') or []) if isinstance(state, Mapping) else []
            while pending:
                value = pending.pop()
                if isinstance(value, list):
                    pending.extend(value)
                elif isinstance(value, dict):
                    for key, item in value.items():
                        if key in {'data_uri', 'dataUri'} and isinstance(item, str) and item.startswith(RASTER_URI_PREFIXES):
                            found.setdefault(sha256(item.encode('utf-8')).hexdigest(), (item, value))
                        elif isinstance(item, (dict, list)):
                            pending.append(item)
            return found

        current = images(after)
        for digest, (uri, declaration) in {**images(before), **current}.items():
            existing = (self.catalog.get(identity) for identity in self.catalog.resolve_alias('data_uri_sha256', digest))
            retained = next((asset for asset in existing if asset['lifecycle_state'] in {'active', 'quarantined'}), None)
            if retained is not None:
                if digest not in current:
                    self.catalog._verified_record_path(retained)
                continue
            try:
                self.register_image(uri, declaration, actor_id=actor_id)
            except ImageManifestError:
                continue  # Legacy malformed images remain editable, but have no verified bytes.
            except MediaCatalogError as exc:
                if exc.code != 'MEDIA_FORMAT_INVALID':
                    raise

    def capture_draft(self, content, *, actor_id):
        """Copy real bytes into the private store without rewriting the saved draft."""
        results=[];errors=[];seen=set();nodes=0
        def walk(value,depth=0):
            nonlocal nodes
            nodes+=1
            if depth>80 or nodes>100000:raise MediaCatalogError('MEDIA_INVALID','稿件素材结构过大')
            if isinstance(value,list):
                for item in value:walk(item,depth+1)
            elif isinstance(value,dict):
                for key,item in value.items():
                    if key in {'data_uri','dataUri','video_path','output_path','audio_path','recording_path'} and isinstance(item,str) and item:
                        declarations={k:value[k] for k in DECLARATIONS if isinstance(value.get(k),(str,bool))}
                        token=(key,sha256(item.encode()).hexdigest(),sha256(json.dumps([declarations,value.get('sha256')],sort_keys=True).encode()).hexdigest())
                        if token in seen:continue
                        seen.add(token)
                        if len(seen)>200:raise MediaCatalogError('MEDIA_INVALID','单稿素材数量超过登记上限')
                        try:
                            record=self.register_image(item,value,actor_id=actor_id) if key in {'data_uri','dataUri'} else self.register_file(item,value,actor_id=actor_id)
                            results.append(record)
                        except (MediaCatalogError,StorageError,ImageManifestError,OSError,sqlite3.Error) as exc:
                            errors.append({'field':key,'code':getattr(exc,'code','MEDIA_IMPORT_FAILED'),'message':str(exc) if isinstance(exc,(MediaCatalogError,ImageManifestError)) else '媒体文件无法核验，原文件保持不变'})
                    elif isinstance(item,(dict,list)):walk(item,depth+1)
        walk(content)
        # Parent identifiers are declarations; both endpoints must already be registered.
        for record in results:
            parent=record['provenance'].get('declared',{}).get('parent_version_id')
            if parent:
                for parent_id in self.catalog.resolve_alias('identifier',parent):
                    if parent_id!=record['id']:self.catalog.add_parent(record['id'],parent_id,actor_id=actor_id)
        return {'registered':list({r['id']:self.catalog.get(r['id']) for r in results}.values()),'errors':errors}

    def inventory(self,*,before=None):
        rows=self.catalog.list(limit=101,before=before)
        records=rows[:100]
        summary=self.catalog.summary()
        page={'next_before':records[-1]['id'] if len(rows)>100 else None}
        if not records:return {'items':[],'reference_check':'not_required',**summary,**page}
        try:
            snapshot=WorkspaceMediaReferences(self.root,state_path=self.state_path).collect()
        except MediaReferenceError:
            return {'items':[{**r,'protection_reasons':['reference_check_incomplete']} for r in records],
                    'reference_check':'incomplete',**summary,**page}
        return {'items':[{**r,'protection_reasons':self.catalog.protections(r,snapshot)} for r in records],
                'reference_check':'complete','reference_fingerprint':snapshot.fingerprint,
                **summary,**page}

    def reference_preview(self):
        try:
            scanner=WorkspaceMediaReferences(self.root,state_path=self.state_path)
            snapshot=scanner.collect()
            result=self.catalog.reference_preview(snapshot,scanner.collect)
        except MediaReferenceError as exc:
            raise MediaCatalogError('MEDIA_PREVIEW_INCOMPLETE','引用检查未完成，不能预览清理范围') from exc
        return {**result,'reference_fingerprint':snapshot.fingerprint}

    def _check_maintenance_idle(self):
        try:
            require_media_writes_idle(self.root / '.local')
            incoming = self.catalog._guard(self.root / '.local/media-objects/incoming')
            if incoming.exists() and (not incoming.is_dir() or next(incoming.iterdir(), None) is not None):
                raise MediaCatalogError('MEDIA_MAINTENANCE_BUSY','存在未完成的媒体暂存，请先核对')
        except OSError as exc:
            raise MediaCatalogError('MEDIA_MAINTENANCE_BUSY','媒体写入状态未核实，请先停止写入者并核对') from exc

    def _scan_for_maintenance(self):
        self._check_maintenance_idle()
        try:
            return WorkspaceMediaReferences(self.root, state_path=self.state_path).collect(require_state=True)
        except MediaReferenceError as exc:
            raise MediaCatalogError('MEDIA_PREVIEW_INCOMPLETE','引用检查未完成，不能执行媒体维护') from exc

    def inspect_lifecycle(self, identity):
        with self.catalog.mutation():
            record = self.catalog.get(identity)
            result = {key: record[key] for key in ('id', 'lifecycle_state', 'lifecycle_revision', 'quarantined_at')}
            result['purge_available_at'] = (record['quarantined_at'] + PURGE_GRACE_SECONDS
                                            if record['lifecycle_state'] == 'quarantined' else None)
            try:
                snapshot = self._scan_for_maintenance()
            except MediaCatalogError as exc:
                if exc.code not in {'MEDIA_MAINTENANCE_BUSY', 'MEDIA_PREVIEW_INCOMPLETE'}:
                    raise
                return {**result, 'reference_check': 'incomplete', 'protection_reasons': ['reference_check_incomplete'],
                        'maintenance_busy': exc.code == 'MEDIA_MAINTENANCE_BUSY', 'cleanup_preview': None}
            return {**result, 'reference_check': 'complete', 'protection_reasons': self.catalog.protections(record, snapshot),
                    'maintenance_busy': False, 'cleanup_preview': self.catalog.cleanup_assessment(record, snapshot)}

    @staticmethod
    def _require_offline(offline):
        if offline is not True:
            raise MediaCatalogError('MEDIA_OFFLINE_REQUIRED','须停止所有服务和写入者后确认离线维护')

    def preview_quarantine(self, identity, *, offline=False):
        self._require_offline(offline)
        return self.catalog.preview_quarantine(identity, scan=self._scan_for_maintenance)

    def quarantine(self, identity, *, expected_preview, actor_id, reason, offline=False):
        self._require_offline(offline)
        return self.catalog.quarantine(identity, expected_preview=expected_preview, scan=self._scan_for_maintenance,
                                       actor_id=actor_id, reason=reason)

    def restore_quarantined(self, identity, *, expected_revision, actor_id, reason, offline=False):
        self._require_offline(offline)
        return self.restore_private_copy(identity, expected_revision=expected_revision, actor_id=actor_id, reason=reason)

    def restore_private_copy(self, identity, *, expected_revision, actor_id, reason):
        """Re-enable a quarantined copy after the caller has authorized recovery."""
        return self.catalog.restore_quarantined(identity, expected_revision=expected_revision,
                                                check_idle=self._check_maintenance_idle, actor_id=actor_id, reason=reason)

    def preview_purge(self, identity, *, offline=False):
        self._require_offline(offline)
        return self.catalog.preview_purge(identity, scan=self._scan_for_maintenance)

    def purge_quarantined(self, identity, *, expected_preview, confirm_asset, actor_id, reason, offline=False):
        self._require_offline(offline)
        if confirm_asset != identity:
            raise MediaCatalogError('MEDIA_PURGE_CONFIRMATION','请明确确认要永久清除的素材编号')
        return self.catalog.purge_quarantined(identity, expected_preview=expected_preview,
                                             scan=self._scan_for_maintenance, actor_id=actor_id, reason=reason)

    def capture_native(self,record,path,*,actor_id,kind=None):
        try:
            asset=self.register_file(path,record,actor_id=actor_id,method='server_operation',kind=kind)
            parent=record.get('parent_version_id')
            if parent:
                for parent_id in self.catalog.resolve_alias('identifier',parent):
                    if parent_id!=asset['id']:self.catalog.add_parent(asset['id'],parent_id,actor_id=actor_id)
            return {**record,'media_object_id':asset['id'],'media_registration':{'status':'registered','content_hash':asset['content_hash']}}
        except (MediaCatalogError,StorageError,ImageManifestError,OSError,sqlite3.Error) as exc:
            # A finished render/import remains available at its original path.
            # Failure to register is explicit and can be retried from the draft.
            return {**record,'media_registration':{'status':'failed','code':getattr(exc,'code','MEDIA_REGISTRATION_FAILED'),
                                                   'message':'原素材已保留，媒体登记未完成，请在媒体与存储中重试'}}
