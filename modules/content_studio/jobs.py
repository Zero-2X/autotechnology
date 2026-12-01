"""Durable local text-generation batches. Never publishes or generates images."""
from contextlib import closing, contextmanager, nullcontext
from datetime import datetime,timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import threading
from uuid import uuid4
from packages.local_state.media_coordination import media_reference_guard


def now():return datetime.now(timezone.utc).isoformat()


def imported_generation_ids(path, content_id, account_id):
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.absolute().as_uri() + '?mode=ro', uri=True, timeout=15)) as db:
        return [row[0] for row in db.execute('SELECT id FROM jobs WHERE imported_content_id=? AND account_id=?', (content_id, account_id))]


@contextmanager
def worker_lease(path):
    """The OS releases this lock on process exit; a state row is not liveness."""
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+b') as file:
        if not file.tell():file.write(b'0');file.flush()
        file.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(file.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            yield False;return
        try:yield True
        finally:
            file.seek(0)
            if os.name=='nt':msvcrt.locking(file.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(file.fileno(),fcntl.LOCK_UN)


class GenerationJobs:
    def __init__(self,path,generate_batch,*,measure_batch=None):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        self.lease_path=self.path.with_suffix('.worker.lock');self.generate_batch=generate_batch
        self.measure_batch = measure_batch or (lambda job, batch: nullcontext())
        self._thread=None;self._start_lock=threading.Lock()
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY, signature TEXT NOT NULL, account_id TEXT NOT NULL, pillar TEXT NOT NULL,
                command TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                error TEXT, imported_content_id TEXT);
                CREATE UNIQUE INDEX IF NOT EXISTS pending_signature ON jobs(signature) WHERE imported_content_id IS NULL;
                CREATE TABLE IF NOT EXISTS batches(job_id TEXT NOT NULL, position INTEGER NOT NULL, platforms TEXT NOT NULL,
                result TEXT, PRIMARY KEY(job_id,position));''')

    @contextmanager
    def connect(self):
        with media_reference_guard(self.path.parent):
            db=sqlite3.connect(self.path,timeout=30);db.row_factory=sqlite3.Row
            try:
                with db:yield db
            finally:db.close()

    def create(self,command,account_id,pillar):
        self.recover()
        signature=sha256(json.dumps([command,account_id,pillar],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            existing=db.execute('SELECT id FROM jobs WHERE signature=? AND imported_content_id IS NULL',(signature,)).fetchone()
            if existing:return self.get(existing['id'])
            jid='gen-'+uuid4().hex[:16];stamp=now()
            db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)',(jid,signature,account_id,pillar,json.dumps(command,ensure_ascii=False),'queued',stamp,stamp,None,None))
            platforms=command['platforms']
            for index in range(0,len(platforms),2):
                db.execute('INSERT INTO batches VALUES(?,?,?,NULL)',(jid,index//2,json.dumps(platforms[index:index+2],ensure_ascii=False)))
        self.start();return self.get(jid)

    def get(self,jid,*,results=True):
        with self.connect() as db:
            row=db.execute('SELECT * FROM jobs WHERE id=?',(jid,)).fetchone()
            if not row:raise ValueError('找不到这条生成任务')
            batches=db.execute('SELECT * FROM batches WHERE job_id=? ORDER BY position',(jid,)).fetchall()
        result={k:row[k] for k in ('id','account_id','pillar','status','created_at','updated_at','imported_content_id')}
        result['command']=json.loads(row['command']);result['error']=json.loads(row['error']) if row['error'] else None
        result['batches']=[{'platforms':json.loads(b['platforms']),'completed':b['result'] is not None} for b in batches]
        if results:result['results']=[json.loads(b['result']) for b in batches if b['result'] is not None]
        return result

    def recent(self):
        self.recover();self.start()
        with self.connect() as db:ids=[r['id'] for r in db.execute('SELECT id FROM jobs WHERE imported_content_id IS NULL ORDER BY created_at DESC')]
        return [self.get(jid,results=False) for jid in ids]

    def recover(self):
        with worker_lease(self.lease_path) as acquired:
            if acquired:
                with self.connect() as db:
                    db.execute("UPDATE jobs SET status='interrupted',updated_at=?,error=? WHERE status='running'",(now(),json.dumps({'code':'WORKER_INTERRUPTED','message':'生成进程已停止；已完成批次保留，可继续未完成部分。'},ensure_ascii=False)))

    def resume(self,jid):
        self.recover()
        with self.connect() as db:
            if not db.execute('SELECT id FROM jobs WHERE id=?',(jid,)).fetchone():raise ValueError('找不到这条生成任务')
            db.execute("UPDATE jobs SET status='queued',error=NULL,updated_at=? WHERE id=? AND status IN ('failed','interrupted') AND imported_content_id IS NULL",(now(),jid))
        self.start();return self.get(jid)

    def imported(self,jid,content_id):
        with self.connect() as db:
            row=db.execute('SELECT status,imported_content_id FROM jobs WHERE id=?',(jid,)).fetchone()
            if not row or row['status']!='completed':raise ValueError('生成任务尚未完成')
            if row['imported_content_id'] and row['imported_content_id']!=content_id:raise ValueError('该任务已经保存为另一份草稿')
            db.execute('UPDATE jobs SET imported_content_id=?,updated_at=? WHERE id=?',(content_id,now(),jid))

    def start(self):
        with self._start_lock:
            if self._thread and self._thread.is_alive():return
            self._thread=threading.Thread(target=self._drain,daemon=True,name='content-generation')
            self._thread.start()

    def _drain(self):
        with worker_lease(self.lease_path) as acquired:
            if not acquired:return
            with self.connect() as db:
                db.execute("UPDATE jobs SET status='interrupted',updated_at=? WHERE status='running'",(now(),))
            while True:
                with self.connect() as db:
                    row=db.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone()
                    if not row:return
                    jid=row['id'];db.execute("UPDATE jobs SET status='running',updated_at=?,error=NULL WHERE id=?",(now(),jid))
                job=self.get(jid)
                for index,batch in enumerate(job['batches']):
                    if batch['completed']:continue
                    try:
                        with self.measure_batch(jid, index):
                            result=self.generate_batch({**job['command'],'platforms':batch['platforms']})
                        if not isinstance(result,dict) or {v.get('platform') for v in result.get('variants',[])}!=set(batch['platforms']):
                            raise ValueError('生成结果的平台与任务不一致')
                        encoded=json.dumps(result,ensure_ascii=False)
                    except Exception as exc:
                        detail=getattr(exc,'detail',None)
                        error={'code':detail.get('code','GENERATION_FAILED'),'message':detail.get('message','本批生成失败，已完成部分保留。')} if isinstance(detail,dict) else {'code':'GENERATION_FAILED','message':'本批生成失败，已完成部分保留。'}
                        error['error_type']=type(exc).__name__
                        with self.connect() as db:db.execute("UPDATE jobs SET status='failed',updated_at=?,error=? WHERE id=?",(now(),json.dumps(error,ensure_ascii=False),jid))
                        break
                    with self.connect() as db:
                        db.execute('UPDATE batches SET result=? WHERE job_id=? AND position=?',(encoded,jid,index))
                        db.execute('UPDATE jobs SET updated_at=? WHERE id=?',(now(),jid))
                else:
                    with self.connect() as db:db.execute("UPDATE jobs SET status='completed',updated_at=? WHERE id=?",(now(),jid))
