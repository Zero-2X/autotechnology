"""Persistent, low-volume distribution queue with explicit account overrides."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from uuid import uuid4
from packages.contracts.browser_state import merge_job, POST_SUBMIT, ACTIVE
from packages.local_state.media_coordination import media_reference_guard


def fingerprint(content):
    fields = ('title','body','variants','mediaAssets','sourceRecord','creativeBrief','matrixAccountId')
    return sha256(json.dumps({k:content.get(k) for k in fields},sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def review_content(content, platform, mode, *, quality_check=None):
    approval=content.get('approval') or {}
    if all(approval.get(k) is True for k in ('facts_checked','style_checked','rights_checked','media_checked')) and platform in approval.get('platforms',[]) and approval.get('reviewedAt'):
        return []
    if mode!='exceptions': return ['等待人工复核；可在持续发布设置中选择仅处理异常']
    if quality_check is None: return ['内容质量检查尚未配置，等待人工复核']
    selected={**content,'variants':[v for v in content.get('variants',[]) if v.get('platform')==platform]}
    quality=quality_check(selected)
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
        with media_reference_guard(self.path.parent):
            db=sqlite3.connect(self.path,timeout=30);db.row_factory=sqlite3.Row
            try:
                with db: yield db
            finally: db.close()

    def rows(self):
        with self.connect() as db: rows=[dict(r) for r in db.execute('SELECT * FROM queue ORDER BY created_at,rowid')]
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

    def enqueue_finished(self, contents, platform, account_id):
        with self.connect() as db:
            for content in contents:
                if content.get('status') != 'ready' or (content.get('matrixAccountId') or content.get('accountId')) != account_id:
                    continue
                if (content.get('deliveries') or {}).get(platform):
                    continue
                if not any(v.get('platform') == platform and (v.get('video') or {}).get('video_path')
                           for v in content.get('variants', [])):
                    continue
                db.execute(
                    "INSERT INTO queue VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(content_id,platform) DO NOTHING",
                    ('queue-'+uuid4().hex[:16], content['id'], platform, account_id, None,
                     fingerprint(content), 'queued', datetime.now(timezone.utc).isoformat(), None, '', None),
                )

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

    def apply_browser_result(self, jid, result):
        """Follow the same browser job through late results; never enqueue here."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM queue WHERE id=?', (jid,)).fetchone()
            if row is None or row['status'] in {'queued', 'cancelled'}:
                raise ValueError('找不到已派发的队列任务')
            previous = json.loads(row['result']) if row['result'] else {}
            if previous.get('job_id') and result.get('job_id', previous['job_id']) != previous['job_id']:
                raise ValueError('回执与原队列任务不一致')
            if row['status'] == 'outcome_unknown' and previous.get('status') not in POST_SUBMIT:
                previous = {**previous, 'status': 'submitted_unknown', 'requires_requery': True}
            if row['status'] == 'verified':
                previous['status'] = 'verified'
            if result.get('status') == 'verified' and result.get('verification_source') == 'operator_confirmation' and result.get('confirmation'):
                merged = {**previous, **result, 'requires_requery':False}
            else:
                merged = merge_job(previous, result)
            status = merged.get('status')
            if status == 'verified':
                next_status, reason = 'verified', '运营人员已在平台核实，记录来源为人工确认'
            elif status == 'publish_submitted':
                next_status, reason = 'submitted', '原浏览器任务已提交，等待平台核实'
            elif status == 'verification_required':
                next_status, reason = 'verification_required', '等待在原平台窗口完成验证'
            elif status == 'submitted_unknown' or merged.get('requires_requery'):
                next_status, reason = 'outcome_unknown', '原任务结果待核实，不会自动重发'
            elif status in ACTIVE or status == 'submitting_publish':
                next_status, reason = 'dispatching', '原浏览器任务运行中'
            elif status in {'failed', 'login_required', 'operator_action_required'}:
                next_status, reason = 'needs_update', '提交前操作未完成，处理后可重新排队；旧窗口仍须先确认关闭'
            elif status == 'draft_prepared':
                next_status, reason = 'needs_action', '原窗口已填稿，请在原窗口处理并核实，不能重复排队'
            else:
                next_status, reason = 'outcome_unknown', '原任务状态无法确定，请核实'
            db.execute('UPDATE queue SET status=?,reason=?,result=? WHERE id=?', (next_status, reason, json.dumps(merged, ensure_ascii=False), jid))
            return merged

    def overlay(self,state,exclude=None):
        result=deepcopy(state or {});contents=result.setdefault('contents',[])
        for row in self.rows():
            if row['id']==exclude or row['status'] not in {'dispatching','submitted','outcome_unknown','verification_required','needs_action','verified'}: continue
            content=next((c for c in contents if c.get('id')==row['content_id']),None)
            if content is None: content={'id':row['content_id']};contents.append(content)
            receipt = row.get('result') or {}
            delivery = content.setdefault('deliveries',{}).get(row['platform'], {})
            content['deliveries'][row['platform']]={**delivery,'status':'operator_action_required' if row['status']=='needs_action' else row['status'],'accountId':row['account_id'],'submittedAt':row['submitted_at'], 'jobId':receipt.get('job_id'), 'externalId':receipt.get('external_id') or delivery.get('externalId',''), 'verificationSource':receipt.get('verification_source')}
        return result

    def select_account(self,row,state,policy,*,scheduler=None,worker='local'):
        candidates=[];reasons=[]
        queue_rows=self.rows()
        scheduling=policy.get().get('browser_scheduling') if scheduler is not None else None
        for account in state.get('accounts',[]):
            if account.get('platform')!=row['platform'] or account.get('status')!='connected': continue
            if row['requested_account'] and account.get('id')!=row['requested_account']: continue
            guard=policy.guard(action='publish_api',account_key=account['id'],content_id=row['content_id'],state=state)
            if not guard['allowed']: reasons.extend(guard['reasons']);continue
            if scheduler is not None:
                capacity=scheduler.available(row['platform'],account['id'],worker,scheduling)
                if not capacity['allowed']:reasons.append(capacity['reason']);continue
            pending=sum(q['status']=='queued' and q['requested_account']==account['id'] for q in queue_rows)
            candidates.append((guard['counts']['today'],guard['counts']['this_week'],pending,account['id'],account))
        if not candidates: return None,list(dict.fromkeys(reasons)) or ['等待对应账号登录；手动指定账号不会被自动替换']
        return min(candidates,key=lambda x:x[:4])[-1],[]
