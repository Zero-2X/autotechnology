"""Local console observations, separated by account, platform and post."""
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

COUNTS = ('views','likes','comments','shares','saves','followers_gained')
PERCENTAGES = ('completion_pct','bounce_2s_pct')


def performance_targets(state):
    accounts={a['id']:a for a in state.get('accounts',[]) if isinstance(a,dict) and a.get('id')}
    result=[]
    for content in state.get('contents',[]):
        if not isinstance(content,dict):continue
        for platform,delivery in (content.get('deliveries') or {}).items():
            if not isinstance(delivery,dict):continue
            account=accounts.get(delivery.get('accountId'))
            if delivery.get('status')!='verified' or not delivery.get('externalId') or not account or account.get('platform')!=platform:continue
            result.append({'content_id':content['id'],'account_id':account['id'],'account_name':account.get('name') or account['id'],
                'platform':platform,'post_id':str(delivery['externalId']),'title':next((v.get('title') for v in content.get('variants',[]) if v.get('platform')==platform and v.get('title')),None) or content.get('title') or '',
                'audience':(content.get('creativeBrief') or {}).get('audience_type_label') or '未标注',
                'form':(content.get('creativeBrief') or {}).get('content_form_label') or '未标注'})
    return result


class LocalPerformanceStore:
    def __init__(self,path):self.path=Path(path)

    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        connection=sqlite3.connect(self.path,timeout=10)
        connection.execute('CREATE TABLE IF NOT EXISTS content_performance (id TEXT PRIMARY KEY, content_id TEXT, account_id TEXT, platform TEXT, post_id TEXT, observed_at TEXT, source TEXT, payload TEXT NOT NULL, UNIQUE(account_id,platform,post_id,observed_at,source))')
        return connection

    def record(self,target,metrics,observed_at,*,source='manual_platform_record',evidence_note=''):
        if source not in {'manual_platform_record','official_visible_ui'}:raise ValueError('数据来源无效')
        try:stamp=datetime.fromisoformat(str(observed_at).replace('Z','+00:00'))
        except ValueError as exc:raise ValueError('请填写有效采集时间') from exc
        if stamp.tzinfo is None:raise ValueError('采集时间需要时区')
        stamp=stamp.astimezone(timezone.utc).isoformat()
        if not isinstance(metrics,dict) or not metrics or set(metrics)-set(COUNTS+PERCENTAGES):raise ValueError('请填写支持的平台指标；未提供的指标留空')
        for key,value in metrics.items():
            if type(value) not in (int,float) or not 0<=value<= (100 if key in PERCENTAGES else 1_000_000_000_000):raise ValueError('指标范围无效')
            if key in COUNTS and int(value)!=value:raise ValueError('播放和互动次数必须是整数')
        record={**target,'id':'metric-'+uuid4().hex[:12],'metrics':metrics,'observed_at':stamp,'source':source,'evidence_note':str(evidence_note)[:500]}
        with closing(self.connect()) as connection,connection:
            prior=connection.execute('SELECT payload FROM content_performance WHERE account_id=? AND platform=? AND post_id=? AND observed_at=? AND source=?',
                (target['account_id'],target['platform'],target['post_id'],stamp,source)).fetchone()
            if prior:
                existing=json.loads(prior[0])
                if existing['metrics']!=metrics:raise ValueError('同一采集时间已有不同数值，请核对时间后追加记录')
                return existing
            connection.execute('INSERT INTO content_performance VALUES (?,?,?,?,?,?,?,?)',
                (record['id'],target['content_id'],target['account_id'],target['platform'],target['post_id'],stamp,source,json.dumps(record,ensure_ascii=False)))
        return record

    def observations(self):
        with closing(self.connect()) as connection:
            return [json.loads(row[0]) for row in connection.execute('SELECT payload FROM content_performance ORDER BY observed_at DESC LIMIT 500')]
