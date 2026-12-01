"""Incremental public-source polling bound to immutable C01 source snapshots.

Owner: team/content-studio + team/provenance. Never publishes or calls a model.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from html import unescape
from email.utils import parsedate_to_datetime
from hashlib import sha256
import ipaddress
import json
import re
import sqlite3
import unicodedata
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from uuid import UUID, uuid4

import httpx
from defusedxml import ElementTree as SafeET

from .source_import import MAX_SOURCE_BYTES, SourceImportError, _public_host, _readable_text
from .source_library import ContentSourceLibrary, SourceLibraryError, _text, _url

MIN_INTERVAL=3600
MAX_INTERVAL=7*24*3600
MAX_ITEMS=50
MIN_HOST_INTERVAL=60
LEASE_SECONDS=600
BACKOFF_MAX=24*3600
AUTOMATION_ACTOR='00000000-0000-4000-8000-000000000002'
TRACKERS={'gclid','fbclid'}
TRACK_RE=re.compile(r'^utm_.+$',re.I)
SAFE_ETAG=re.compile(r'^(?:W/)?"[\x21\x23-\x7e]{0,240}"$')


class CollectionError(ValueError):
    def __init__(self,code,message,*,retry_after=None):
        super().__init__(message);self.code=code;self.retry_after=retry_after


def _now():return datetime.now(timezone.utc)


def _stamp(value):
    return value.astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00','Z')


def _parse_time(value):
    if isinstance(value,datetime):return value.astimezone(timezone.utc)
    return datetime.fromisoformat(str(value).replace('Z','+00:00')).astimezone(timezone.utc)


def _canonical_url(value):
    safe=_url(value,'订阅/文章 URL')
    if not safe:raise CollectionError('COLLECTION_URL_REQUIRED','请填写公开 Feed 或网页 URL')
    parts=urlsplit(safe);host=parts.hostname.encode('idna').decode('ascii').lower().rstrip('.')
    try:
        address=ipaddress.ip_address(host)
        if not address.is_global:raise ValueError('non-public address')
    except ValueError as exc:
        if host in {'localhost','localhost.localdomain'} or host.endswith(('.localhost','.local','.internal')):
            raise CollectionError('COLLECTION_PRIVATE_HOST','来源地址必须是公开主机') from exc
        if str(exc)=='non-public address':raise CollectionError('COLLECTION_PRIVATE_HOST','来源地址必须是公开主机') from exc
    port=parts.port
    netloc=f'[{host}]' if ':' in host else host
    if port and not ((parts.scheme=='http' and port==80) or (parts.scheme=='https' and port==443)):
        netloc+=f':{port}'
    query=[(k,v) for k,v in parse_qsl(parts.query,keep_blank_values=True)
           if k.lower() not in TRACKERS and not TRACK_RE.fullmatch(k)]
    return urlunsplit((parts.scheme.lower(),netloc,parts.path or '/',urlencode(query,doseq=True),''))


def _tag(element,name):
    return next((child for child in element if child.tag.rsplit('}',1)[-1].lower()==name.lower()),None)


def _element_text(element):
    return '' if element is None else ''.join(element.itertext()).strip()


def _plain(value):
    if not value:return ''
    content=unescape(value).strip()
    if '<' in content and '>' in content:
        try:return _readable_text(content.encode('utf-8'), 'text/html')[1]
        except SourceImportError:pass
    return ' '.join(content.split())[:16000]


def parse_feed(body,feed_url):
    if not isinstance(body,(bytes,bytearray)) or len(body)>MAX_SOURCE_BYTES:
        raise CollectionError('COLLECTION_TOO_LARGE','Feed 响应超过 1.5 MB')
    try:
        root=SafeET.fromstring(body,forbid_dtd=True,forbid_entities=True,forbid_external=True)
    except Exception as exc:
        raise CollectionError('COLLECTION_INVALID_FEED','Feed XML 无效或包含禁用的外部实体') from exc
    root_name=root.tag.rsplit('}',1)[-1].lower()
    namespace=root.tag[1:].split('}',1)[0] if root.tag.startswith('{') else ''
    if (root_name not in {'rss','feed'} or
        root_name=='rss' and root.attrib.get('version') and not root.attrib['version'].startswith('2.') or
        root_name=='feed' and namespace!='http://www.w3.org/2005/Atom'):
        raise CollectionError('COLLECTION_UNSUPPORTED_FEED','仅支持 RSS 2.x 与 Atom 1.0')
    rows=[]
    for item in (element for element in root.iter() if element.tag.rsplit('}',1)[-1].lower() in {'item','entry'}):
        title=_plain(_element_text(_tag(item,'title')))[:300]
        summary_element=next((child for child in item if child.tag.rsplit('}',1)[-1].lower() in {'summary','description','encoded','content'}),None)
        excerpt=_plain(_element_text(summary_element))[:16000]
        links=[child for child in item if child.tag.rsplit('}',1)[-1].lower()=='link']
        link=next((child for child in links if child.attrib.get('rel','').lower() in {'','alternate'}),None)
        if link is None and root_name=='rss' and links:link=links[0]
        href=link.attrib.get('href') if link is not None else None
        if not href and link is not None:href=_element_text(link)
        # Keep item URLs untrusted until the per-item validation boundary so a
        # single unsafe link is recorded as rejected without losing its peers.
        url=urljoin(feed_url,href) if href else None
        guid=_element_text(_tag(item,'id')) or _element_text(_tag(item,'guid')) or url or ''
        stable_url=url or ''
        if stable_url:
            try:stable_url=_canonical_url(stable_url)
            except (CollectionError,SourceLibraryError):pass
        author=_element_text(_tag(item,'author'))
        if author:
            author=_element_text(_tag(_tag(item,'author'),'name')) or author
        if not author:author=_element_text(_tag(item,'creator'))
        published=_element_text(_tag(item,'published')) or _element_text(_tag(item,'updated')) or _element_text(_tag(item,'pubdate'))
        language=item.attrib.get('{http://www.w3.org/XML/1998/namespace}lang','')
        rows.append({'title':title,'author':author[:200],'excerpt':excerpt,'source_url':url,
                     'item_key_hash':sha256(json.dumps({'id':guid,'url':stable_url},ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest(),
                     'published_at':published[:64],'language':language})
        if len(rows)>MAX_ITEMS:break
    return rows


def _exact_hash(material):
    value={'source_url':material['source_url'],'title':material['title'],'author':material.get('author',''),
        'language':material['language'],'topics':material.get('topics',[]),'excerpt':unicodedata.normalize('NFC',material['excerpt']),
        'method':material.get('method','manual'),
        'collection_basis':material['collection_basis'],'collection_note':material['collection_note'],
        'terms_url':material.get('terms_url'),'terms_excerpt':material.get('terms_excerpt','')}
    canonical=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    return sha256(canonical.encode('utf-8')).hexdigest()


def _content_hash(material):
    value={'title':material['title'],'author':material.get('author',''),'language':material['language'],
        'topics':material.get('topics',[]),'excerpt':unicodedata.normalize('NFC',material['excerpt'])}
    canonical=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    return sha256(canonical.encode('utf-8')).hexdigest()


def _shingles(text):
    normalized=unicodedata.normalize('NFKC',text).casefold()
    visible=re.sub(r'[^\w\u3400-\u9fff]','',normalized)
    if len(visible)<80:return set()
    cjk=sum('\u3400'<=char<='\u9fff' for char in visible)
    if cjk/len(visible)>=.35:tokens=list(visible)
    else:tokens=re.findall(r'[\w]+',normalized)
    if len(tokens)<5:return set()
    return {tuple(tokens[index:index+5]) for index in range(len(tokens)-4)}


def _near(left,right):
    a=_shingles(left);b=_shingles(right)
    if not a or not b:return False
    return len(a&b)/len(a|b)>=.92


def _validators(headers):
    normalized={str(key).lower():str(value) for key,value in headers.items()}
    etag=normalized.get('etag','').strip();modified=normalized.get('last-modified','').strip()
    etag=etag if len(etag)<=256 and SAFE_ETAG.fullmatch(etag) else None
    try:
        date=parsedate_to_datetime(modified)
        modified=modified if date.tzinfo else None
    except (TypeError,ValueError,OverflowError):modified=None
    return etag,modified


class SourceCollectionService:
    def __init__(self,library:ContentSourceLibrary,*,fetcher=None,clock=_now):
        self.library=library;self.connection=library.connection;self.lock=library.lock
        self.fetcher=fetcher or self._fetch;self.clock=clock

    @staticmethod
    def _fetch(url,kind,etag=None,last_modified=None):
        host=_public_host(url)
        headers={'User-Agent':'AIContentWorkflowPublicSource/1.0','Accept':'application/atom+xml, application/rss+xml, application/xml, text/xml, text/html;q=0.8'}
        if etag:headers['If-None-Match']=etag
        if last_modified:headers['If-Modified-Since']=last_modified
        try:
            with httpx.Client(follow_redirects=False,timeout=8.0,trust_env=False,headers=headers) as client:
                with client.stream('GET',url) as response:
                    if response.status_code==304:return {'status':304,'headers':dict(response.headers),'body':b'','host':host}
                    if 300<=response.status_code<400:raise CollectionError('COLLECTION_REDIRECT_REQUIRES_REVIEW','公开来源重定向需人工检查')
                    if response.status_code==429 or response.status_code>=500:
                        retry=None
                        try:retry=int(response.headers.get('retry-after',''))
                        except ValueError:pass
                        raise CollectionError('COLLECTION_RETRYABLE','公开来源暂不可用，可延后重试',retry_after=retry)
                    if response.status_code>=400:raise CollectionError('COLLECTION_HTTP_ERROR','公开来源返回错误状态')
                    length=response.headers.get('content-length')
                    if length:
                        try:declared_length=int(length)
                        except ValueError as exc:raise CollectionError('COLLECTION_CONTENT_LENGTH','响应长度头无效') from exc
                        if declared_length>MAX_SOURCE_BYTES:raise CollectionError('COLLECTION_TOO_LARGE','响应超过 1.5 MB')
                    content_type=response.headers.get('content-type','').split(';',1)[0].lower().strip()
                    allowed=content_type in {'application/rss+xml','application/atom+xml','application/xml','text/xml'} or content_type.endswith('+xml') if kind=='rss_atom' else content_type in {'text/html','application/xhtml+xml','text/plain','application/json'}
                    if not allowed:raise CollectionError('COLLECTION_CONTENT_TYPE','公开来源类型与订阅不匹配')
                    chunks=[];total=0
                    for chunk in response.iter_bytes():
                        total+=len(chunk)
                        if total>MAX_SOURCE_BYTES:raise CollectionError('COLLECTION_TOO_LARGE','响应超过 1.5 MB')
                        chunks.append(chunk)
                    return {'status':response.status_code,'headers':dict(response.headers),'body':b''.join(chunks),'host':host,'content_type':content_type}
        except httpx.TimeoutException as exc:raise CollectionError('COLLECTION_TIMEOUT','公开来源请求超时，可延后重试',retry_after=60) from exc
        except httpx.HTTPError as exc:raise CollectionError('COLLECTION_NETWORK_ERROR','无法读取公开来源，可延后重试',retry_after=60) from exc

    def _command(self,org,key,actor,payload):
        if not isinstance(key,str) or not 1<=len(key.strip())<=160:raise CollectionError('IDEMPOTENCY_KEY_REQUIRED','请提供有效幂等键')
        key='collection:'+key.strip();encoded=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        digest=sha256(encoded.encode()).hexdigest()
        row=self.connection.execute('SELECT payload_hash,response,actor_id FROM studio_collection_commands WHERE org_id=? AND idempotency_key=?',(org,key)).fetchone()
        if row:
            if row['payload_hash']!=digest or row['actor_id']!=actor:raise CollectionError('IDEMPOTENCY_KEY_REUSED','幂等键已用于另一身份或另一命令')
            return json.loads(row['response']),True,digest,key
        return None,False,digest,key

    def _save_command(self,org,key,actor,digest,response):
        self.connection.execute('INSERT INTO studio_collection_commands VALUES(?,?,?,?,?,?)',(org,key,digest,actor,json.dumps(response,ensure_ascii=False,sort_keys=True),_stamp(self.clock())))

    def _emit(self,subscription_id,event_type,actor_id,payload,*,run_id=None,version=None):
        version=version or self.get_subscription(subscription_id)['revision']
        canonical=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        self.connection.execute('INSERT INTO studio_collection_events VALUES(?,?,?,?,?,?,?,?,?,?)',
            (str(uuid4()),self.library.org_id,subscription_id,run_id,event_type,version,str(UUID(str(actor_id))),
             _stamp(self.clock()),sha256(canonical.encode()).hexdigest(),canonical))

    def create_subscription(self,command,*,actor_id,idempotency_key):
        config=self._configuration(command)
        actor=str(UUID(str(actor_id)));org=self.library.org_id
        payload=config
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                prior,replayed,digest,key=self._command(org,idempotency_key,actor,payload)
                if replayed:
                    self.connection.commit();return self._project_subscription(prior)
                subscription_id=str(uuid4());now=_stamp(self.clock());next_poll=_stamp(self.clock())
                response={'subscription_id':subscription_id,'org_id':org,**payload,'status':'draft','revision':1,'next_poll_at':next_poll,
                    'last_poll_at':None,'last_status':None,'last_error_code':None,'failure_count':0,'etag':None,'last_modified':None,
                    'created_by':actor,'updated_by':actor,'created_at':now,'updated_at':now,'latest_run':None}
                self.connection.execute('INSERT INTO studio_source_subscriptions(subscription_id,org_id,canonical_url,collection_type,collection_basis,collection_note,terms_url,terms_excerpt,interval_seconds,status,revision,next_poll_at,created_by,updated_by,created_at,updated_at,payload) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (subscription_id,org,config['url'],config['type'],config['collection_basis'],config['collection_note'],config['terms_url'],config['terms_excerpt'],config['interval_seconds'],'draft',1,next_poll,actor,actor,now,now,json.dumps(response,ensure_ascii=False,sort_keys=True)))
                self._emit(subscription_id,'source.subscription.created',actor,{'event_type':'source.subscription.created','payload_hash':digest},version=1)
                self._save_command(org,key,actor,digest,response);self.connection.commit()
            except sqlite3.IntegrityError as exc:
                self.connection.rollback();raise CollectionError('COLLECTION_ALREADY_EXISTS','该规范 URL 已登记') from exc
            except Exception:self.connection.rollback();raise
            return self._project_subscription(response)

    @staticmethod
    def _configuration(command):
        allowed={'url','type','language','collection_basis','collection_note','terms_url','terms_excerpt','interval_seconds'}
        if not isinstance(command,dict) or set(command)-allowed:raise CollectionError('COLLECTION_INVALID','订阅登记包含未知字段')
        url=_canonical_url(command.get('url'));kind=command.get('type');language=_text(command.get('language'),'来源语言',32,required=True)
        if not re.fullmatch(r'[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*',language):raise CollectionError('COLLECTION_INVALID','来源语言无效')
        basis=command.get('collection_basis')
        if kind not in {'rss_atom','page_watch'} or basis not in {'owned','permission','open_license','public_reference'}:raise CollectionError('COLLECTION_INVALID','订阅类型或公开采集依据无效')
        note=_text(command.get('collection_note'),'采集依据说明',2048,required=True);terms=_text(command.get('terms_excerpt'),'条款摘录',16000)
        terms_url=_url(command.get('terms_url'),'条款链接');interval=command.get('interval_seconds',86400)
        if type(interval)is not int or not MIN_INTERVAL<=interval<=MAX_INTERVAL:raise CollectionError('COLLECTION_INVALID','轮询间隔须为 1 小时到 7 天')
        return {'url':url,'type':kind,'language':language,'collection_basis':basis,'collection_note':note,'terms_url':terms_url,'terms_excerpt':terms,'interval_seconds':interval}

    def update_subscription(self,subscription_id,command,*,actor_id,idempotency_key,expected_revision):
        identity=str(UUID(str(subscription_id)));actor=str(UUID(str(actor_id)));config=self._configuration(command)
        if type(expected_revision)is not int or expected_revision<1:raise CollectionError('COLLECTION_INVALID','订阅版本无效')
        self.recover_expired_leases()
        payload={'action':'edit','subscription_id':identity,'expected_revision':expected_revision,'configuration':config}
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                prior,replayed,digest,key=self._command(self.library.org_id,idempotency_key,actor,payload)
                if replayed:
                    self.connection.commit();return self._project_subscription(prior)
                current=self.get_subscription(identity)
                if current['revision']!=expected_revision:raise CollectionError('VERSION_CONFLICT','订阅内容已变化，请刷新后处理')
                if current['status']=='enabled':raise CollectionError('COLLECTION_MUST_PAUSE','修改订阅前请先暂停')
                lease=self.connection.execute('SELECT lease_owner FROM studio_source_subscriptions WHERE org_id=? AND subscription_id=?',(self.library.org_id,identity)).fetchone()
                if lease['lease_owner']:raise CollectionError('COLLECTION_BUSY','采集运行期间不能修改订阅配置')
                now=_stamp(self.clock());value={**current,**config,'revision':expected_revision+1,'updated_at':now,'updated_by':actor,'last_status':None,'last_error_code':None}
                self.connection.execute('UPDATE studio_source_subscriptions SET canonical_url=?,collection_type=?,collection_basis=?,collection_note=?,terms_url=?,terms_excerpt=?,interval_seconds=?,revision=?,next_poll_at=?,last_status=NULL,last_error_code=NULL,etag=NULL,last_modified=NULL,failure_count=0,updated_by=?,updated_at=?,payload=? WHERE org_id=? AND subscription_id=? AND revision=?',
                    (config['url'],config['type'],config['collection_basis'],config['collection_note'],config['terms_url'],config['terms_excerpt'],config['interval_seconds'],expected_revision+1,now,actor,now,json.dumps(value,ensure_ascii=False,sort_keys=True),self.library.org_id,identity,expected_revision))
                self._emit(identity,'source.subscription.updated',actor,{'revision':value['revision'],'configuration_hash':digest},version=value['revision'])
                self._save_command(self.library.org_id,key,actor,digest,self._project_subscription(value));self.connection.commit();return self._project_subscription(value)
            except sqlite3.IntegrityError as exc:
                self.connection.rollback();raise CollectionError('COLLECTION_ALREADY_EXISTS','该规范 URL 已登记') from exc
            except Exception:self.connection.rollback();raise

    def list_subscriptions(self):
        with self.lock:
            rows=self.connection.execute('SELECT payload FROM studio_source_subscriptions WHERE org_id=? ORDER BY updated_at DESC,subscription_id',(self.library.org_id,)).fetchall()
            items=[]
            for row in rows:
                value=self._project_subscription(json.loads(row['payload']))
                recent=self.connection.execute('SELECT payload FROM studio_collection_runs WHERE org_id=? AND subscription_id=? ORDER BY started_at DESC LIMIT 1',
                    (self.library.org_id,value['subscription_id'])).fetchone()
                value['latest_run']=json.loads(recent['payload']) if recent else None
                items.append(value)
            return {'items':items,'total':len(items)}

    @staticmethod
    def _project_subscription(value):
        return {key:item for key,item in value.items() if key not in {'etag','last_modified','failure_count','lease_owner','lease_until'}}

    def get_subscription(self,subscription_id):
        try:identity=str(UUID(str(subscription_id)))
        except (TypeError,ValueError) as exc:raise CollectionError('COLLECTION_NOT_FOUND','未找到此来源订阅') from exc
        with self.lock:
            row=self.connection.execute('SELECT payload FROM studio_source_subscriptions WHERE org_id=? AND subscription_id=?',(self.library.org_id,identity)).fetchone()
            if not row:raise CollectionError('COLLECTION_NOT_FOUND','未找到此来源订阅')
            return json.loads(row['payload'])

    def get_public_subscription(self,subscription_id):
        return self._project_subscription(self.get_subscription(subscription_id))

    def transition(self,subscription_id,*,action,expected_revision,reason,actor_id,idempotency_key):
        identity=str(UUID(str(subscription_id)));actor=str(UUID(str(actor_id)))
        if action not in {'enable','pause'}:raise CollectionError('COLLECTION_INVALID','订阅动作无效')
        reason=_text(reason,'处理说明',2048,required=True)
        if type(expected_revision)is not int or expected_revision<1:raise CollectionError('COLLECTION_INVALID','订阅版本无效')
        self.recover_expired_leases()
        with self.lock:
            org=self.library.org_id;payload={'action':action,'subscription_id':identity,'expected_revision':expected_revision,'reason':reason}
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                prior,replayed,digest,key=self._command(org,idempotency_key,actor,payload)
                if replayed:
                    self.connection.commit();return self._project_subscription(prior)
                current=self.get_subscription(identity)
                if current['revision']!=expected_revision:raise CollectionError('VERSION_CONFLICT','订阅内容已变化，请刷新后处理')
                active_lease=self.connection.execute('SELECT lease_owner FROM studio_source_subscriptions WHERE org_id=? AND subscription_id=?',(org,identity)).fetchone()
                if action=='pause' and active_lease['lease_owner']:
                    # A worker already holding the lease must finish or expire before
                    # the user changes the subscription's approval state.
                    raise CollectionError('COLLECTION_BUSY','采集运行期间不能暂停订阅')
                value={**current,'status':'enabled' if action=='enable' else 'paused',
                       'revision':current['revision']+1,'updated_by':actor,'updated_at':_stamp(self.clock()),'review_reason':reason}
                cursor=self.connection.execute('UPDATE studio_source_subscriptions SET status=?,revision=?,updated_by=?,updated_at=?,payload=? WHERE org_id=? AND subscription_id=? AND revision=?',
                    (value['status'],value['revision'],actor,value['updated_at'],json.dumps(value,ensure_ascii=False,sort_keys=True),org,identity,expected_revision))
                if cursor.rowcount!=1:raise CollectionError('VERSION_CONFLICT','订阅内容已变化，请刷新后处理')
                self._emit(identity,'source.subscription.enabled' if action=='enable' else 'source.subscription.paused',actor,
                    {'action':action,'reason':reason,'status':value['status'],'revision':value['revision']},version=value['revision'])
                self._save_command(org,key,actor,digest,self._project_subscription(value));self.connection.commit();return self._project_subscription(value)
            except Exception:self.connection.rollback();raise

    def _reserve_host(self,host):
        now=self.clock();stamp=_stamp(now);allowed=_stamp(now+timedelta(seconds=MIN_HOST_INTERVAL))
        row=self.connection.execute('SELECT next_allowed_at FROM studio_collection_hosts WHERE org_id=? AND host=?',(self.library.org_id,host)).fetchone()
        if row and _parse_time(row['next_allowed_at'])>now:raise CollectionError('COLLECTION_RATE_LIMITED','此来源域名刚刚读取过，请稍后再试',retry_after=MIN_HOST_INTERVAL)
        self.connection.execute('INSERT INTO studio_collection_hosts VALUES(?,?,?,?) ON CONFLICT(org_id,host) DO UPDATE SET last_attempt_at=excluded.last_attempt_at,next_allowed_at=excluded.next_allowed_at',
            (self.library.org_id,host,stamp,allowed))

    def _claim(self,subscription_id,actor_id,*,force,idempotency_key=None,command_payload=None):
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                digest=key=None
                if idempotency_key:
                    prior,replayed,digest,key=self._command(self.library.org_id,idempotency_key,str(UUID(str(actor_id))),command_payload)
                    if replayed:
                        self.connection.commit();return prior,None,None,None
                sub=self.get_subscription(subscription_id);now=self.clock();stamp=_stamp(now)
                if sub['status']!='enabled':raise CollectionError('COLLECTION_NOT_ENABLED','此订阅尚未审核启用')
                row=self.connection.execute('SELECT lease_until FROM studio_source_subscriptions WHERE org_id=? AND subscription_id=?',(self.library.org_id,sub['subscription_id'])).fetchone()
                if row['lease_until'] and _parse_time(row['lease_until'])>now:raise CollectionError('COLLECTION_BUSY','此订阅已有采集任务在运行')
                if not force and _parse_time(sub['next_poll_at'])>now:raise CollectionError('COLLECTION_NOT_DUE','此订阅尚未到下次检查时间')
                host=urlsplit(sub['url']).hostname
                self._reserve_host(host)
                run_id=str(uuid4());lease=_stamp(now+timedelta(seconds=LEASE_SECONDS))
                cur=self.connection.execute('UPDATE studio_source_subscriptions SET lease_owner=?,lease_until=? WHERE org_id=? AND subscription_id=? AND (lease_until IS NULL OR lease_until<=?)',
                    (run_id,lease,self.library.org_id,sub['subscription_id'],stamp))
                if cur.rowcount!=1:raise CollectionError('COLLECTION_BUSY','此订阅已有采集任务在运行')
                started={'run_id':run_id,'subscription_id':sub['subscription_id'],'status':'running','started_at':stamp,'finished_at':None,
                    'item_count':0,'new':0,'updated':0,'exact_duplicate':0,'near_duplicate':0,'changed_near_duplicate':0,
                    'rejected':0,'error_code':None,'response_hash':None,'next_poll_at':None}
                self.connection.execute('INSERT INTO studio_collection_runs(run_id,org_id,subscription_id,actor_id,status,started_at,payload) VALUES(?,?,?,?,?,?,?)',
                    (run_id,self.library.org_id,sub['subscription_id'],str(UUID(str(actor_id))),'running',stamp,json.dumps(started,ensure_ascii=False,sort_keys=True)))
                self._emit(sub['subscription_id'],'source.collection.started',actor_id,{'run_id':run_id,'started_at':stamp},run_id=run_id,version=sub['revision'])
                self.connection.commit()
                return sub,run_id,digest,key
            except Exception:self.connection.rollback();raise

    def _candidate_items(self,sub,response,run_id):
        if sub['type']=='rss_atom':
            return parse_feed(response['body'],sub['url'])
        title,excerpt,_=_readable_text(response['body'],response['content_type'])
        item={'title':title[:300] or urlsplit(sub['url']).hostname,'author':'','language':sub['language'],'topics':[],'source_url':sub['url'],
            'excerpt':excerpt,'published_at':'','response_hash':sha256(response['body']).hexdigest(),
            'item_key_hash':sha256(sub['url'].encode()).hexdigest()}
        return [item]

    def _events_existing(self,sub,material_hash):
        rows=self.connection.execute('SELECT d.payload FROM studio_collection_decisions d WHERE d.org_id=? AND d.exact_hash=? AND d.status IN (\'new\',\'updated\',\'exact_duplicate\',\'near_duplicate\',\'changed_near_duplicate\') ORDER BY d.occurred_at DESC',
            (self.library.org_id,material_hash)).fetchall()
        return [json.loads(row['payload']) for row in rows]

    def _candidate(self,sub,run_id,item,fetched_at,response_hash,actor_id):
        with self.lock:return self._candidate_locked(sub,run_id,item,fetched_at,response_hash,actor_id)

    def _candidate_locked(self,sub,run_id,item,fetched_at,response_hash,actor_id):
        if not item.get('title') or not item.get('excerpt') or not item.get('source_url'):
            raise CollectionError('COLLECTION_ITEM_INCOMPLETE','来源项目缺少标题、正文或文章链接')
        url=_canonical_url(item['source_url']);existing=self.connection.execute(
            'SELECT o.* FROM studio_collection_observations o WHERE o.org_id=? AND o.subscription_id=? AND o.item_key=?',
            (self.library.org_id,sub['subscription_id'],item['item_key_hash'])).fetchone()
        if existing and existing['canonical_url']!=url:
            raise CollectionError('COLLECTION_IDENTITY_CHANGED','Feed 项目编号改变了文章链接，需人工核对')
        material={'title':item['title'][:300],'author':item.get('author','')[:200],'language':item.get('language') or sub['language'],
            'topics':item.get('topics',[]),'source_url':url,'excerpt':item['excerpt'][:16000],'method':sub['type'],
            'collection_basis':sub['collection_basis'],'collection_note':sub['collection_note'],'terms_url':sub['terms_url'],
            'terms_excerpt':sub['terms_excerpt'],'published_at':item.get('published_at','')}
        exact=_exact_hash(material);content_digest=_content_hash(material)
        same_url_exact=self.connection.execute('SELECT * FROM studio_collection_observations WHERE org_id=? AND canonical_url=? AND exact_hash=? ORDER BY last_seen_at DESC LIMIT 1',
            (self.library.org_id,url,exact)).fetchone()
        if existing and existing['exact_hash']==exact:
            same_url_exact=existing
        matched_snapshot=same_url_exact['snapshot_id'] if same_url_exact else None
        if matched_snapshot is None:
            source_match=self.connection.execute('SELECT s.id AS source_id,p.id AS snapshot_id,p.content_hash,m.content_hash AS material_hash,m.material_json FROM sources s JOIN source_snapshots p ON p.source_id=s.id JOIN studio_source_materials m ON m.snapshot_id=p.id WHERE s.org_id=? AND s.canonical_url=? ORDER BY p.created_at DESC',
                (self.library.org_id,url)).fetchall()
            for row in source_match:
                saved=self._verified_material(row)
                if saved and _exact_hash(saved)==exact:
                    matched_snapshot=row['snapshot_id'];break
        if matched_snapshot:
            self._record_exact_url(sub,run_id,item,exact,url,matched_snapshot,existing,same_url_exact,actor_id)
            return 'exact_duplicate'

        same_url_history=self.connection.execute('SELECT * FROM studio_collection_observations WHERE org_id=? AND canonical_url=? ORDER BY last_seen_at DESC LIMIT 1',
            (self.library.org_id,url)).fetchone()
        same_url_source=self.connection.execute('SELECT s.id AS source_id,p.id AS snapshot_id FROM sources s LEFT JOIN source_snapshots p ON p.source_id=s.id WHERE s.org_id=? AND s.canonical_url=? ORDER BY p.created_at DESC LIMIT 1',
            (self.library.org_id,url)).fetchone()
        duplicate=False;near=False;match=None
        candidates=self.connection.execute('SELECT p.id AS snapshot_id,p.content_hash,m.content_hash AS material_hash,m.material_json FROM source_snapshots p JOIN studio_source_materials m ON m.snapshot_id=p.id WHERE p.org_id=? ORDER BY p.created_at DESC',
            (self.library.org_id,)).fetchall()
        saved_materials=[]
        for row in candidates:
            saved=self._verified_material(row)
            if saved:saved_materials.append((row['snapshot_id'],saved))
        exact_match=next((snapshot_id for snapshot_id,saved in saved_materials if _content_hash(saved)==content_digest),None)
        current_excerpt=unicodedata.normalize('NFKC',material['excerpt'])
        near_match=next((snapshot_id for snapshot_id,saved in saved_materials
                         if len(re.sub(r'\s','',current_excerpt))>=80 and len(re.sub(r'\s','',unicodedata.normalize('NFKC',saved['excerpt'])))>=80
                         and _near(material['title']+' '+material['excerpt'],saved['title']+' '+saved['excerpt'])),None)
        if exact_match:match=exact_match;duplicate=True
        elif near_match:match=near_match;near=True

        source_id=same_url_source['source_id'] if same_url_source else None
        previous_snapshot=(existing or same_url_history)['snapshot_id'] if (existing or same_url_history) else same_url_source['snapshot_id'] if same_url_source else 'initial'
        key='item:'+sha256(f"{sub['subscription_id']}|{item['item_key_hash']}|{exact}|{previous_snapshot}".encode()).hexdigest()
        collected={'kind':sub['type'],'subscription_id':sub['subscription_id'],'run_id':run_id,'item_key_hash':item['item_key_hash'],
                   'fetched_at':fetched_at,'response_hash':item.get('response_hash') or response_hash}
        entry=self.library.capture({**material,'method':'manual'},actor_id=actor_id,idempotency_key=key,source_id=source_id,_collection=collected)
        snapshot=entry['snapshot']['id']
        has_same_url=bool(existing or same_url_history or same_url_source)
        status=('changed_near_duplicate' if near else 'updated') if has_same_url else ('near_duplicate' if near else 'exact_duplicate' if duplicate else 'new')
        related_snapshot=match if near or duplicate else same_url_history['snapshot_id'] if same_url_history else same_url_source['snapshot_id'] if same_url_source else None
        decision_related=related_snapshot or snapshot
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            if existing:
                self.connection.execute('UPDATE studio_collection_observations SET exact_hash=?,snapshot_id=?,last_seen_at=?,seen_count=seen_count+1,relation=?,related_snapshot_id=? WHERE org_id=? AND subscription_id=? AND item_key=?',
                    (exact,snapshot,_stamp(self.clock()),status,related_snapshot,self.library.org_id,sub['subscription_id'],item['item_key_hash']))
            else:
                now=_stamp(self.clock())
                self.connection.execute('INSERT INTO studio_collection_observations VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                    (sub['subscription_id'],self.library.org_id,item['item_key_hash'],url,exact,snapshot,now,now,1,status,related_snapshot))
            self._insert_decision(sub,run_id,item,status,exact,decision_related,snapshot,actor_id,url)
            self.connection.commit()
        except Exception:self.connection.rollback();raise
        return status

    def _verified_material(self,row):
        try:
            raw=row['material_json'].encode('utf-8') if row['material_json'] else b''
            if not raw:return None
            if sha256(raw).hexdigest()!=row['content_hash'] or row['material_hash']!=row['content_hash']:
                raise SourceLibraryError('SOURCE_MATERIAL_HASH_MISMATCH','已有来源材料校验失败，停止重复比较')
            saved=json.loads(raw)
        except (UnicodeEncodeError,ValueError) as exc:
            if isinstance(exc,SourceLibraryError):raise
            raise SourceLibraryError('SOURCE_MATERIAL_INVALID','已有来源材料格式无效，停止重复比较') from exc
        if not isinstance(saved,dict) or not isinstance(saved.get('excerpt'),str) or not isinstance(saved.get('title'),str) or not isinstance(saved.get('language'),str):
            raise SourceLibraryError('SOURCE_MATERIAL_INVALID','已有来源材料字段无效，停止重复比较')
        return saved

    def _record_exact_url(self,sub,run_id,item,exact,url,snapshot,existing,matched,actor_id):
        status='exact_duplicate';now=_stamp(self.clock())
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            touched=set()
            for row in (matched,existing):
                if row is None:continue
                identity=(row['subscription_id'],row['item_key'])
                if identity in touched:continue
                touched.add(identity)
                self.connection.execute('UPDATE studio_collection_observations SET exact_hash=?,snapshot_id=?,last_seen_at=?,seen_count=seen_count+1,relation=?,related_snapshot_id=? WHERE org_id=? AND subscription_id=? AND item_key=?',
                    (exact,snapshot,now,status,snapshot,self.library.org_id,row['subscription_id'],row['item_key']))
            if existing is None:
                self.connection.execute('INSERT INTO studio_collection_observations VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                    (sub['subscription_id'],self.library.org_id,item['item_key_hash'],url,exact,snapshot,now,now,1,status,snapshot))
            self._insert_decision(sub,run_id,item,status,exact,snapshot,snapshot,actor_id,url)
            self.connection.commit()
        except Exception:self.connection.rollback();raise

    def _insert_decision(self,sub,run_id,item,status,exact,related,snapshot,actor_id,url):
        decision={'run_id':run_id,'item_key_hash':item['item_key_hash'],'status':status,'exact_hash':exact,
            'related_snapshot_id':related,'snapshot_id':snapshot,'source_url':url,'title':item.get('title','')[:300],'reason_code':None}
        self.connection.execute('INSERT INTO studio_collection_decisions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (str(uuid4()),self.library.org_id,sub['subscription_id'],run_id,item['item_key_hash'],status,exact,
             related,snapshot,None,_stamp(self.clock()),str(UUID(str(actor_id))),json.dumps(decision,ensure_ascii=False,sort_keys=True)))

    def run_subscription(self,subscription_id,*,actor_id,idempotency_key=None,force=False):
        actor=str(UUID(str(actor_id)));self.recover_expired_leases();sub=self.get_subscription(subscription_id)
        command_payload={'subscription_id':sub['subscription_id'],'force':bool(force)} if idempotency_key else None
        sub,run_id,digest,key=self._claim(sub['subscription_id'],actor,force=force,idempotency_key=idempotency_key,command_payload=command_payload)
        if run_id is None:return sub
        counts={'new':0,'updated':0,'exact_duplicate':0,'near_duplicate':0,'changed_near_duplicate':0,'rejected':0}
        at=_stamp(self.clock());response_hash=None;new_etag=None;new_modified=None;error=None;failed=False;not_modified=False
        try:
            response=self.fetcher(sub['url'],sub['type'],sub.get('etag'),sub.get('last_modified'))
            if response.get('status')==304:
                items=[];not_modified=True;new_etag,new_modified=_validators(response.get('headers',{}))
            else:
                body=response.get('body')
                if not isinstance(body,(bytes,bytearray)) or len(body)>MAX_SOURCE_BYTES:raise CollectionError('COLLECTION_TOO_LARGE','来源响应超过大小上限')
                response_hash=sha256(body).hexdigest();new_etag,new_modified=_validators(response.get('headers',{}))
                items=self._candidate_items(sub,response,run_id)
            for item in items[:MAX_ITEMS]:
                try:
                    if not item.get('item_key_hash'):
                        item['item_key_hash']=sha256((item.get('source_url','')+'|'+item.get('title','')).encode('utf-8')).hexdigest()
                    status=self._candidate(sub,run_id,item,at,response_hash,actor);counts[status]+=1
                except (CollectionError,SourceLibraryError,SourceImportError,ValueError) as exc:
                    counts['rejected']+=1;self._record_rejection(sub,run_id,item,actor,getattr(exc,'code','COLLECTION_ITEM_INVALID'))
            result_status='partial' if counts['rejected'] else 'completed'
        except CollectionError as exc:
            error=exc.code;failed=True;result_status='failed'
            retry=max(60,min(BACKOFF_MAX,exc.retry_after or 60))
        except (SourceImportError,httpx.HTTPError,TimeoutError) as exc:
            error=getattr(exc,'code','COLLECTION_NETWORK_ERROR');failed=True;result_status='failed';retry=60
        except Exception:
            error='COLLECTION_INTERNAL_ERROR';failed=True;result_status='failed';retry=60
        finished=self.clock();finished_stamp=_stamp(finished)
        with self.lock:
            row=self.connection.execute('SELECT failure_count,revision,status,payload FROM studio_source_subscriptions WHERE org_id=? AND subscription_id=?',(self.library.org_id,sub['subscription_id'])).fetchone()
            current=json.loads(row['payload']);new_revision=row['revision']+1
            failures=(row['failure_count']+1) if failed else 0
            delay=min(BACKOFF_MAX,MAX_INTERVAL if failed else sub['interval_seconds'])
            if failed:delay=min(BACKOFF_MAX,max(retry,60*2**min(row['failure_count'],10)))
            next_poll=_stamp(finished+timedelta(seconds=delay))
            saved_etag=(new_etag if new_etag is not None else sub.get('etag')) if not_modified and not failed else new_etag if not failed else sub.get('etag')
            saved_modified=(new_modified if new_modified is not None else sub.get('last_modified')) if not_modified and not failed else new_modified if not failed else sub.get('last_modified')
            payload={'run_id':run_id,'subscription_id':sub['subscription_id'],'status':result_status,'started_at':at,'finished_at':finished_stamp,
                'item_count':sum(counts.values()),**counts,'error_code':error,'response_hash':response_hash,'next_poll_at':next_poll}
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                self.connection.execute('UPDATE studio_collection_runs SET status=?,finished_at=?,item_count=?,new_count=?,updated_count=?,duplicate_count=?,near_duplicate_count=?,rejected_count=?,error_code=?,response_hash=?,payload=? WHERE run_id=? AND status=\'running\'',
                    (result_status,finished_stamp,sum(counts.values()),counts['new'],counts['updated'],counts['exact_duplicate'],counts['near_duplicate']+counts['changed_near_duplicate'],counts['rejected'],error,response_hash,json.dumps(payload,ensure_ascii=False,sort_keys=True),run_id))
                self.connection.execute('UPDATE studio_source_subscriptions SET next_poll_at=?,last_poll_at=?,last_status=?,last_error_code=?,etag=?,last_modified=?,failure_count=?,lease_owner=NULL,lease_until=NULL,revision=revision+1,updated_at=?,payload=? WHERE org_id=? AND subscription_id=?',
                    (next_poll,finished_stamp,result_status,error,saved_etag,saved_modified,failures,finished_stamp,
                     json.dumps({**current,'next_poll_at':next_poll,'last_poll_at':finished_stamp,'last_status':result_status,'last_error_code':error,
                        'etag':saved_etag,'last_modified':saved_modified,
                        'failure_count':failures,'revision':new_revision,'updated_at':finished_stamp},ensure_ascii=False,sort_keys=True),self.library.org_id,sub['subscription_id']))
                event_type={'completed':'source.collection.completed','partial':'source.collection.partial','failed':'source.collection.failed'}[result_status]
                self._emit(sub['subscription_id'],event_type,actor,payload,run_id=run_id,version=new_revision)
                if idempotency_key:self._save_command(self.library.org_id,key,actor,digest,payload)
                self.connection.commit()
            except Exception:self.connection.rollback();raise
        return payload

    def _record_rejection(self,sub,run_id,item,actor,code):
        try:source_url=_canonical_url(item.get('source_url'))
        except (CollectionError,SourceLibraryError,ValueError):source_url=None
        item_key=item.get('item_key_hash')
        if not isinstance(item_key,str) or not re.fullmatch(r'[0-9a-f]{64}',item_key):
            item_key=sha256((str(item.get('source_url',''))+'|'+str(item.get('title',''))).encode('utf-8')).hexdigest()
        payload={'run_id':run_id,'item_key_hash':item_key,'status':'rejected','exact_hash':None,'related_snapshot_id':None,
                 'snapshot_id':None,'source_url':source_url,'title':str(item.get('title',''))[:300],'reason_code':code,
                 'input_hash':sha256(json.dumps(item,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()}
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                self.connection.execute('INSERT INTO studio_collection_decisions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (str(uuid4()),self.library.org_id,sub['subscription_id'],run_id,item_key,'rejected',None,None,None,code,
                     _stamp(self.clock()),actor,json.dumps(payload,ensure_ascii=False,sort_keys=True)))
                self.connection.commit()
            except Exception:self.connection.rollback();raise
        return payload

    def run_due(self,*,actor_id=AUTOMATION_ACTOR,limit=20):
        if type(limit)is not int or not 1<=limit<=100:raise CollectionError('COLLECTION_INVALID','采集批量限制无效')
        self.recover_expired_leases()
        now=_stamp(self.clock())
        with self.lock:
            rows=self.connection.execute('SELECT subscription_id FROM studio_source_subscriptions WHERE org_id=? AND status=\'enabled\' AND next_poll_at<=? AND (lease_until IS NULL OR lease_until<=?) ORDER BY next_poll_at LIMIT ?',
                (self.library.org_id,now,now,limit)).fetchall()
        results=[]
        for row in rows:
            try:results.append(self.run_subscription(row['subscription_id'],actor_id=actor_id,force=False))
            except CollectionError as exc:results.append({'subscription_id':row['subscription_id'],'status':'skipped','error_code':exc.code})
            except Exception:results.append({'subscription_id':row['subscription_id'],'status':'failed','error_code':'COLLECTION_INTERNAL_ERROR'})
        return {'runs':results,'count':len(results)}

    def list_runs(self,subscription_id,*,limit=50):
        sub=self.get_subscription(subscription_id)
        if type(limit)is not int or not 1<=limit<=200:raise CollectionError('COLLECTION_INVALID','运行记录页大小无效')
        with self.lock:
            rows=self.connection.execute('SELECT payload FROM studio_collection_runs WHERE org_id=? AND subscription_id=? ORDER BY started_at DESC LIMIT ?',
                (self.library.org_id,sub['subscription_id'],limit)).fetchall()
            return tuple(json.loads(row['payload']) for row in rows)

    def get_run(self,run_id):
        try:identity=str(UUID(str(run_id)))
        except (ValueError,TypeError) as exc:raise CollectionError('COLLECTION_NOT_FOUND','未找到本次采集') from exc
        with self.lock:
            row=self.connection.execute('SELECT payload FROM studio_collection_runs WHERE org_id=? AND run_id=?',(self.library.org_id,identity)).fetchone()
            if not row:raise CollectionError('COLLECTION_NOT_FOUND','未找到本次采集')
            payload=json.loads(row['payload'])
            decisions=self.connection.execute('SELECT payload FROM studio_collection_decisions WHERE org_id=? AND run_id=? ORDER BY occurred_at,decision_id',(self.library.org_id,identity)).fetchall()
            payload['decisions']=[json.loads(decision['payload']) for decision in decisions]
            return payload

    def recover_expired_leases(self):
        now=self.clock();stamp=_stamp(now);recovered=[]
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                rows=self.connection.execute('SELECT subscription_id,lease_owner,lease_until,revision,failure_count,payload FROM studio_source_subscriptions WHERE org_id=? AND lease_until IS NOT NULL AND lease_until<=?',(self.library.org_id,stamp)).fetchall()
                for row in rows:
                    sub=json.loads(row['payload']);run_id=row['lease_owner']
                    run=self.connection.execute('SELECT payload,status,started_at FROM studio_collection_runs WHERE run_id=? AND org_id=?',(run_id,self.library.org_id)).fetchone()
                    run_payload={'run_id':run_id,'subscription_id':row['subscription_id'],'status':'interrupted','started_at':row['lease_until'],
                        'finished_at':stamp,'item_count':0,'new':0,'updated':0,'exact_duplicate':0,'near_duplicate':0,
                        'changed_near_duplicate':0,'rejected':0,'error_code':'COLLECTION_WORKER_INTERRUPTED','response_hash':None}
                    if run and run['status']=='running':
                        run_payload['started_at']=run['started_at']
                        original=json.loads(run['payload'] or '{}');run_payload={**original,**run_payload}
                        self.connection.execute('UPDATE studio_collection_runs SET status=\'interrupted\',finished_at=?,error_code=\'COLLECTION_WORKER_INTERRUPTED\',payload=? WHERE run_id=? AND status=\'running\'',
                            (stamp,json.dumps(run_payload,ensure_ascii=False,sort_keys=True),run_id))
                    failures=row['failure_count']+1;delay=min(BACKOFF_MAX,60*2**min(row['failure_count'],15));next_poll=_stamp(now+timedelta(seconds=delay));revision=row['revision']+1
                    sub={**sub,'next_poll_at':next_poll,'last_poll_at':stamp,'last_status':'interrupted','last_error_code':'COLLECTION_WORKER_INTERRUPTED',
                         'failure_count':failures,'lease_owner':None,'lease_until':None,'revision':revision,'updated_at':stamp}
                    self.connection.execute('UPDATE studio_source_subscriptions SET lease_owner=NULL,lease_until=NULL,next_poll_at=?,last_poll_at=?,last_status=\'interrupted\',last_error_code=\'COLLECTION_WORKER_INTERRUPTED\',failure_count=?,revision=?,updated_at=?,payload=? WHERE org_id=? AND subscription_id=?',
                        (next_poll,stamp,failures,revision,stamp,json.dumps(sub,ensure_ascii=False,sort_keys=True),self.library.org_id,row['subscription_id']))
                    self._emit(row['subscription_id'],'source.collection.interrupted',AUTOMATION_ACTOR,run_payload,run_id=run_id,version=revision)
                    recovered.append(row['subscription_id'])
                self.connection.commit()
            except Exception:self.connection.rollback();raise
        return tuple(recovered)
