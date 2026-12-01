"""Persistent studio sources backed by canonical provenance and rights services.

Owner: team/content-studio + team/provenance. No credentials or background fetches.
"""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID, uuid4, uuid5

from packages.contracts.workspace_identity import LOCAL_ORG_ID
from packages.contracts.source_errors import SourceError
from packages.contracts.source_rights_errors import RightsError
from packages.contracts.source_json import canonical_source_json as _canonical
from packages.local_state.media_coordination import MediaReferenceLock
from .source_ports import SourceLibraryServices
from .source_import import fetch_source_snapshot

CAPTURE_FIELDS={'title','author','language','topics','source_url','excerpt','method','collection_basis','collection_note','terms_url','terms_excerpt','published_at'}
BASES={'owned','permission','open_license','public_reference','unknown'}
RIGHTS_FIELDS={'rights_holder','license_ref','contract_ref','evidence_object_refs','permitted_regions','permitted_locales','permitted_media','permitted_use','valid_from','valid_to','expected_version'}


from packages.contracts.source_library_errors import SourceLibraryError as SourceLibraryError


def _text(value,name,limit,*,required=False):
    if value is None and not required:return ''
    if not isinstance(value,str) or len(value)>limit or required and not value.strip():
        raise SourceLibraryError('SOURCE_LIBRARY_INVALID',f'{name} 内容无效或超过长度限制')
    return value.strip()


def _url(value,name):
    value=_text(value,name,4096)
    if not value:return None
    try:
        parsed=urlsplit(value)
        keys=[re.sub(r'[^a-z]','',key.lower()) for key,_ in parse_qsl(parsed.query)+parse_qsl(parsed.fragment)]
        port=parsed.port
        if parsed.scheme not in {'http','https'} or not parsed.hostname or parsed.username or parsed.password or port==0 or any(any(word in key for word in ('token','secret','password','signature','credential','apikey','session')) or key in {'auth','code','key','sig'} for key in keys):
            raise ValueError('unsafe URL')
    except ValueError as exc:
        raise SourceLibraryError('SOURCE_LIBRARY_URL','来源/依据链接须为不带认证信息的 HTTP(S) 地址') from exc
    return value


def _normalize(command):
    if not isinstance(command,dict) or set(command)-CAPTURE_FIELDS:
        raise SourceLibraryError('SOURCE_LIBRARY_INVALID','来源登记包含未知字段')
    value={name:_text(command.get(name),name,limit,required=name in {'title','language','collection_note'}) for name,limit in
           [('title',300),('author',200),('language',32),('excerpt',16000),('collection_note',2048),('terms_excerpt',16000),('published_at',64)]}
    value.update(source_url=_url(command.get('source_url'),'来源链接'),terms_url=_url(command.get('terms_url'),'条款链接'),
                 method=command.get('method','manual'),collection_basis=command.get('collection_basis','unknown'))
    if not isinstance(value['method'],str) or not isinstance(value['collection_basis'],str) or value['method'] not in {'manual','public_preview'} or value['collection_basis'] not in BASES or not re.fullmatch(r'[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*',value['language']):
        raise SourceLibraryError('SOURCE_LIBRARY_INVALID','采集方式、依据或语言无效')
    topics=command.get('topics',[])
    if not isinstance(topics,list) or len(topics)>12 or any(not isinstance(t,str) or not t.strip() or len(t)>80 for t in topics):
        raise SourceLibraryError('SOURCE_LIBRARY_INVALID','主题应为至多 12 个短标签')
    value['topics']=list(dict.fromkeys(t.strip() for t in topics))
    if value['method']=='manual' and not value['excerpt']:
        raise SourceLibraryError('SOURCE_LIBRARY_EXCERPT_REQUIRED','请填写实际来源摘录')
    if value['method']=='public_preview' and (not value['source_url'] or value['excerpt'] or value['collection_basis']=='unknown'):
        raise SourceLibraryError('SOURCE_LIBRARY_BASIS_REQUIRED','显式读取须提供链接和明确采集依据，不能夹带手工摘录')
    return value


def _collected_metadata(value,*,source_url,kind):
    expected={'subscription_id','run_id','item_key_hash','fetched_at','response_hash'}
    if not isinstance(value,dict) or set(value)!=expected or kind not in {'rss_atom','page_watch'}:
        raise SourceLibraryError('COLLECTION_INVALID','自动采集来源元数据无效')
    try:
        subscription_id=str(UUID(str(value['subscription_id'])));run_id=str(UUID(str(value['run_id'])))
    except (TypeError,ValueError) as exc:raise SourceLibraryError('COLLECTION_INVALID','订阅或运行编号无效') from exc
    item_key_hash=value['item_key_hash'];response_hash=value['response_hash']
    if not isinstance(item_key_hash,str) or not re.fullmatch(r'[0-9a-f]{64}',item_key_hash) or not isinstance(response_hash,str) or not re.fullmatch(r'[0-9a-f]{64}',response_hash):
        raise SourceLibraryError('COLLECTION_INVALID','采集 hash 无效')
    try:
        captured=datetime.fromisoformat(str(value['fetched_at']).replace('Z','+00:00'))
        if captured.tzinfo is None or captured.utcoffset()!=timezone.utc.utcoffset(captured):raise ValueError('UTC required')
    except (TypeError,ValueError) as exc:raise SourceLibraryError('COLLECTION_INVALID','采集时间须为 UTC') from exc
    return {'kind':kind,'subscription_id':subscription_id,'run_id':run_id,'item_key_hash':item_key_hash,
            'fetched_at':captured.astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00','Z'),
            'response_hash':response_hash,'source_url':source_url}


class ContentSourceLibrary:
    def __init__(self,path,*,services: SourceLibraryServices,org_id=LOCAL_ORG_ID,fetcher=fetch_source_snapshot):
        self.path=Path(path).resolve();self.org_id=str(UUID(str(org_id)));self.fetcher=fetcher
        self.lock = MediaReferenceLock(self.path.parent)
        with self.lock:
            self._initialize(services)

    def _initialize(self, services: SourceLibraryServices):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        if self.path.exists():
            with sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True) as db:
                if db.execute('PRAGMA user_version').fetchone()[0] not in {0,1,2,3}:
                    raise SourceLibraryError('SOURCE_LIBRARY_VERSION','来源库版本不受支持')
        self.sources=services.create_sources(self.path,snapshot_writer=self._write_material,transaction_lock=self.lock)
        self.connection=self.sources.connection
        version=self.connection.execute('PRAGMA user_version').fetchone()[0]
        if version==0:
            sql=Path(__file__).with_name('source_materials_v1.sql').read_text(encoding='utf-8')
            self.connection.executescript('BEGIN IMMEDIATE;\n'+sql+'\nPRAGMA user_version=1;\nCOMMIT;')
            version=1
        if version==1:
            sql=Path(__file__).with_name('source_collections_v2.sql').read_text(encoding='utf-8')
            self.connection.executescript('BEGIN IMMEDIATE;\n'+sql+'\nPRAGMA user_version=2;\nCOMMIT;')
            version=2
        if version==2:
            sql=Path(__file__).with_name('source_topic_pool_v3.sql').read_text(encoding='utf-8')
            self.connection.executescript('BEGIN IMMEDIATE;\n'+sql+'\nPRAGMA user_version=3;\nCOMMIT;')
        self.connection.execute('SELECT subscription_id,payload FROM studio_source_subscriptions LIMIT 0')
        self.connection.execute('SELECT snapshot_id,material_json,content_hash FROM studio_source_materials LIMIT 0')
        self.rights=services.create_rights(self.connection,self.lock)
        self.guard=services.create_guard(self.rights,self.lock)
        # C05 Claims and Evidence live beside the C01 snapshots they cite.
        # These tables are additive and do not change the source-library user_version.
        services.initialize_knowledge(self.connection)

    def close(self):self.sources.close()

    @staticmethod
    def _write_material(connection,snapshot,raw):
        connection.execute('INSERT INTO studio_source_materials VALUES(?,?,?,?)',
            (snapshot['id'],snapshot['source_id'],raw.decode('utf-8'),sha256(raw).hexdigest()))

    @staticmethod
    def _key(key):
        if not isinstance(key,str) or not 1<=len(key.strip())<=160:
            raise SourceLibraryError('IDEMPOTENCY_KEY_REQUIRED','请提供至多 160 字的幂等键')
        return 'library:'+key.strip()

    @staticmethod
    def _record_id(source_id):return str(uuid5(UUID(source_id),'content-source-library-rights'))

    def _material(self,snapshot):
        row=self.connection.execute('SELECT material_json,content_hash FROM studio_source_materials WHERE snapshot_id=? AND source_id=?',(snapshot['id'],snapshot['source_id'])).fetchone()
        if row is None:return None
        raw=row['material_json'].encode('utf-8')
        if sha256(raw).hexdigest()!=snapshot['content_hash'] or row['content_hash']!=snapshot['content_hash']:
            raise SourceLibraryError('SOURCE_MATERIAL_HASH_MISMATCH','来源材料校验失败，不能继续使用')
        try:value=json.loads(raw)
        except ValueError as exc:raise SourceLibraryError('SOURCE_MATERIAL_INVALID','来源材料已损坏') from exc
        if not isinstance(value,dict) or not isinstance(value.get('excerpt'),str):
            raise SourceLibraryError('SOURCE_MATERIAL_INVALID','来源材料格式无效')
        return value

    def _prior_capture(self,key,request_hash):
        row=self.connection.execute('SELECT response FROM source_commands WHERE org_id=? AND idempotency_key=?',(self.org_id,key)).fetchone()
        if row is None:return None
        response=json.loads(row['response']);snapshot=self.sources.get_snapshot(org_id=self.org_id,snapshot_id=response['snapshot']['id'])
        material=self._material(snapshot)
        if material is None or material.get('request_hash')!=request_hash:
            raise SourceLibraryError('IDEMPOTENCY_KEY_REUSED','此幂等键已用于另一份来源材料')
        return self.get(snapshot['id'])

    def capture(self,command,*,actor_id,idempotency_key,source_id=None,_collection=None):
        value=_normalize(command);key=self._key(idempotency_key);actor=str(UUID(str(actor_id)))
        if source_id is not None:source_id=str(UUID(str(source_id)))
        collection=None
        if _collection is not None:
            kind=_collection.get('kind') if isinstance(_collection,dict) else None
            metadata={key:item for key,item in _collection.items() if key!='kind'} if isinstance(_collection,dict) else _collection
            collection=_collected_metadata(metadata,source_url=value['source_url'],kind=kind)
            value['method']=collection['kind'];value['collection']=collection
            stable={**collection};stable.pop('run_id');stable.pop('fetched_at');stable.pop('response_hash')
        else:stable=None
        hash_value={**value};hash_value.pop('collection',None)
        request_hash=sha256(_canonical({'source_id':source_id,'command':hash_value,'stable_collection':stable}).encode('utf-8')).hexdigest()
        with self.lock:
            prior=self._prior_capture(key,request_hash)
            if prior is not None:return prior
            if source_id:
                source=self.sources.get_source(org_id=self.org_id,source_id=source_id)
                if source['canonical_url']!=value['source_url']:
                    raise SourceLibraryError('SOURCE_LIBRARY_URL','新快照必须保留原来源链接')
        # Fetch outside the transaction. Retried commands reuse the committed
        # material above, including the original response and capture timestamp.
        response_hash=collection['response_hash'] if collection else None;captured_at=collection['fetched_at'] if collection else None
        if value['method']=='public_preview':
            fetched=self.fetcher(value['source_url'])
            value['excerpt']=_text(fetched.get('excerpt'),'公开摘录',16000,required=True)
            response_hash=fetched['content_hash'];captured_at=fetched['fetched_at']
        material={**value,'request_hash':request_hash,'captured_by':actor,'response_hash':response_hash}
        args={'org_id':self.org_id,'actor_id':actor,'trace_id':uuid4().hex,'idempotency_key':key,'content':material,
              'captured_at':captured_at,'terms_snapshot_ref':('private://source-library/terms/'+sha256(value['terms_excerpt'].encode()).hexdigest()) if value['terms_excerpt'] else None}
        with self.lock:
            try:
                if source_id:result=self.sources.create_snapshot(source_id=source_id,**args)
                else:result=self.sources.ingest(source_type='url' if value['source_url'] else 'manual',canonical_url=value['source_url'],
                    fetch_method={'public_preview':'url','rss_atom':'rss_atom','page_watch':'page_watch'}.get(value['method'],'manual'),**args)
            except SourceError:
                prior=self._prior_capture(key,request_hash)
                if prior is not None:return prior
                raise
            return self.get(result['snapshot']['id'])

    def get(self,snapshot_id):
        with self.lock:
            snapshot=self.sources.get_snapshot(org_id=self.org_id,snapshot_id=snapshot_id)
            source=self.sources.get_source(org_id=self.org_id,source_id=snapshot['source_id'])
            revision=self.connection.execute('SELECT version FROM source_snapshots WHERE org_id=? AND id=?',(self.org_id,snapshot['id'])).fetchone()[0]
            material=self._material(snapshot)
            record_id=self._record_id(source['id'])
            try:
                rights=self.rights.get_record(org_id=self.org_id,rights_record_id=record_id)
                versions=self.rights.list_versions(org_id=self.org_id,rights_record_id=record_id)
                effective=next((v for v in versions if v['id']==rights['current_version_id']),None)
                if rights['status']=='verified' and effective is None:
                    raise SourceLibraryError('SOURCE_RIGHTS_UNAVAILABLE','用途依据缺少当前核验版本')
            except RightsError as exc:
                if exc.code not in {'TENANT_SCOPE_VIOLATION','RIGHTS_NOT_FOUND'}:raise
                rights=None;versions=();effective=None
            return {'source':source,'snapshot':snapshot,'revision':revision,'material_available':material is not None,
                    'material':deepcopy(material),'excerpt_hash':sha256(material['excerpt'].encode('utf-8')).hexdigest() if material else None,
                    'rights_record':rights,'rights_versions':list(versions),'effective_rights':effective}

    def list(self,*,limit=100,offset=0,q='',language='',status=''):
        if type(limit) is not int or not 1<=limit<=200 or type(offset) is not int or offset<0:
            raise SourceLibraryError('SOURCE_LIBRARY_INVALID','分页参数无效')
        with self.lock:
            q=_text(q,'搜索内容',200);language=_text(language,'语言筛选',32);status=_text(status,'状态筛选',32)
            if status and status not in {'captured','quarantined','usable','expired','revoked','blocked'}:raise SourceLibraryError('SOURCE_LIBRARY_INVALID','快照状态筛选无效')
            sql=' FROM sources s LEFT JOIN source_snapshots p ON p.id=s.current_snapshot_id LEFT JOIN studio_source_materials m ON m.snapshot_id=p.id WHERE s.org_id=?'
            args=[self.org_id]
            if q:
                sql+=" AND instr(lower(COALESCE(json_extract(m.material_json,'$.title'),'')||' '||COALESCE(json_extract(m.material_json,'$.author'),'')||' '||COALESCE(s.canonical_url,'')||' '||COALESCE(json_extract(m.material_json,'$.topics'),'')),lower(?))>0";args.append(q)
            if language:sql+=" AND json_extract(m.material_json,'$.language')=?";args.append(language)
            if status:sql+=' AND p.status=?';args.append(status)
            total=self.connection.execute('SELECT COUNT(*)'+sql,args).fetchone()[0]
            rows=self.connection.execute('SELECT s.current_snapshot_id'+sql+' ORDER BY s.created_at DESC,s.id LIMIT ? OFFSET ?',[*args,limit,offset]).fetchall()
            return {'items':[self.get(row[0]) for row in rows],'total':total,'offset':offset,'limit':limit}

    def snapshots(self,source_id):
        with self.lock:
            self.sources.get_source(org_id=self.org_id,source_id=source_id)
            return [self.get(row['id']) for row in self.sources.list_snapshots(org_id=self.org_id,source_id=source_id)]

    def transition(self,snapshot_id,*,action,expected_revision,reason,actor_id,idempotency_key):
        reason=_text(reason,'状态处理说明',2048,required=True)
        with self.lock:
            entry=self.get(snapshot_id)
            if action=='mark_usable' and (not entry['material_available'] or entry['material']['collection_basis']=='unknown' or not entry['material']['collection_note']):
                raise SourceLibraryError('SOURCE_LIBRARY_BASIS_REQUIRED','材料或采集依据尚未补齐')
            self.sources.transition_snapshot(org_id=self.org_id,snapshot_id=snapshot_id,actor_id=actor_id,trace_id=uuid4().hex,
                idempotency_key=self._key(idempotency_key),action=action,expected_version=expected_revision,reason=reason)
            return self.get(snapshot_id)

    def declare_rights(self,snapshot_id,command,*,actor_id,idempotency_key):
        if not isinstance(command,dict) or set(command)-RIGHTS_FIELDS:
            raise SourceLibraryError('SOURCE_LIBRARY_INVALID','用途依据包含未知字段')
        with self.lock:
            entry=self.get(snapshot_id);material=entry['material']
            if material is None:raise SourceLibraryError('SOURCE_MATERIAL_UNAVAILABLE','缺少实际来源材料')
            value=deepcopy(command)
            for field in ('license_ref','contract_ref'):
                if value.get(field) and str(value[field]).lower().startswith(('http:','https:')):value[field]=_url(value[field],field)
            if isinstance(value.get('evidence_object_refs'),list):
                value['evidence_object_refs']=[_url(ref,'依据引用') if isinstance(ref,str) and ref.lower().startswith(('http:','https:')) else ref for ref in value['evidence_object_refs']]
            self.rights.create_version(org_id=self.org_id,rights_record_id=self._record_id(entry['source']['id']),
                source_snapshot_ids=[snapshot_id],actor_id=actor_id,trace_id=uuid4().hex,idempotency_key=self._key(idempotency_key),
                terms_snapshot_hash=sha256(material['terms_excerpt'].encode()).hexdigest() if material['terms_excerpt'] else None,
                policy_rule_version='content-source-library/v1',**value)
            return self.get(snapshot_id)

    def change_rights(self,snapshot_id,version_id,*,action,reason,expected_version,actor_id,idempotency_key):
        with self.lock:
            entry=self.get(snapshot_id);record_id=self._record_id(entry['source']['id'])
            args={'org_id':self.org_id,'rights_record_id':record_id,'version_id':version_id,'actor_id':actor_id,'trace_id':uuid4().hex,'idempotency_key':self._key(idempotency_key),'expected_version':expected_version}
            if action=='verify':self.rights.verify_version(verification_reason=reason,**args)
            else:self.rights.transition_version(action=action,reason=reason,**args)
            return self.get(snapshot_id)

    def resolve(self,snapshot_id,command,*,actor_id):
        with self.lock:
            entry=self.get(snapshot_id);material=entry['material'];snapshot=entry['snapshot'];version=entry['effective_rights']
            snapshot_id=snapshot['id']
            if material is None or snapshot['status']!='usable' or entry['source']['status'] in {'revoked','expired','blocked'}:
                raise SourceLibraryError('SOURCE_LIBRARY_NOT_USABLE','来源材料不可用，请先完成核对或处理状态')
            blocked={'revoked','expired','complaint_hold'}
            if entry['rights_record'] and (entry['rights_record']['status'] in blocked or not version and any(v['status'] in blocked for v in entry['rights_versions'])):
                raise SourceLibraryError('SOURCE_RIGHTS_BLOCKED','来源用途依据已失效或暂停')
            reasons=[];checks=[]
            from .service import _source_record, _platforms, _variant_locale
            language=str(command.get('language') or 'zh-CN')
            requested_use=command.get('source_use','derivative')
            if not isinstance(requested_use,str) or requested_use not in {'derivative','commercial'}:
                raise SourceLibraryError('SOURCE_LIBRARY_INVALID','平台草稿至少需要衍生用途依据，不能降为仅研究用途')
            region=_text(command.get('source_region','GLOBAL'),'目标地区',128,required=True)
            platforms=_platforms(command.get('platforms'))
            scopes=list(dict.fromkeys((_variant_locale(p,language),kind) for p in platforms
                for kind in (['text','video'] if p in {'YouTube','TikTok','抖音'} else ['text'])))
            if version is None:reasons.append('RIGHTS_REVIEW_REQUIRED')
            else:
                if snapshot_id not in version['source_snapshot_ids']:reasons.append('RIGHTS_SNAPSHOT_MISMATCH')
                for locale,kind in scopes:
                    check=self.guard.check_authorization(org_id=self.org_id,rights_record_version_id=version['id'],actor_id=actor_id,
                        trace_id=uuid4().hex,idempotency_key='library-use:'+uuid4().hex,region=region,
                        locale=locale,media=kind,use=requested_use)
                    reasons.extend(check['reason_codes']);checks.append(check)
            if any(reason in reasons for reason in ('RIGHTS_EXPIRED','RIGHTS_STATUS_EXPIRED','RIGHTS_STATUS_REVOKED','RIGHTS_STATUS_COMPLAINT_HOLD')):
                raise SourceLibraryError('SOURCE_RIGHTS_BLOCKED','来源用途依据已失效或暂停')
            result={**deepcopy(command),'source_url':material['source_url'],'source_text':material['excerpt'],'rights_basis':'','source_region':region}
            signals=_source_record(result)['signals']
            source={'kind':'operator_supplied_source','rights_status':'review_required' if reasons else 'verified_basis',
                'rights_basis':('待人工核对用途依据：'+','.join(dict.fromkeys(reasons))) if reasons else '已核验用途记录 '+version['id'],
                'source_url':material['source_url'],'excerpt':material['excerpt'],'excerpt_provided':True,'content_hash':entry['excerpt_hash'],
                'attribution':material['source_url'] or material['author'] or material['title'],'signals':signals,
                'library':{'source_id':entry['source']['id'],'snapshot_id':snapshot_id,'snapshot_hash':snapshot['content_hash'],
                    'collection_basis':material['collection_basis'],'collection_note':material['collection_note'],
                    'rights_version_id':version['id'] if version else None,'reason_codes':list(dict.fromkeys(reasons)),'checks':checks}}
            return result,source
