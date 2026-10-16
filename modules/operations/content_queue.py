"""Persistent, low-volume distribution queue with explicit account overrides."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from uuid import uuid4


def fingerprint(content):
    fields = ('title','body','variants','mediaAssets','sourceRecord','creativeBrief','matrixAccountId')
    return sha256(json.dumps({k:content.get(k) for k in fields},sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def review_content(content, platform, mode):
    approval=content.get('approval') or {}
    if all(approval.get(k) is True for k in ('facts_checked','style_checked','rights_checked','media_checked')) and platform in approval.get('platforms',[]) and approval.get('reviewedAt'):
        return []
    if mode!='exceptions': return ['等待人工复核；可在持续发布设置中选择仅处理异常']
    from modules.content_studio.service import check_saved_content_quality
    selected={**content,'variants':[v for v in content.get('variants',[]) if v.get('platform')==platform]}
    quality=check_saved_content_quality(selected)
    reasons=[]
    if quality.get('editorial_score',0)<82: reasons.append('内容质量检查未通过')
    flags=set(quality.get('risk_flags',[]))-{'human_review_required'}
    labels={'editorial_rewrite_required':'需要完善原创分析','source_rights_review':'来源使用依据待确认','ai_tone_review':'模板化表达需修改','editorial_issues_pending':'事实或文案问题待处理','video_asset_required':'等待导出成片'}
    if flags: reasons.append('待处理内容问题：'+'、'.join(labels.get(f,'内容检查未通过') for f in sorted(flags)))
    source=content.get('sourceRecord') or {}
    if not source.get('excerpt') or source.get('rights_status')!='verified_basis': reasons.append('需要来源摘录及明确的使用依据')
    variant=next((v for v in content.get('variants',[]) if v.get('platform')==platform),{})
    if not variant.get('body'): reasons.append('缺少平台正文')
    if platform in {'抖音','YouTube','TikTok'} and not variant.get('video',{}).get('video_path'): reasons.append('等待导出实际视频')
    if platform=='小红书' and not any(a.get('platform')==platform and a.get('data_uri') and a.get('source')!='placeholder_svg' for a in content.get('mediaAssets',[])): reasons.append('等待导入正式配图')
    return reasons


class ContentQueue:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY,content_id TEXT,platform TEXT,
                requested_account TEXT,account_id TEXT,fingerprint TEXT,status TEXT,created_at TEXT,
                submitted_at TEXT,reason TEXT,result TEXT,UNIQUE(content_id,platform))''')

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=30);db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()

    def rows(self):
        with self.connect() as db: rows=[dict(r) for r in db.execute('SELECT * FROM queue ORDER BY created_at')]
        for row in rows: row['result']=json.loads(row['result']) if row['result'] else None
        return rows

    def add(self,content,platform,account_id=None):
        if content.get('status') not in {'draft','review','ready'}: raise ValueError('只能为尚未发布的草稿排队')
        if not any(v.get('platform')==platform for v in content.get('variants',[])): raise ValueError('缺少所选平台的内容版本')
        if content.get('matrixAccountId') and account_id!=content['matrixAccountId']: raise ValueError('矩阵任务必须使用已绑定账号')
        stamp=datetime.now(timezone.utc).isoformat()
        with self.connect() as db:
            previous=db.execute('SELECT * FROM queue WHERE content_id=? AND platform=?',(content['id'],platform)).fetchone()
            if previous and previous['status'] not in {'queued','cancelled','needs_update'}: raise ValueError('该内容已经开始提交，请先核实已有结果')
            jid=previous['id'] if previous else 'queue-'+uuid4().hex[:16]
            db.execute('INSERT OR REPLACE INTO queue VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                (jid,content['id'],platform,account_id,None,fingerprint(content),'queued',stamp,None,'',None))
        return jid

    def cancel(self,jid):
        with self.connect() as db:
            changed=db.execute("UPDATE queue SET status='cancelled' WHERE id=? AND status IN ('queued','needs_update')",(jid,)).rowcount
            if not changed: raise ValueError('任务已开始提交，不能取消或重新发送')

    def update(self,jid,status,reason='',result=None):
        with self.connect() as db: db.execute('UPDATE queue SET status=?,reason=?,result=COALESCE(?,result) WHERE id=?',
            (status,reason,json.dumps(result,ensure_ascii=False) if result is not None else None,jid))

    def claim(self,jid,account_id):
        with self.connect() as db:
            return db.execute("UPDATE queue SET status='dispatching',account_id=?,submitted_at=?,reason='' WHERE id=? AND status='queued'",
                (account_id,datetime.now(timezone.utc).isoformat(),jid)).rowcount==1

    def overlay(self,state,exclude=None):
        result=deepcopy(state or {});contents=result.setdefault('contents',[])
        for row in self.rows():
            if row['id']==exclude or row['status'] not in {'dispatching','submitted','outcome_unknown','verified'}: continue
            content=next((c for c in contents if c.get('id')==row['content_id']),None)
            if content is None: content={'id':row['content_id']};contents.append(content)
            content.setdefault('deliveries',{})[row['platform']]={'status':row['status'],'accountId':row['account_id'],'submittedAt':row['submitted_at']}
        return result

    def select_account(self,row,state,policy):
        candidates=[];reasons=[]
        for account in state.get('accounts',[]):
            if account.get('platform')!=row['platform'] or account.get('status')!='connected': continue
            if row['requested_account'] and account.get('id')!=row['requested_account']: continue
            guard=policy.guard(action='publish_api',account_key=account['id'],content_id=row['content_id'],state=state)
            if not guard['allowed']: reasons.extend(guard['reasons']);continue
            pending=sum(q['status']=='queued' and q['requested_account']==account['id'] for q in self.rows())
            candidates.append((guard['counts']['today'],guard['counts']['this_week'],pending,account['id'],account))
        if not candidates: return None,list(dict.fromkeys(reasons)) or ['等待对应账号登录；手动指定账号不会被自动替换']
        return min(candidates,key=lambda x:x[:4])[-1],[]
