import asyncio
from pathlib import Path
import runpy
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.async_api import async_playwright


ROOT=Path(__file__).resolve().parents[2]


def test_topic_evaluation_manual_scoring_snapshot_and_reviewer_actions_desktop_mobile():
    helper=runpy.run_path(str(ROOT/'tests/integration/test_workspace_navigation_ui.py'))
    screenshots=ROOT/'.local/quality-pilot/browser-c04';screenshots.mkdir(parents=True,exist_ok=True)
    family_id=str(uuid4());candidate_id=str(uuid4());opportunity_id=str(uuid4());snapshot_id=str(uuid4())
    family={'id':family_id,'org_id':str(uuid4()),'canonical_topic':'向量缓存可靠性','notes':'Synthetic family',
        'status':'active','revision':1,'directions':['en_to_zh'],'bidirectional':False,'candidate_count':1,
        'candidates':[{'id':candidate_id,'org_id':str(uuid4()),'family_id':family_id,'source_id':str(uuid4()),
            'snapshot_id':str(uuid4()),'snapshot_hash':'a'*64,'source_locale':'en-US','source_region':'US',
            'target_locale':'zh-CN','direction':'en_to_zh','editorial_angle':'从故障恢复说明缓存失效。',
            'status':'active','revision':1,'source':{'snapshot_status':'usable','rights_status':'verified',
            'title':'Synthetic cache invalidation','author':'Fixture','source_url':'https://fixture.test/cache','topics':['cache']}}]}
    weights={'demand':.25,'relevance':.25,'evidence_availability':.2,'differentiation':.15,
        'timeliness':.15,'cost':.15,'risk':.25}
    scores={'demand':80,'relevance':90,'evidence_availability':70,'differentiation':60,
        'timeliness':50,'cost':20,'risk':10}
    opportunities=[];calls=[]

    async def exercise():
        async with async_playwright() as runtime:
            async with helper['console'](runtime) as (page,other_calls):
                async def pool(route):
                    url=urlsplit(route.request.url);path=url.path;calls.append((route.request.method,path,dict(route.request.headers)))
                    if route.request.method=='GET' and path.endswith('/families'):
                        data={'items':[family],'total':1,'offset':0,'limit':100}
                    elif route.request.method=='GET' and path.endswith('/source-options'):
                        data={'items':[],'total':0,'offset':0,'limit':100}
                    else:
                        await route.fulfill(status=404,json={'detail':{'message':'Unexpected C04 pool request'}});return
                    await route.fulfill(json={'data':data})

                async def evaluation(route):
                    request=route.request;path=urlsplit(request.url).path;calls.append((request.method,path,dict(request.headers)))
                    if request.method=='GET' and path.endswith('/scoring-config'):
                        data={'scoring_version':'topic-score-v1','weights':weights,'content_hash':'b'*64}
                    elif request.method=='GET' and path=='/internal/topic-opportunities':
                        values=[item for item in opportunities if request.url.split('status=')[-1].split('&')[0]=='all' or item['status']==request.url.split('status=')[-1].split('&')[0]]
                        data={'items':values,'total':len(values),'offset':0,'limit':100}
                    elif request.method=='POST' and path=='/internal/topic-opportunities:score-family':
                        command=request.post_data_json
                        assert command['family_id']==family_id and command['candidate_ids']==[candidate_id]
                        assert command['scores']==scores
                        snap={'id':snapshot_id,'org_id':family['org_id'],'opportunity_id':opportunity_id,
                            'formula_version':'topic-score-v1','scoring_version':'topic-score-v1',
                            'signal_inputs':{'signals':[{'id':str(uuid4()),'source_ref':f'c03:{family_id}:{candidate_id}:r1',
                                'usage_rights_status':'verified','evidence_present':True,'publishable':True,'input_hash':'c'*64,'deduction_reasons':[]}]},
                            'score_components':scores,'total_score':70.25,'weights':weights,
                            'deductions':{'cost':3,'risk':2.5,'rights_blocked':False},
                            'reasoning':'Weighted component score','created_at':'2026-11-03T00:00:00Z',
                            'content_hash':'d'*64,'input_snapshot_hash':'c'*64}
                        opportunity={'id':opportunity_id,'org_id':family['org_id'],'signal_ids':[snap['signal_inputs']['signals'][0]['id']],
                            'title':family['canonical_topic'],'canonical_topic':family['canonical_topic'],'status':'proposed',
                            'score_total':70.25,'score_breakdown':scores,'scoring_version':'topic-score-v1',
                            'score_snapshot_id':snapshot_id,'score_snapshot_hash':snap['content_hash'],
                            'expires_at':command['expires_at'],'version':0,'created_at':'2026-11-03T00:00:00Z','shortlist_eligible':True}
                        value={**opportunity,'family_id':family_id,'candidate_refs':[{'family_id':family_id,'candidate_id':candidate_id,
                            'candidate_revision':1,'status':'active','snapshot_id':family['candidates'][0]['snapshot_id'],
                            'rights_status':'verified','title':'Synthetic cache invalidation'}],'score_snapshot':snap}
                        opportunities.insert(0,value);data={'opportunity':opportunity,'snapshot':snap,'family_id':family_id,'candidate_ids':[candidate_id]}
                    elif request.method=='POST' and path.startswith('/internal/topic-opportunities/'):
                        action=path.rsplit(':',1)[-1];item=opportunities[0]
                        item['status']={'shortlist':'shortlisted','defer':'deferred','resume':'proposed','reject':'rejected'}[action]
                        item['version']+=1
                        data={'opportunity':item,'event':{'event_type':'topic.opportunity.'+action}}
                    else:
                        await route.fulfill(status=404,json={'detail':{'message':'Unexpected C04 evaluation request'}});return
                    await route.fulfill(json={'data':data,'status':'ok'})

                await page.route('**/internal/topic-pool/**',pool)
                await page.route('**/internal/topic-opportunities**',evaluation)
                await page.evaluate("showView('sources')")
                await page.locator('#topicEvaluationPanel [data-evaluation-form]').wait_for()
                await page.wait_for_function("document.querySelector('[data-evaluation-status]')?.textContent.includes('topic-score-v1')")
                assert '0.25' in await page.locator('.evaluation-weights').inner_text()
                await page.locator('[name=demand]').fill(str(scores['demand']))
                await page.locator('[name=relevance]').fill(str(scores['relevance']))
                await page.locator('[name=evidence_availability]').fill(str(scores['evidence_availability']))
                await page.locator('[name=differentiation]').fill(str(scores['differentiation']))
                await page.locator('[name=timeliness]').fill(str(scores['timeliness']))
                await page.locator('[name=cost]').fill(str(scores['cost']))
                await page.locator('[name=risk]').fill(str(scores['risk']))
                await page.locator('[data-evaluation-form] [type=submit]').click()
                await page.wait_for_function("document.querySelectorAll('.evaluation-card').length===1")
                card=page.locator('.evaluation-card').first
                assert '70.25' in await card.inner_text()
                await card.locator('details summary').click()
                assert 'd'*64 in await card.inner_text()

                await page.set_viewport_size({'width':1440,'height':1000})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'topic-evaluation-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'topic-evaluation-mobile.png'),full_page=True)

                page.once('dialog',lambda dialog:dialog.accept('Reviewed current C01 rights and source evidence.'))
                await card.locator('[data-evaluation-action=shortlist]').click()
                await page.wait_for_function("document.querySelector('.evaluation-card')?.textContent.includes('已入围')")
                shortlist=next(row for row in calls if row[1].endswith(':shortlist'))
                assert shortlist[2].get('x-actor-type')=='user'
                assert shortlist[2].get('idempotency-key')
                await page.locator('[data-evaluation-filter]').select_option('shortlisted')
                await page.wait_for_function("document.querySelectorAll('.evaluation-card').length===1")
                await page.locator('[data-evaluation-filter]').select_option('all')
                await page.wait_for_function("document.querySelectorAll('.evaluation-card').length===1")
                page.once('dialog',lambda dialog:dialog.accept('Revisit after new evidence.'))
                await page.locator('.evaluation-card [data-evaluation-action=defer]').click()
                await page.wait_for_function("document.querySelector('.evaluation-card')?.textContent.includes('已暂缓')")
                await page.locator('.evaluation-card [data-evaluation-action=resume]').click()
                await page.wait_for_function("document.querySelector('.evaluation-card')?.textContent.includes('待评估')")
                page.once('dialog',lambda dialog:dialog.accept('Editorial scope changed.'))
                await page.locator('.evaluation-card [data-evaluation-action=reject]').click()
                await page.wait_for_function("document.querySelector('.evaluation-card')?.textContent.includes('已淘汰')")
                commands=[row for row in calls if row[1].startswith('/internal/topic-opportunities/') and ':' in row[1]]
                assert [row[1].rsplit(':',1)[-1] for row in commands]==['shortlist','defer','resume','reject']
                assert len({row[2].get('idempotency-key') for row in commands})==4
                assert commands[0][2].get('x-actor-type')=='user'
                assert commands[1][2].get('idempotency-key') and commands[3][2].get('idempotency-key')
                await page.locator('[data-evaluation-filter]').select_option('rejected')
                await page.wait_for_function("document.querySelectorAll('.evaluation-card').length===1")
                assert all(host in {'fixture.test','127.0.0.1','localhost'} for _,_,host in other_calls)
    asyncio.run(exercise())
