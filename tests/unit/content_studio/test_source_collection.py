from datetime import datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
from uuid import uuid4

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from modules.content_studio.source_collection import (
    CollectionError, SourceCollectionService, _canonical_url, _near, parse_feed,
)
from apps.workspace_services import create_source_library as ContentSourceLibrary

ACTOR='00000000-0000-4000-8000-000000000010'
REVIEWER='00000000-0000-4000-8000-000000000011'


class Clock:
    def __init__(self):self.value=datetime(2026,11,3,tzinfo=timezone.utc)
    def __call__(self):return self.value
    def advance(self,seconds):self.value+=timedelta(seconds=seconds)


class Fetcher:
    def __init__(self,*responses):self.responses=list(responses);self.calls=[]
    def __call__(self,url,kind,etag=None,last_modified=None):
        self.calls.append((url,kind,etag,last_modified))
        if not self.responses:raise AssertionError('synthetic response queue exhausted')
        response=self.responses.pop(0)
        if callable(response):return response(url,kind,etag,last_modified)
        return response


def rss(*,title='Synthetic source item',guid='item-1',url='https://article.example/post/1',excerpt='Synthetic engineering excerpt with stable details.'):
    return ('<?xml version="1.0"?><rss version="2.0"><channel><item>'
        f'<title>{escape(title)}</title><guid>{escape(guid)}</guid><link>{escape(url)}</link>'
        f'<description>{escape(excerpt)}</description></item></channel></rss>').encode()


def response(body,content_type='application/rss+xml',headers=None,status=200):
    return {'status':status,'headers':headers or {},'body':body,'content_type':content_type}


def setup(tmp_path,fetcher=None):
    clock=Clock();library=ContentSourceLibrary(tmp_path/'source-library.sqlite3')
    service=SourceCollectionService(library,fetcher=fetcher or Fetcher(),clock=clock)
    return library,service,clock


def subscription(service,url='https://feeds.example/feed.xml',kind='rss_atom'):
    created=service.create_subscription({'url':url,'type':kind,'language':'en-US','collection_basis':'public_reference',
        'collection_note':'Synthetic public reference statement; does not grant reuse rights.','interval_seconds':3600},actor_id=ACTOR,idempotency_key='create-'+str(uuid4()))
    enabled=service.transition(created['subscription_id'],action='enable',expected_revision=1,reason='Synthetic reviewer approval',
        actor_id=REVIEWER,idempotency_key='enable-'+str(uuid4()))
    return enabled


def run(service,sub,number,*,force=True):
    return service.run_subscription(sub['subscription_id'],actor_id=ACTOR,idempotency_key=f'run-{number}',force=force)


def test_create_is_draft_and_public_projection_hides_internal_http_checkpoints(tmp_path):
    library,service,_=setup(tmp_path)
    try:
        created=service.create_subscription({'url':'https://feeds.example/feed.xml?utm_source=console&format=xml#latest',
            'type':'rss_atom','language':'en-US','collection_basis':'permission','collection_note':'Synthetic statement.',
            'interval_seconds':86400},actor_id=ACTOR,idempotency_key='create')
        assert created['url']=='https://feeds.example/feed.xml?format=xml'
        assert created['status']=='draft' and created['latest_run'] is None
        assert 'etag' not in created and 'last_modified' not in created and 'failure_count' not in created
        assert service.create_subscription({'url':'https://feeds.example/feed.xml?format=xml','type':'rss_atom','language':'en-US',
            'collection_basis':'permission','collection_note':'Synthetic statement.','interval_seconds':86400},
            actor_id=ACTOR,idempotency_key='create')==created
        with pytest.raises(CollectionError,match='另一身份'):
            service.create_subscription({'url':'https://other.example/feed.xml','type':'rss_atom','language':'en-US',
                'collection_basis':'permission','collection_note':'Synthetic statement.','interval_seconds':86400},
                actor_id=REVIEWER,idempotency_key='create')
        assert service.list_subscriptions()['total']==1
        for unsafe in ('http://127.0.0.1/feed','http://localhost/feed','https://user:secret@feeds.example/feed.xml',
                       'https://feeds.example/feed.xml?api_key=secret'):
            with pytest.raises(ValueError):_canonical_url(unsafe)
        with pytest.raises(CollectionError):
            service.create_subscription({'url':'http://10.0.0.1/feed','type':'rss_atom','language':'en-US',
                'collection_basis':'permission','collection_note':'Synthetic statement.'},actor_id=ACTOR,idempotency_key='private')
    finally:library.close()


def test_rss_exact_replay_and_changed_item_keep_immutable_snapshots(tmp_path):
    fetcher=Fetcher(response(rss()),response(rss()),response(rss(excerpt='Changed synthetic engineering excerpt with stable details.')))
    library,service,clock=setup(tmp_path,fetcher);sub=subscription(service)
    try:
        first=run(service,sub,1);assert first['new']==1
        snapshot1=service.get_run(first['run_id'])['decisions'][0]['snapshot_id']
        clock.advance(61);second=run(service,sub,2);assert second['exact_duplicate']==1 and second['new']==0
        observation=library.connection.execute('SELECT seen_count,snapshot_id FROM studio_collection_observations').fetchone()
        assert observation['seen_count']==2 and observation['snapshot_id']==snapshot1
        assert len(library.snapshots(library.sources.get_snapshot(org_id=library.org_id,snapshot_id=snapshot1)['source_id']))==1
        clock.advance(61);third=run(service,sub,3);assert third['updated']==1
        source=library.sources.get_snapshot(org_id=library.org_id,snapshot_id=snapshot1)['source_id']
        snapshots=library.snapshots(source)
        assert len(snapshots)==2
        by_snapshot={entry['snapshot']['id']:entry for entry in snapshots}
        changed_snapshot=service.get_run(third['run_id'])['decisions'][0]['snapshot_id']
        assert by_snapshot[snapshot1]['material']['excerpt']=='Synthetic engineering excerpt with stable details.'
        material=by_snapshot[changed_snapshot]['material']
        assert material['method']=='rss_atom'
        assert by_snapshot[changed_snapshot]['source']['fetch_method']=='rss_atom'
        assert material['collection']['subscription_id']==sub['subscription_id']
        assert material['collection']['run_id']==third['run_id']
        assert material['collection']['response_hash']==third['response_hash']
        assert all(item['snapshot']['status']=='captured' for item in snapshots)
    finally:library.close()


def test_cross_subscription_duplicate_keeps_its_own_snapshot_and_source(tmp_path):
    text=' '.join(f'engineering{index}' for index in range(80))
    fetcher=Fetcher(response(rss(excerpt=text)),response(rss(title='Synthetic source item',guid='item-2',url='https://other-article.example/post/2',excerpt=text)))
    library,service,clock=setup(tmp_path,fetcher);first=subscription(service,'https://feeds.example/feed.xml')
    try:
        one=run(service,first,1);first_snapshot=service.get_run(one['run_id'])['decisions'][0]['snapshot_id']
        clock.advance(61);second=subscription(service,'https://other-feed.example/feed.xml')
        two=run(service,second,2);decision=service.get_run(two['run_id'])['decisions'][0]
        assert decision['status']=='exact_duplicate' and decision['snapshot_id']!=first_snapshot
        assert decision['related_snapshot_id']==first_snapshot
        one_entry=library.get(first_snapshot);two_entry=library.get(decision['snapshot_id'])
        assert one_entry['source']['id']!=two_entry['source']['id']
        assert one_entry['material']['source_url']!=two_entry['material']['source_url']
        assert one_entry['rights_record'] is None and two_entry['rights_record'] is None
    finally:library.close()


def test_same_canonical_url_new_feed_key_reuses_snapshot_across_subscriptions(tmp_path):
    url='https://article.example/shared-post'
    excerpt='A shared engineering note with stable metadata across two feed subscriptions.'
    fetcher=Fetcher(response(rss(guid='first-guid',url=url,excerpt=excerpt)),
                    response(rss(guid='rotated-guid',url=url,excerpt=excerpt)),
                    response(rss(guid='rotated-guid',url=url,excerpt=excerpt+' Updated revision.')))
    library,service,clock=setup(tmp_path,fetcher)
    first=subscription(service,'https://feeds.example/first.xml')
    try:
        first_run=run(service,first,1)
        first_decision=service.get_run(first_run['run_id'])['decisions'][0]
        assert first_decision['status']=='new'
        clock.advance(61)
        second=subscription(service,'https://feeds.example/second.xml')
        second_run=run(service,second,2)
        second_decision=service.get_run(second_run['run_id'])['decisions'][0]
        assert second_decision['status']=='exact_duplicate'
        assert second_decision['snapshot_id']==first_decision['snapshot_id']
        assert library.connection.execute('SELECT COUNT(*) FROM source_snapshots').fetchone()[0]==1
        observations=library.connection.execute(
            'SELECT subscription_id,seen_count,snapshot_id FROM studio_collection_observations ORDER BY subscription_id').fetchall()
        assert len(observations)==2
        assert all(row['snapshot_id']==first_decision['snapshot_id'] for row in observations)
        assert sorted(row['seen_count'] for row in observations)==[1,2]

        clock.advance(61)
        changed_run=run(service,second,3)
        changed_decision=service.get_run(changed_run['run_id'])['decisions'][0]
        assert changed_decision['status']=='updated'
        assert changed_decision['snapshot_id']!=first_decision['snapshot_id']
        assert library.connection.execute('SELECT COUNT(*) FROM source_snapshots').fetchone()[0]==2
    finally:library.close()


def test_near_duplicate_threshold_and_short_material_boundary(tmp_path):
    base=' '.join(f'engineering{index}' for index in range(80))
    changed=base.rsplit(' ',1)[0]+' replacement'
    assert _near(base,changed)
    assert not _near(base[:70],changed[:70])
    fetcher=Fetcher(response(rss(excerpt=base)),response(rss(guid='item-2',url='https://other-article.example/post/2',excerpt=changed)))
    library,service,clock=setup(tmp_path,fetcher);first=subscription(service,'https://feeds.example/feed.xml')
    try:
        one=run(service,first,1);first_snapshot=service.get_run(one['run_id'])['decisions'][0]['snapshot_id']
        clock.advance(61);second=subscription(service,'https://other-feed.example/feed.xml')
        two=run(service,second,2);decision=service.get_run(two['run_id'])['decisions'][0]
        assert decision['status']=='near_duplicate' and decision['snapshot_id']!=first_snapshot
        assert decision['related_snapshot_id']==first_snapshot
    finally:library.close()


def test_short_excerpt_is_never_near_duplicate_even_when_headline_is_long(tmp_path):
    title='Engineering architecture pipeline reliability latency vector optimization analysis'
    first='Short excerpt for checks, with stable engineering details.'
    second='Short excerpt for checks, with stable engineering details!'
    assert len(first)<80 and len(second)<80 and _near(title+' '+first,title+' '+second)
    fetcher=Fetcher(response(rss(title=title,guid='short-1',url='https://article.example/short-1',excerpt=first)),
                    response(rss(title=title,guid='short-2',url='https://article.example/short-2',excerpt=second)))
    library,service,clock=setup(tmp_path,fetcher);subscription_one=subscription(service,'https://feeds.example/short.xml')
    try:
        run(service,subscription_one,1);clock.advance(61)
        subscription_two=subscription(service,'https://second-feed.example/short.xml')
        run_two=run(service,subscription_two,2);decision=service.get_run(run_two['run_id'])['decisions'][0]
        assert decision['status']=='new'
    finally:library.close()


def test_invalid_items_are_saved_as_rejections_while_valid_items_continue(tmp_path):
    body=b'''<rss version="2.0"><channel>
      <item><guid>missing-body</guid><title>Missing body</title><link>https://article.example/missing</link></item>
      <item><guid>unsafe-link</guid><title>Unsafe link</title><link>https://article.example/read?token=secret</link><description>Long enough synthetic text for a row rejection.</description></item>
      <item><guid>valid</guid><title>Valid item</title><link>https://article.example/valid</link><description>Valid synthetic article content, kept for review.</description></item>
    </channel></rss>'''
    fetcher=Fetcher(response(body));library,service,_=setup(tmp_path,fetcher);sub=subscription(service)
    try:
        result=run(service,sub,1);run_entry=service.get_run(result['run_id'])
        assert result['status']=='partial' and (result['new'],result['rejected'])==(1,2)
        rejected=[row for row in run_entry['decisions'] if row['status']=='rejected']
        assert {row['reason_code'] for row in rejected}=={'COLLECTION_ITEM_INCOMPLETE','SOURCE_LIBRARY_URL'}
        decisions_json=library.connection.execute('SELECT payload FROM studio_collection_decisions WHERE status=\'rejected\'').fetchall()
        assert all('secret' not in row['payload'] for row in decisions_json)
        assert library.connection.execute('SELECT COUNT(*) FROM studio_source_materials').fetchone()[0]==1
    finally:library.close()


def test_feed_parser_rejects_external_entities_and_supports_atom_alternate_links():
    with pytest.raises(CollectionError,match='XML'):
        parse_feed(b'<!DOCTYPE rss [<!ENTITY x SYSTEM "file:///etc/passwd">]><rss><channel><item><title>&x;</title></item></channel></rss>',
                   'https://feeds.example/feed.xml')
    atom=b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>tag:example.org,2026:item</id><title>Atom source</title>
      <link rel="self" href="https://feeds.example/item.xml"/><link rel="alternate" href="https://article.example/atom"/>
      <summary>Readable atom summary content.</summary><author><name>Synthetic author</name></author></entry></feed>'''
    row=parse_feed(atom,'https://feeds.example/feed.xml')[0]
    assert row['source_url']=='https://article.example/atom' and row['author']=='Synthetic author'
    assert len(row['item_key_hash'])==64


def test_page_watch_captures_only_the_explicit_page_and_does_not_fetch_links(tmp_path):
    url='https://page.example/engineering-note'
    html=b'<html><head><title>Synthetic watched page</title></head><body><h1>Engineering note</h1><p>Readable synthetic page text, preserved as a fixed source snapshot for review.</p><a href="https://linked.example/article">linked article</a></body></html>'
    fetcher=Fetcher(response(html,'text/html',{'ETag':'"page-v1"'}));library,service,_=setup(tmp_path,fetcher)
    sub=subscription(service,url,kind='page_watch')
    try:
        result=run(service,sub,1);decision=service.get_run(result['run_id'])['decisions'][0]
        entry=library.get(decision['snapshot_id'])
        assert result['new']==1 and len(fetcher.calls)==1 and fetcher.calls[0][0]==url
        assert entry['material']['method']=='page_watch'
        assert entry['source']['fetch_method']=='page_watch'
        assert entry['material']['source_url']==url
        assert 'Readable synthetic page text' in entry['material']['excerpt']
    finally:library.close()


def test_failure_does_not_advance_validators_and_304_preserves_material(tmp_path):
    broken=b'<rss><channel><item>'
    fetcher=Fetcher(response(broken,headers={'ETag':'"bad"'}),response(rss(),headers={'ETag':'"v1"','Last-Modified':'Tue, 03 Nov 2026 00:00:00 GMT'}),
                    response(b'',headers={},status=304),response(rss(),headers={}))
    library,service,clock=setup(tmp_path,fetcher);sub=subscription(service)
    try:
        failed=run(service,sub,1);assert failed['status']=='failed'
        internal=service.get_subscription(sub['subscription_id'])
        assert internal['etag'] is None and internal['failure_count']==1
        clock.advance(61);saved=run(service,sub,2);assert saved['new']==1
        internal=service.get_subscription(sub['subscription_id']);assert internal['etag']=='"v1"'
        source_snapshot=service.get_run(saved['run_id'])['decisions'][0]['snapshot_id']
        clock.advance(61);unchanged=run(service,sub,3)
        assert unchanged['status']=='completed' and unchanged['item_count']==0
        assert service.get_subscription(sub['subscription_id'])['etag']=='"v1"'
        assert library.get(source_snapshot)['material_available']
        clock.advance(61);without_validators=run(service,sub,4)
        assert without_validators['exact_duplicate']==1
        assert service.get_subscription(sub['subscription_id'])['etag'] is None
        assert [call[2] for call in fetcher.calls]==[None,None,'"v1"','"v1"']
    finally:library.close()


def test_host_rate_limit_and_expired_lease_recovery_are_audited(tmp_path):
    fetcher=Fetcher(response(rss()));library,service,clock=setup(tmp_path,fetcher)
    first=subscription(service,'https://feeds.example/one.xml');second=subscription(service,'https://feeds.example/two.xml')
    try:
        service.run_subscription(first['subscription_id'],actor_id=ACTOR,force=True)
        with pytest.raises(CollectionError,match='域名'):
            service.run_subscription(second['subscription_id'],actor_id=ACTOR,force=True)
        assert len(fetcher.calls)==1
        clock.advance(61)
        claimed,run_id,_,_=service._claim(second['subscription_id'],ACTOR,force=True)
        assert claimed['subscription_id']==second['subscription_id']
        clock.advance(601)
        assert service.recover_expired_leases()==(second['subscription_id'],)
        interrupted=service.get_run(run_id)
        assert interrupted['status']=='interrupted' and interrupted['error_code']=='COLLECTION_WORKER_INTERRUPTED'
        event=library.connection.execute('SELECT event_type FROM studio_collection_events WHERE run_id=? ORDER BY occurred_at DESC LIMIT 1',(run_id,)).fetchone()
        assert event['event_type']=='source.collection.interrupted'
        assert service.get_public_subscription(second['subscription_id'])['last_status']=='interrupted'
    finally:library.close()


def test_collection_contract_references_and_material_provenance_validate(tmp_path):
    library,service,_=setup(tmp_path,Fetcher(response(rss())));sub=subscription(service)
    try:
        result=run(service,sub,1);entry=library.get(service.get_run(result['run_id'])['decisions'][0]['snapshot_id'])
        root=Path(__file__).resolve().parents[3]/'packages/contracts/jsonschema'
        schema=json.loads((root/'content-source-collection.schema.json').read_text(encoding='utf-8'))
        Draft202012Validator(schema,format_checker=FormatChecker()).validate(service.list_subscriptions())
        material_schema=json.loads((root/'content-source-library.schema.json').read_text(encoding='utf-8'))
        Draft202012Validator({'$ref':'#/$defs/material','$defs':material_schema['$defs']},format_checker=FormatChecker()).validate(entry['material'])
        assert entry['material']['collection']['response_hash']==result['response_hash']
        assert entry['material']['collection']['fetched_at'].endswith('Z')
        assert 'collection' in material_schema['$defs']['material']['properties']
        assert library.connection.execute('PRAGMA user_version').fetchone()[0]==3
    finally:library.close()
