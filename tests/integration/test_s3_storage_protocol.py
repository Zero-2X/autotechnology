"""Real boto3 HTTP requests against a synthetic loopback S3 protocol fixture.

This verifies the adapter and SDK wire contract, not a deployed S3 vendor.
Every credential is synthetic and the fixture binds only to 127.0.0.1.
"""
import base64
from contextlib import contextmanager
from hashlib import md5,sha256
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from threading import RLock,Thread
from urllib.parse import parse_qs,unquote,urlsplit

import pytest

from infra.foundation.s3_storage import S3Storage
from infra.foundation.storage import StorageSettings,StorageAccessError,StorageConflictError,StorageError,StorageNotFoundError


@contextmanager
def endpoint():
    state={'objects':{},'requests':[],'sequence':0,'tamper':False};lock=RLock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def parsed(self):
            url=urlsplit(self.path);return unquote(url.path).lstrip('/'),parse_qs(url.query)
        def answer(self,status,body=b'',headers=None):
            self.send_response(status)
            for key,value in (headers or {}).items():self.send_header(key,str(value))
            self.send_header('Content-Length',str(len(body)));self.end_headers()
            if self.command!='HEAD' and body:self.wfile.write(body)
        def error(self,code,status):
            self.answer(status,f'<Error><Code>{code}</Code><Message>Synthetic storage fixture</Message></Error>'.encode(),{'Content-Type':'application/xml'})
        def do_PUT(self):
            key,_=self.parsed();body=self.rfile.read(int(self.headers['Content-Length']))
            with lock:
                state['requests'].append(('PUT',key,dict(self.headers)))
                if self.headers.get('If-None-Match')=='*' and key in state['objects']:
                    self.error('PreconditionFailed',412);return
                if self.headers.get('x-amz-checksum-sha256')!=base64.b64encode(sha256(body).digest()).decode():
                    self.error('BadDigest',400);return
                state['sequence']+=1
                item={'body':body,'version':f"version-{state['sequence']}",'etag':'"'+md5(body).hexdigest()+'"',
                    'content_type':self.headers.get('Content-Type','application/octet-stream'),
                    'metadata':{k.lower():v for k,v in self.headers.items() if k.lower().startswith('x-amz-meta-')}}
                state['objects'][key]=item
                self.answer(200,headers={'ETag':item['etag'],'x-amz-version-id':item['version']})
        def read(self):
            key,query=self.parsed()
            with lock:
                state['requests'].append((self.command,key,query))
                item=state['objects'].get(key)
                if item is None:self.error('NoSuchKey',404);return
                if query.get('versionId',[item['version']])[0]!=item['version']:
                    self.error('NoSuchVersion',404);return
                if self.headers.get('If-Match',item['etag'])!=item['etag']:
                    self.error('PreconditionFailed',412);return
                headers={**item['metadata'],'Content-Type':item['content_type'],'ETag':item['etag'],'x-amz-version-id':item['version']}
                data=item['body']
                if state['tamper'] and '/objects/' in key and self.command=='GET':data=b'!'*len(data)
                self.answer(200,data,headers)
        def do_HEAD(self):self.read()
        def do_GET(self):self.read()
        def do_DELETE(self):
            key,query=self.parsed()
            with lock:
                state['requests'].append(('DELETE',key,{**query,'ifMatch':self.headers.get('If-Match')}))
                item=state['objects'].get(key)
                if item is None:self.error('NoSuchKey',404);return
                if query.get('versionId',[None])[0]!=item['version'] and self.headers.get('If-Match')!=item['etag']:
                    self.error('PreconditionFailed',412);return
                del state['objects'][key];self.answer(204)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield f'http://127.0.0.1:{server.server_port}',state
    finally:server.shutdown();server.server_close();thread.join(timeout=5)


@pytest.fixture
def remote():
    boto3=pytest.importorskip('boto3',reason='optional storage driver; explicit G03 run installs requirements-storage.txt')
    from botocore.config import Config
    with endpoint() as (url,state):
        settings=StorageSettings(endpoint_url=url,bucket_name='fixture-media')
        client=boto3.client('s3',endpoint_url=url,region_name='us-east-1',aws_access_key_id='synthetic-access',
            aws_secret_access_key='synthetic-secret',config=Config(signature_version='s3v4',retries={'max_attempts':0},
                connect_timeout=3,read_timeout=3,request_checksum_calculation='when_required',response_checksum_validation='when_required',s3={'addressing_style':'path'}))
        try:yield S3Storage(client,settings,private_bucket_verified=True),state
        finally:client.close()


def test_real_sdk_roundtrip_and_restart_preserve_private_immutable_record(remote):
    store,state=remote
    first=store.put('tenant-a','media/视频.mp4',b'fixture-video',content_type='video/mp4',metadata={'origin':'合成录像'},idempotency_key='upload')
    assert first.access_policy=='private'
    assert store.get('tenant-a',first.storage_object_ref)==b'fixture-video'
    restored=S3Storage(store.client,store.settings,private_bucket_verified=True)
    assert restored.head('tenant-a',first.storage_object_ref)==first
    assert restored.put('tenant-a','media/视频.mp4',b'fixture-video',content_type='video/mp4',metadata={'origin':'合成录像'},idempotency_key='upload')==first
    assert len(state['objects'])==3  # bytes, permanent identity, command
    assert all(headers['If-None-Match']=='*' for method,key,headers in state['requests'] if method=='PUT')


def test_idempotency_and_deleted_reference_cannot_be_repurposed(remote):
    store,state=remote
    first=store.put('tenant','same',b'first',idempotency_key='upload')
    with pytest.raises(StorageConflictError):store.put('tenant','different',b'first',idempotency_key='upload')
    store.delete('tenant',first.storage_object_ref)
    with pytest.raises(StorageNotFoundError):store.head('tenant',first.storage_object_ref)
    with pytest.raises(StorageConflictError):store.put('tenant','same',b'other')
    assert store.put('tenant','same',b'first',idempotency_key='upload')==first
    deletes=[query for method,key,query in state['requests'] if method=='DELETE']
    assert len(deletes)==1 and deletes[0].get('versionId')


def test_cross_tenant_access_is_rejected_before_any_http(remote):
    store,state=remote
    first=store.put('tenant-a','same',b'first')
    count=len(state['requests'])
    for operation in (store.get,store.head,store.delete,store.signed_download):
        with pytest.raises(StorageAccessError):operation('tenant-b',first.storage_object_ref)
    assert len(state['requests'])==count


def test_corrupt_download_never_exposes_bytes(remote):
    store,state=remote
    first=store.put('tenant','same',b'first');state['tamper']=True
    with pytest.raises(StorageConflictError):store.get('tenant',first.storage_object_ref)


def test_signed_url_is_short_lived_and_bound_to_exact_version(remote):
    store,state=remote
    first=store.put('tenant','same',b'first')
    url=store.signed_download('tenant',first.storage_object_ref,ttl_seconds=60)
    query=parse_qs(urlsplit(url).query)
    assert query['X-Amz-Expires']==['60'] and query['versionId']
    assert 'X-Amz-Signature' in query
    with pytest.raises(StorageAccessError):store.signed_download('tenant',first.storage_object_ref,ttl_seconds=901)
    with pytest.raises(StorageAccessError):store.public_url(first.storage_object_ref)


def test_unversioned_provider_uses_conditional_read_and_delete_and_no_direct_url(remote):
    store,state=remote
    first=store.put('tenant','same',b'first')
    class Unversioned:
        def __getattr__(self,name):return getattr(store.client,name)
        def head_object(self,**kwargs):
            response=store.client.head_object(**kwargs);response.pop('VersionId',None);return response
    unversioned=S3Storage(Unversioned(),store.settings,private_bucket_verified=True)
    assert unversioned.get('tenant',first.storage_object_ref)==b'first'
    with pytest.raises(StorageAccessError):unversioned.signed_download('tenant',first.storage_object_ref)
    unversioned.delete('tenant',first.storage_object_ref)
    query=[q for method,key,q in state['requests'] if method=='DELETE'][0]
    assert query['ifMatch'] and 'versionId' not in query


def test_spooling_failure_closes_remote_response_body(remote,monkeypatch):
    store,state=remote
    first=store.put('tenant','same',b'first');original=store._request;bodies=[]
    def request(method,**kwargs):
        result=original(method,**kwargs)
        if method=='get_object':bodies.append(result['Body'])
        return result
    monkeypatch.setattr(store,'_request',request)
    def disk_full(*args,**kwargs):raise OSError('Synthetic spool disk full')
    monkeypatch.setattr('infra.foundation.s3_storage.tempfile.TemporaryFile',disk_full)
    with pytest.raises(OSError):store.get('tenant',first.storage_object_ref)
    # StreamingBody.close() closes the HTTP stream, not IOBase's own flag.
    assert bodies and bodies[0]._raw_stream.closed


@pytest.mark.parametrize('operation',['get','delete','signed_download'])
def test_null_version_is_mutable_and_cannot_replace_a_read_or_delete_condition(remote,operation):
    store,state=remote
    first=store.put('tenant','same',b'first')
    class Suspended:
        def __getattr__(self,name):return getattr(store.client,name)
        def head_object(self,**kwargs):
            response=store.client.head_object(**kwargs)
            response['VersionId']='null'
            # S3 replaces the null version on a subsequent upload while
            # versioning is suspended. Simulate that race after HEAD.
            item=state['objects']['fixture-media/tenant/objects/tenant/same']
            item.update(body=b'newer',version='null',etag='"changed"')
            return response
        def get_object(self,**kwargs):
            assert kwargs.get('IfMatch') and 'VersionId' not in kwargs
            return store.client.get_object(**kwargs)
    suspended=S3Storage(Suspended(),store.settings,private_bucket_verified=True)
    with pytest.raises((StorageError,StorageAccessError)):
        getattr(suspended,operation)('tenant',first.storage_object_ref)
    assert state['objects']['fixture-media/tenant/objects/tenant/same']['body']==b'newer'
    deletes=[query for method,key,query in state['requests'] if method=='DELETE']
    assert all(query['ifMatch'] and 'versionId' not in query for query in deletes)


def test_upload_size_and_metadata_fail_before_any_request(remote):
    store,state=remote
    store.max_object_bytes=3
    with pytest.raises(StorageAccessError):store.put('tenant','large',b'four')
    with pytest.raises(StorageAccessError):store.put('tenant','metadata',b'ok',metadata={'large':'x'*1500})
    assert not state['requests']


def test_physical_prefix_counts_toward_s3_key_limit(remote):
    store,state=remote
    with pytest.raises(StorageAccessError):store.put('tenant','x'*1010,b'fixture')
    assert not state['requests']


def test_missing_configuration_and_private_attestation_fail_without_client():
    settings=StorageSettings(endpoint_url=None,bucket_name=None)
    with pytest.raises(StorageAccessError):S3Storage.from_settings(settings)
    configured=StorageSettings.synthetic_fixture()
    with pytest.raises(StorageAccessError):S3Storage(None,configured)


@pytest.mark.parametrize('public,blocked',[(True,True),(False,False),(None,True)])
def test_private_bucket_probe_rejects_public_or_unverified_settings(public,blocked):
    class Client:
        def get_bucket_policy_status(self,**kwargs):return {'PolicyStatus':{'IsPublic':public}}
        def get_public_access_block(self,**kwargs):return {'PublicAccessBlockConfiguration':{key:blocked for key in ('BlockPublicAcls','IgnorePublicAcls','BlockPublicPolicy','RestrictPublicBuckets')}}
    store=S3Storage(Client(),StorageSettings.synthetic_fixture(),private_bucket_verified=True)
    with pytest.raises(StorageAccessError):store.verify_private_bucket()


def test_private_bucket_probe_accepts_only_positive_private_evidence():
    class Client:
        def get_bucket_policy_status(self,**kwargs):return {'PolicyStatus':{'IsPublic':False}}
        def get_public_access_block(self,**kwargs):return {'PublicAccessBlockConfiguration':{key:True for key in ('BlockPublicAcls','IgnorePublicAcls','BlockPublicPolicy','RestrictPublicBuckets')}}
    assert S3Storage(Client(),StorageSettings.synthetic_fixture(),private_bucket_verified=True).verify_private_bucket() is True
