"""Optional private S3 StoragePort. No bucket creation or lifecycle-rule writes.

Immutable identity and idempotency records are separate from object bytes, so
deleting bytes cannot silently make an old reference point at new content.
The deployment composition root must verify private bucket configuration.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import tempfile

from .local_storage import LocalStorage, CHUNK_BYTES
from .storage import (
    MAX_STORAGE_KEY_BYTES, PRIVATE_ACCESS_POLICY, StorageSettings, StoredObject,
    StorageAccessError, StorageConflictError, StorageError, StorageNotFoundError,
    _validate_org_id, _validate_object_key,
)


def _b64(value):return base64.b64encode(value).decode('ascii')


class S3Storage:
    def __init__(self,client,settings:StorageSettings,*,private_bucket_verified=False,max_object_bytes=4*1024**3):
        if not settings.configured:raise StorageAccessError('explicit S3 endpoint and bucket are required')
        if private_bucket_verified is not True:
            raise StorageAccessError('deployment must verify private bucket configuration before using media storage')
        if type(max_object_bytes) is not int or not 1<=max_object_bytes<=5*1024**3:
            raise ValueError('single-object size limit must be between 1 byte and 5 GiB')
        self.client,self.settings,self.max_object_bytes=client,settings,max_object_bytes

    @classmethod
    def from_settings(cls,settings):
        if not settings.configured:
            raise StorageAccessError('explicit S3 endpoint and bucket are required before creating a client')
        try:
            import boto3
            from botocore.config import Config
        except ImportError:
            raise StorageAccessError('install the optional requirements-storage.txt driver') from None
        client=boto3.client('s3',endpoint_url=settings.endpoint_url,region_name=settings.region,
            config=Config(signature_version='s3v4',connect_timeout=5,read_timeout=120,
                retries={'max_attempts':2,'mode':'standard'},s3={'addressing_style':'path'}))
        result=cls(client,settings,private_bucket_verified=True)
        try:result.verify_private_bucket()
        except Exception:
            client.close();raise
        return result

    def verify_private_bucket(self):
        policy=self._request('get_bucket_policy_status').get('PolicyStatus',{})
        block=self._request('get_public_access_block').get('PublicAccessBlockConfiguration',{})
        names=('BlockPublicAcls','IgnorePublicAcls','BlockPublicPolicy','RestrictPublicBuckets')
        if policy.get('IsPublic') is not False or not all(block.get(name) is True for name in names):
            raise StorageAccessError('S3 bucket must have verified private policy and public-access blocking')
        return True

    def _ref(self,org_id,object_key):
        tenant,key=_validate_org_id(org_id),_validate_object_key(object_key)
        logical=f'{self.settings.namespace_prefix}/{tenant}/{key}'
        if len(self._physical(tenant,key).encode('utf-8'))>MAX_STORAGE_KEY_BYTES:
            raise StorageAccessError('storage key exceeds the UTF-8 byte limit')
        return f'private://{self.settings.bucket_name}/{logical}'

    def _key(self,org_id,reference):
        prefix=f'private://{self.settings.bucket_name}/{self.settings.namespace_prefix}/{_validate_org_id(org_id)}/'
        if not isinstance(reference,str) or not reference.startswith(prefix):
            raise StorageAccessError('storage object is outside the tenant namespace')
        key=reference[len(prefix):]
        self._ref(org_id,key)
        return key

    def _physical(self,org_id,key):
        return f'{self.settings.namespace_prefix}/objects/{org_id}/{key}'

    @staticmethod
    def _code(exc):
        response=getattr(exc,'response',{})
        code=str(response.get('Error',{}).get('Code',''))
        return code if re.fullmatch(r'[A-Za-z0-9_-]{1,80}',code) else type(exc).__name__

    def _request(self,method,**kwargs):
        try:return getattr(self.client,method)(Bucket=self.settings.bucket_name,**kwargs)
        except Exception as exc:
            code=self._code(exc)
            if code in {'NoSuchKey','NotFound','404','NoSuchVersion'}:
                raise StorageNotFoundError('S3 object was not found') from None
            raise StorageError(f'S3 request failed ({code})') from None

    def _claim(self,family,org_id,name,request_hash,reference):
        key=f'{self.settings.namespace_prefix}/{family}/{org_id}/{sha256(name.encode()).hexdigest()}.json'
        payload=json.dumps({'request_hash':request_hash,'storage_object_ref':reference},sort_keys=True,separators=(',',':')).encode()
        try:
            self.client.put_object(Bucket=self.settings.bucket_name,Key=key,Body=payload,ContentType='application/json',
                IfNoneMatch='*',ChecksumSHA256=_b64(sha256(payload).digest()),Metadata={'workflow-kind':family+'-v1'})
        except Exception as exc:
            if self._code(exc) not in {'PreconditionFailed','412'}:
                raise StorageError(f'S3 identity claim failed ({self._code(exc)})') from None
            response=self._request('get_object',Key=key)
            body=response['Body']
            try:existing=body.read(4097)
            finally:body.close()
            if len(existing)>4096:raise StorageConflictError('stored S3 identity is invalid')
            try:record=json.loads(existing)
            except (ValueError,TypeError):raise StorageConflictError('stored S3 identity is invalid') from None
            if record!={'request_hash':request_hash,'storage_object_ref':reference}:
                raise StorageConflictError('S3 immutable identity or idempotency key conflicts')

    def _decode(self,org_id,key,response):
        metadata=response.get('Metadata',{})
        digest=metadata.get('workflow-sha256','')
        if not re.fullmatch(r'[0-9a-f]{64}',digest):raise StorageConflictError('S3 object has no verified workflow checksum')
        try:
            custom=json.loads(base64.b64decode(metadata.get('workflow-meta',''),validate=True))
            content_type=response['ContentType']
            LocalStorage._metadata(content_type,custom)
            size=response['ContentLength']
            if type(size) is not int or size<0:raise ValueError()
        except (ValueError,TypeError,KeyError):raise StorageConflictError('S3 object metadata failed validation') from None
        return StoredObject(org_id,key,self._ref(org_id,key),digest,size,content_type,PRIVATE_ACCESS_POLICY,custom)

    def put(self,org_id,object_key,content,**kwargs):
        if not isinstance(content,bytes):raise TypeError('content must be bytes')
        return self.put_stream(org_id,object_key,io.BytesIO(content),**kwargs)

    def put_file(self,org_id,object_key,path,**kwargs):
        with Path(path).open('rb') as stream:return self.put_stream(org_id,object_key,stream,**kwargs)

    def put_stream(self,org_id,object_key,stream,*,content_type='application/octet-stream',metadata=None,idempotency_key=None):
        reference=self._ref(org_id,object_key)
        content_type,encoded=LocalStorage._metadata(content_type,metadata)
        encoded_meta=_b64(encoded.encode('utf-8'))
        if len(encoded_meta)>1500:raise StorageAccessError('S3 user metadata exceeds the bounded header budget')
        if idempotency_key is not None and (not isinstance(idempotency_key,str) or not idempotency_key.strip() or len(idempotency_key)>200):
            raise StorageAccessError('idempotency_key must be non-empty short text')
        with tempfile.TemporaryFile() as body:
            digest=sha256();size=0
            while chunk:=stream.read(CHUNK_BYTES):
                if not isinstance(chunk,bytes):raise TypeError('object stream must yield bytes')
                size+=len(chunk)
                if size>self.max_object_bytes:raise StorageAccessError('object exceeds configured size limit')
                digest.update(chunk);body.write(chunk)
            hexdigest=digest.hexdigest()
            request_hash=sha256(json.dumps([object_key,hexdigest,size,content_type,encoded],ensure_ascii=False).encode()).hexdigest()
            if idempotency_key is not None:self._claim('commands',org_id,idempotency_key,request_hash,reference)
            self._claim('identities',org_id,object_key,request_hash,reference)
            body.seek(0)
            try:
                self.client.put_object(Bucket=self.settings.bucket_name,Key=self._physical(org_id,object_key),Body=body,
                    ContentLength=size,ContentType=content_type,IfNoneMatch='*',ChecksumSHA256=_b64(digest.digest()),
                    Metadata={'workflow-sha256':hexdigest,'workflow-meta':encoded_meta,'workflow-request-hash':request_hash})
            except Exception as exc:
                if self._code(exc) not in {'PreconditionFailed','412'}:
                    raise StorageError(f'S3 object upload failed ({self._code(exc)})') from None
                existing=self._request('head_object',Key=self._physical(org_id,object_key))
                if existing.get('Metadata',{}).get('workflow-request-hash')!=request_hash:
                    raise StorageConflictError('S3 object key already contains different immutable content')
                record=self._decode(org_id,object_key,existing)
                if (record.content_hash,record.size_bytes,record.content_type,record.metadata)!=(hexdigest,size,content_type,json.loads(encoded)):
                    raise StorageConflictError('S3 object integrity conflicts with upload')
                return record
            return StoredObject(org_id,object_key,reference,hexdigest,size,content_type,PRIVATE_ACCESS_POLICY,json.loads(encoded))

    def head(self,org_id,storage_object_ref):
        key=self._key(org_id,storage_object_ref)
        return self._decode(org_id,key,self._request('head_object',Key=self._physical(org_id,key)))

    @staticmethod
    def _condition(head):
        # The literal "null" identifies a mutable slot when bucket versioning
        # is suspended; it does not pin the bytes observed by HEAD.
        version=head.get('VersionId')
        if version and version!='null':return {'VersionId':version}
        if head.get('ETag'):return {'IfMatch':head['ETag']}
        raise StorageConflictError('S3 object has no stable access condition')

    @contextmanager
    def open_object(self,org_id,storage_object_ref):
        key=self._key(org_id,storage_object_ref)
        head=self._request('head_object',Key=self._physical(org_id,key))
        record=self._decode(org_id,key,head)
        if record.size_bytes>self.max_object_bytes:raise StorageAccessError('S3 object exceeds configured size limit')
        condition=self._condition(head)
        response=self._request('get_object',Key=self._physical(org_id,key),**condition)
        # Verify before exposing bytes. Streaming S3 data is spooled to disk,
        # rather than holding a multi-GB video in Python memory.
        source=response['Body']
        try:staged_file=tempfile.TemporaryFile()
        except Exception:
            source.close();raise
        with staged_file as staged:
            digest=sha256();size=0
            try:
                while chunk:=source.read(CHUNK_BYTES):
                    size+=len(chunk)
                    if size>self.max_object_bytes:raise StorageAccessError('S3 object exceeds configured size limit')
                    digest.update(chunk);staged.write(chunk)
            finally:source.close()
            if (digest.hexdigest(),size)!=(record.content_hash,record.size_bytes):
                raise StorageConflictError('S3 downloaded bytes failed integrity verification')
            staged.seek(0);yield staged

    def get(self,org_id,storage_object_ref):
        with self.open_object(org_id,storage_object_ref) as stream:return stream.read()

    def delete(self,org_id,storage_object_ref):
        key=self._key(org_id,storage_object_ref)
        head=self._request('head_object',Key=self._physical(org_id,key));self._decode(org_id,key,head)
        condition=self._condition(head)
        self._request('delete_object',Key=self._physical(org_id,key),**condition)

    def signed_download(self,org_id,storage_object_ref,*,ttl_seconds=300):
        if type(ttl_seconds) is not int or not 1<=ttl_seconds<=900:raise StorageAccessError('download TTL must be 1–900 seconds')
        key=self._key(org_id,storage_object_ref)
        head=self._request('head_object',Key=self._physical(org_id,key));self._decode(org_id,key,head)
        if not head.get('VersionId') or head['VersionId']=='null':
            raise StorageAccessError('direct signed downloads require an immutable object version')
        try:
            return self.client.generate_presigned_url('get_object',Params={'Bucket':self.settings.bucket_name,
                'Key':self._physical(org_id,key),'VersionId':head['VersionId']},ExpiresIn=ttl_seconds,HttpMethod='GET')
        except Exception:raise StorageError('S3 download signing failed') from None

    def public_url(self,storage_object_ref):
        raise StorageAccessError('private media objects have no public URL')
