"""Workspace-local browser publishing capacity; independent of delivery claims.

Only an unbound preparation may expire. Once handed to a browser job, elapsed
time and missing process metadata never prove that the browser has finished.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
from hashlib import sha256
from pathlib import Path
import sqlite3
import time
from uuid import uuid4
from packages.local_state.processes import runtime_identity
from packages.local_state.ports import ProcessIdentityReader
from .runtime import browser_worker_identity as worker_identity


class BrowserSchedulingError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def clean_scheduling(value=None):
    value = {} if value is None else value
    if not isinstance(value, dict) or set(value)-{'total_active','platform_active','worker_active','platforms','workers'}:
        raise ValueError('浏览器调度配置字段无效')
    def limit(raw):
        if type(raw) is not int or not 1 <= raw <= 20:
            raise ValueError('浏览器并发容量必须为 1–20 的整数')
        return raw
    result = {key:limit(value.get(key,2)) for key in ('total_active','platform_active','worker_active')}
    for key in ('platforms','workers'):
        raw = value.get(key,{})
        if not isinstance(raw,dict) or len(raw)>200:
            raise ValueError('平台/Worker 调度配置必须为有界对象')
        if any(not isinstance(k,str) or not k.strip() or k!=k.strip() or len(k)>120 for k in raw):
            raise ValueError('平台/Worker 调度标识无效')
        result[key] = {k:limit(v) for k,v in raw.items()}
    return result


class BrowserScheduler:
    def __init__(self,path,*,clock=time.time,identify_process: ProcessIdentityReader=runtime_identity):
        self.path,self.clock = Path(path),clock
        self.identify_process = identify_process
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('''CREATE TABLE IF NOT EXISTS browser_resources(
                id TEXT PRIMARY KEY,platform TEXT NOT NULL,account_id TEXT NOT NULL,worker_id TEXT NOT NULL,
                request_key TEXT NOT NULL,state TEXT NOT NULL CHECK(state IN ('reserved','bound','released')),
                job_id TEXT,created_at REAL NOT NULL,expires_at REAL NOT NULL,started_at REAL,
                released_at REAL,release_reason TEXT,result_json TEXT,handoff_complete INTEGER NOT NULL DEFAULT 0,
                owner_json TEXT NOT NULL DEFAULT '{}',
                UNIQUE(platform,job_id))''')
            if 'handoff_complete' not in {r['name'] for r in db.execute('PRAGMA table_info(browser_resources)')}:
                db.execute('ALTER TABLE browser_resources ADD COLUMN handoff_complete INTEGER NOT NULL DEFAULT 0')
            if 'owner_json' not in {r['name'] for r in db.execute('PRAGMA table_info(browser_resources)')}:
                db.execute("ALTER TABLE browser_resources ADD COLUMN owner_json TEXT NOT NULL DEFAULT '{}'")
            db.execute("CREATE INDEX IF NOT EXISTS browser_resources_active ON browser_resources(state,platform,account_id,worker_id)")
            db.execute('''CREATE TABLE IF NOT EXISTS browser_resource_events(
                id INTEGER PRIMARY KEY,resource_id TEXT NOT NULL,event_type TEXT NOT NULL,
                actor_id TEXT NOT NULL,occurred_at REAL NOT NULL,details TEXT NOT NULL)''')

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=15);db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()

    def _expire(self,db):
        db.execute("UPDATE browser_resources SET state='released',released_at=?,release_reason='preparation_expired' WHERE state='reserved' AND job_id IS NULL AND expires_at<=?",(self.clock(),self.clock()))

    @staticmethod
    def _decision(rows,platform,account_id,worker,config):
        conditions = (
            (any(r['platform']==platform and r['account_id']==account_id for r in rows),'ACCOUNT_BUSY','该账号有浏览器发布任务占用，请等待原任务结束'),
            (len(rows)>=config['total_active'],'GLOBAL_CAPACITY','浏览器总容量已满，等待空闲位置'),
            (sum(r['platform']==platform for r in rows)>=config['platforms'].get(platform,config['platform_active']),'PLATFORM_CAPACITY','该平台浏览器容量已满，等待空闲位置'),
            (sum(r['worker_id'] in {worker,'legacy'} for r in rows)>=config['workers'].get(worker,config['worker_active']),'WORKER_CAPACITY','当前 Worker 容量已满，等待空闲位置'),
        )
        return next(({'allowed':False,'code':code,'reason':reason} for denied,code,reason in conditions if denied),{'allowed':True,'code':'AVAILABLE','reason':''})

    def available(self,platform,account_id,worker,config):
        config=clean_scheduling(config);worker=worker_identity(worker)
        with self.connect() as db:
            self._expire(db)
            rows=db.execute("SELECT * FROM browser_resources WHERE state!='released'").fetchall()
            return self._decision(rows,platform,account_id,worker,config)

    def acquire(self,*,platform,account_id,worker,request_key,config):
        config=clean_scheduling(config);worker=worker_identity(worker)
        if any(not isinstance(v,str) or not v.strip() or len(v)>200 for v in (platform,account_id,request_key)):
            raise ValueError('浏览器调度身份无效')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');self._expire(db)
            rows=db.execute("SELECT * FROM browser_resources WHERE state!='released'").fetchall()
            decision=self._decision(rows,platform,account_id,worker,config)
            if not decision['allowed']:
                raise BrowserSchedulingError(decision['code'],decision['reason'])
            identity='resource-'+uuid4().hex
            now=self.clock()
            db.execute("INSERT INTO browser_resources(id,platform,account_id,worker_id,request_key,state,created_at,expires_at,owner_json) VALUES(?,?,?,?,?,'reserved',?,?,?)",
                (identity,platform,account_id,worker,request_key,now,now+90,json.dumps(self.identify_process())))
            return identity

    def bind(self,identity,job_id):
        if not isinstance(job_id,str) or not job_id.strip() or len(job_id)>200:
            raise ValueError('浏览器任务编号无效')
        with self.connect() as db:
            changed=db.execute("UPDATE browser_resources SET state='bound',job_id=?,started_at=COALESCE(started_at,?) WHERE id=? AND ((state='reserved' AND expires_at>?) OR (state='bound' AND job_id=?))",
                (job_id,self.clock(),identity,self.clock(),job_id)).rowcount
            if changed!=1:
                raise BrowserSchedulingError('RESOURCE_CHANGED','浏览器资源占用已失效，未启动新任务')

    def abandon_unstarted(self,identity):
        with self.connect() as db:
            db.execute("UPDATE browser_resources SET state='released',released_at=?,release_reason='launch_not_started' WHERE id=? AND state!='released'",(self.clock(),identity))

    def finish_handoff(self,identity):
        with self.connect() as db:
            db.execute("UPDATE browser_resources SET handoff_complete=1 WHERE id=? AND state='bound'",(identity,))

    def handoff_owner(self,identity):
        with self.connect() as db:
            row=db.execute('SELECT owner_json FROM browser_resources WHERE id=?',(identity,)).fetchone()
            return json.loads(row['owner_json']) if row else {}

    def observe(self,*,platform,account_id,job_id,worker='legacy',request_key=None):
        """Adopt pre-upgrade jobs once; a released row is a durable tombstone."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            request_key=request_key or 'legacy:'+str(job_id)
            if job_id is None and db.execute("SELECT 1 FROM browser_resources WHERE platform=? AND account_id=? AND state!='released'",(platform,account_id)).fetchone():
                return  # A current preparation already protects this account.
            now=self.clock()
            identity='resource-legacy-'+sha256(json.dumps([platform,account_id,request_key]).encode()).hexdigest() if job_id is None else 'resource-'+uuid4().hex
            db.execute("INSERT INTO browser_resources(id,platform,account_id,worker_id,request_key,state,job_id,created_at,expires_at,started_at,handoff_complete) VALUES(?,?,?,?,?,'bound',?,?,?,?,1) ON CONFLICT DO NOTHING",
                (identity,platform,account_id,worker,request_key,job_id,now,now,now))

    def refresh(self,probe):
        with self.connect() as db:
            self._expire(db)
            rows=[dict(r) for r in db.execute("SELECT * FROM browser_resources WHERE state='bound'")]
        for row in rows:
            if row['job_id'] is None:continue
            try:result=probe(row)
            except (OSError,ValueError,KeyError):continue
            if not isinstance(result,dict) or result.get('job_id')!=row['job_id'] or any(k in result and result[k]!=v for k,v in (('platform',row['platform']),('account_key',row['account_id']))):
                continue
            fields=('status','launch_not_started','browser_context_closed','resource_task_finished','requires_requery')
            safe={k:result[k] for k in fields if k in result}
            released=any(result.get(k) is True for k in ('launch_not_started','browser_context_closed','resource_task_finished'))
            with self.connect() as db:
                db.execute("UPDATE browser_resources SET result_json=?,state=CASE WHEN ? THEN 'released' ELSE state END,released_at=CASE WHEN ? THEN ? ELSE released_at END,release_reason=CASE WHEN ? THEN 'worker_finished' ELSE release_reason END WHERE id=? AND state='bound' AND job_id=?",
                    (json.dumps(safe,ensure_ascii=False),released,released,self.clock(),released,row['id'],row['job_id']))

    def release_confirmed(self,identity,*,job_id,window_closed,reason,actor_id,owner_stopped=False):
        if window_closed is not True or not isinstance(reason,str) or not 5<=len(reason.strip())<=1000 or not actor_id:
            raise ValueError('请确认原窗口已关闭，并填写 5–1000 字说明')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM browser_resources WHERE id=?',(identity,)).fetchone()
            if row is None or row['job_id']!=job_id or (job_id is None and not row['request_key'].startswith('legacy-unbound:')):
                raise ValueError('资源占用与原任务不一致，请刷新后核对')
            if row['state']=='released':return
            if not row['handoff_complete'] and owner_stopped is not True:
                raise ValueError('原任务仍在启动交接，请等待交接结束后核对窗口')
            now=self.clock()
            db.execute("UPDATE browser_resources SET state='released',released_at=?,release_reason='operator_window_closed' WHERE id=?",(now,identity))
            db.execute("INSERT INTO browser_resource_events(resource_id,event_type,actor_id,occurred_at,details) VALUES(?,'operator_window_closed',?,?,?)",
                (identity,actor_id,now,json.dumps({'job_id':job_id,'reason':reason.strip()},ensure_ascii=False)))

    def platform_last_started(self):
        with self.connect() as db:
            return dict(db.execute('SELECT platform,MAX(started_at) FROM browser_resources WHERE started_at IS NOT NULL GROUP BY platform').fetchall())

    def snapshot(self,config,worker):
        with self.connect() as db:
            self._expire(db)
            rows=[dict(r) for r in db.execute("SELECT id,platform,account_id,worker_id,request_key,state,job_id,created_at,started_at,result_json,handoff_complete FROM browser_resources WHERE state!='released' ORDER BY created_at")]
            events=[dict(r) for r in db.execute('SELECT * FROM browser_resource_events ORDER BY id DESC LIMIT 30')]
        for row in rows:
            row['result']=json.loads(row.pop('result_json') or '{}')
            row['legacy_unbound']=row['job_id'] is None and row['request_key'].startswith('legacy-unbound:')
        for event in events:event['details']=json.loads(event['details'])
        return {'config':clean_scheduling(config),'worker_id':worker_identity(worker),'active':rows,'events':events,
                'counts':{'total':len(rows),'worker':sum(r['worker_id'] in {worker,'legacy'} for r in rows),
                          'platforms':{p:sum(r['platform']==p for r in rows) for p in {r['platform'] for r in rows}}}}
