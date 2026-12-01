from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, Event
from uuid import uuid4

import pytest

from infra.foundation.task_claim import TaskClaimStore, LeaseTokenInvalidError
from infra.foundation.task_queue import TaskJobQueue, TaskQueueConflictError
from infra.foundation.outbox import EventEnvelope, OutboxStore, OutboxError


NOW = datetime(2026, 11, 3, tzinfo=timezone.utc)


def job_args(org, key):
    return dict(org_id=org, job_type="fixture", aggregate_type="Content", aggregate_id=str(uuid4()),
        aggregate_version=1, payload_ref="private://fixture/input", idempotency_key=key, trace_id="g01-test", now=NOW)


def enqueue(pg, org, key):
    conn = pg.connect()
    job = TaskJobQueue(conn, dialect="postgresql").enqueue(**job_args(org, key))
    conn.commit()
    return job


def test_foundation_bootstrap_twice_retains_rows(pg):
    # Reuse an older Alembic version table; its default width must be widened
    # before reaching this repository's longer revision IDs.
    conn = pg.connect()
    conn.execute("CREATE TABLE alembic_version(version_num VARCHAR(32) PRIMARY KEY)")
    conn.commit()
    pg.bootstrap()
    assert conn.execute("SELECT character_maximum_length FROM information_schema.columns WHERE table_schema=%s AND table_name='alembic_version' AND column_name='version_num'",(pg.schema,)).fetchone()[0] == 128
    conn.execute("INSERT INTO task_jobs(id,org_id,job_type,queue_name,aggregate_type,aggregate_id,aggregate_version,payload_ref,payload_hash,status,max_attempts,available_at,idempotency_key,trace_id,created_at,updated_at) VALUES(%s,%s,'fixture','default','Content',%s,1,'private://fixture/input',%s,'queued',3,%s,'seed','trace',%s,%s)",
        (str(uuid4()),str(uuid4()),str(uuid4()),'0'*64,NOW.isoformat(),NOW.isoformat(),NOW.isoformat()))
    conn.commit()
    before = conn.execute("SELECT version_num FROM alembic_version").fetchone()
    conn.commit()
    pg.bootstrap()
    assert conn.execute("SELECT count(*) FROM task_jobs").fetchone()[0] == 1
    assert conn.execute("SELECT version_num FROM alembic_version").fetchone() == before


def test_experiment_versions_keep_tenant_and_immutability_guards(pg):
    import psycopg
    pg.bootstrap()
    conn = pg.connect()
    org, experiment = str(uuid4()),str(uuid4())
    for version in (1,2):
        conn.execute("INSERT INTO feedback_experiments VALUES(%s,%s,%s,'{}',%s)",(org,experiment,version,'0'*64))
    conn.commit()
    with pytest.raises(psycopg.errors.RaiseException,match="experiment tenant mismatch"):
        conn.execute("INSERT INTO feedback_experiment_samples VALUES(%s,%s,%s,'{}',%s)",(str(uuid4()),str(uuid4()),experiment,'0'*64))
    conn.rollback()
    conn.execute("INSERT INTO feedback_experiment_samples VALUES(%s,%s,%s,'{}',%s)",(org,str(uuid4()),experiment,'0'*64))
    conn.commit()
    with pytest.raises(psycopg.errors.RaiseException,match="append-only"):
        conn.execute("DELETE FROM feedback_experiments WHERE org_id=%s",(org,))
    conn.rollback()
    assert conn.execute("SELECT count(*) FROM feedback_experiments").fetchone()[0] == 2


def test_postgres_queue_concurrent_enqueue_is_idempotent_and_hash_bound(pg):
    pg.bootstrap()
    org = str(uuid4())
    args = job_args(org, "same-key")
    queues = [TaskJobQueue(pg.connect(), dialect="postgresql") for _ in range(4)]
    barrier = Barrier(4)
    def add(queue):
        barrier.wait(timeout=10)
        job = queue.enqueue(**args)
        queue.connection.commit()
        return job
    with ThreadPoolExecutor(4) as pool:
        jobs = list(pool.map(add, queues))
    assert len({j.id for j in jobs}) == 1
    assert len(queues[0].poll_ready(org_id=org, now=NOW)) == 1
    with pytest.raises(TaskQueueConflictError):
        queues[0].enqueue(**(args | {"payload_ref": "private://fixture/changed"}))
    queues[0].connection.rollback()


def test_claim_expiry_heartbeat_and_old_token_rejection(pg):
    pg.bootstrap()
    org = str(uuid4())
    job = enqueue(pg,org,"claim")
    first = TaskClaimStore(pg.connect(), dialect="postgresql", lease_seconds=2)
    lease = first.claim(org_id=org,worker_id="first",now=NOW)[0]
    renewed = first.heartbeat(job_id=job.id,lease_token=lease.lease_token,org_id=org,
        worker_id="first",now=NOW+timedelta(seconds=1))
    assert renewed.lease_until > lease.lease_until
    second = TaskClaimStore(pg.connect(), dialect="postgresql", lease_seconds=2)
    replacement = second.claim(org_id=org,worker_id="second",now=NOW+timedelta(seconds=4))[0]
    with pytest.raises(LeaseTokenInvalidError):
        first.complete(job_id=job.id,lease_token=lease.lease_token,org_id=org,now=NOW+timedelta(seconds=4))
    assert second.complete(job_id=job.id,lease_token=replacement.lease_token,org_id=org,
        now=NOW+timedelta(seconds=4)).status == "succeeded"


def test_database_disconnect_releases_uncommitted_claim_lock(pg):
    import psycopg
    pg.bootstrap()
    org = str(uuid4())
    job = enqueue(pg,org,"disconnect")
    broken = pg.connect()
    pid = broken.info.backend_pid
    broken.execute("SELECT id FROM task_jobs WHERE id=%s FOR UPDATE",(job.id,))
    pg.admin.execute("SELECT pg_terminate_backend(%s)",(pid,))
    with pytest.raises(psycopg.OperationalError):
        broken.execute("SELECT 1")
    restored = TaskClaimStore(pg.connect(),dialect="postgresql")
    assert restored.claim(org_id=org,worker_id="replacement",now=NOW)[0].job_id == job.id


def test_outbox_concurrent_claim_and_stale_owner_rejection(pg):
    pg.bootstrap()
    org, other = str(uuid4()),str(uuid4())
    seed = OutboxStore(pg.connect(),dialect="postgresql",lease_seconds=2)
    events = []
    for i in range(21):
        event = EventEnvelope.create(event_type="fixture.ready",event_schema_version=1,occurred_at=NOW,
            org_id=org if i<20 else other, trace_id="g01-test", aggregate_type="Content",aggregate_id=str(uuid4()),
            aggregate_version=1,actor_type="system",idempotency_key=f"event-{i}",payload={"ref":"private://fixture/input"})
        events.append(seed.append(event,available_at=NOW))
    seed.connection.commit()
    stores = [OutboxStore(pg.connect(),dialect="postgresql",lease_seconds=2) for _ in range(4)]
    barrier = Barrier(4)
    def claim(i):
        barrier.wait(timeout=10)
        return stores[i].claim(worker_id=f"worker-{i}",org_id=org,now=NOW,limit=5)
    with ThreadPoolExecutor(4) as pool:
        batches = list(pool.map(claim,range(4)))
    claimed = [e for batch in batches for e in batch]
    assert len(claimed) == len({e.event_id for e in claimed}) == 20
    assert events[-1].event_id not in {e.event_id for e in claimed}
    replacement = seed.claim(worker_id="replacement",org_id=org,now=NOW+timedelta(seconds=3),limit=20)
    assert len(replacement) == 20
    with pytest.raises(OutboxError):
        stores[0].mark_published(batches[0][0].event_id,worker_id="worker-0",org_id=org,now=NOW+timedelta(seconds=3))
    for event in replacement:
        assert seed.mark_published(event.event_id,worker_id="replacement",org_id=org,now=NOW+timedelta(seconds=3)).status == "published"


def test_four_worker_processes_complete_each_task_once(pg):
    import json
    import os
    from pathlib import Path
    import subprocess
    import sys
    pg.bootstrap()
    org, other = str(uuid4()),str(uuid4())
    conn = pg.connect()
    conn.execute("CREATE TABLE test_worker_barrier(worker_id TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE test_worker_effects(job_id TEXT PRIMARY KEY,worker_id TEXT NOT NULL)")
    conn.commit()
    queue = TaskJobQueue(conn,dialect="postgresql")
    for i in range(20):
        queue.enqueue(**job_args(org,f"job-{i}"))
    foreign = queue.enqueue(**job_args(other,"other-tenant"))
    conn.commit()
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(str(p) for p in sys.path if p)
    root = Path(__file__).resolve().parents[2]
    processes = []
    try:
        for i in range(4):
            processes.append(subprocess.Popen([sys.executable,str(root/"tests/postgres/worker_probe.py"),
                "--config",pg.config_path,"--schema",pg.schema,"--org",org,"--worker",f"process-{i}"],
                cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0))
        reports = []
        for process in processes:
            stdout,stderr = process.communicate(timeout=45)
            assert process.returncode == 0,stderr
            reports.append(json.loads(stdout))
        assert sum(r["completed"] for r in reports) == 20
    finally:
        for process in processes:
            if process.poll() is None:
                process.kill()
            process.communicate(timeout=10)
    assert conn.execute("SELECT count(*) FROM test_worker_effects").fetchone()[0] == 20
    assert conn.execute("SELECT count(*) FROM task_jobs WHERE org_id=%s AND status='succeeded' AND attempt_count=1",(org,)).fetchone()[0] == 20
    assert conn.execute("SELECT status FROM task_jobs WHERE id=%s",(foreign.id,)).fetchone()[0] == "queued"


def test_worker_unknown_failure_goes_to_human_without_retry(pg):
    from apps.worker.main import create_worker_runtime
    from apps.worker.runtime import WorkerSettings
    from infra.foundation.task_failure import TaskFailureStore
    from infra.foundation.task_failure_facade import TaskFailureFacade
    pg.bootstrap()
    org = str(uuid4())
    job = enqueue(pg,org,"unknown")
    def handler(job,context):
        raise RuntimeError("sensitive payload must not be persisted")
    conn = pg.connect()
    worker = create_worker_runtime(settings=WorkerSettings(worker_id="fixture-failure",org_id=org),
        claim_store=TaskClaimStore(conn,dialect="postgresql"),
        failure_facade=TaskFailureFacade(TaskFailureStore(conn,dialect="postgresql")),handlers={"fixture":handler})
    tick = worker.run_once()
    assert tick.failed_jobs == 1 and tick.completed_jobs == 0
    assert conn.execute("SELECT status FROM task_jobs WHERE id=%s",(job.id,)).fetchone()[0] == "failed"
    failure = conn.execute("SELECT error_class,message_redacted FROM task_failures WHERE job_id=%s",(job.id,)).fetchone()
    assert failure[0] == "unknown" and "sensitive payload" not in failure[1]
    assert conn.execute("SELECT count(*) FROM human_tasks WHERE org_id=%s",(org,)).fetchone()[0] == 1


def test_expired_scan_cannot_retire_heartbeat_being_committed(pg):
    import time
    from infra.foundation.task_claim import JobNotClaimableError
    pg.bootstrap()
    org = str(uuid4())
    conn = pg.connect()
    job = TaskJobQueue(conn,dialect="postgresql").enqueue(**(job_args(org,"last-attempt") | {"max_attempts":1}))
    conn.commit()
    heartbeat_conn = pg.connect()
    lease = TaskClaimStore(heartbeat_conn,dialect="postgresql",lease_seconds=10).claim(org_id=org,worker_id="active",now=NOW)[0]
    ready, release = Event(),Event()
    class HoldCommit:
        def execute(self,*args): return heartbeat_conn.execute(*args)
        def rollback(self): return heartbeat_conn.rollback()
        def commit(self):
            ready.set()
            assert release.wait(timeout=10)
            heartbeat_conn.commit()
    active = TaskClaimStore(HoldCommit(),dialect="postgresql",lease_seconds=10)
    contender_conn = pg.connect()
    contender = TaskClaimStore(contender_conn,dialect="postgresql",lease_seconds=10)
    def scan():
        with pytest.raises(JobNotClaimableError):
            contender.claim(org_id=org,worker_id="scanner",now=NOW+timedelta(seconds=11))
    with ThreadPoolExecutor(2) as pool:
        beat = pool.submit(active.heartbeat,job_id=job.id,lease_token=lease.lease_token,org_id=org,
            worker_id="active",now=NOW+timedelta(seconds=9))
        assert ready.wait(timeout=10)
        scanning = pool.submit(scan)
        try:
            deadline = time.monotonic()+3
            while not scanning.done() and time.monotonic()<deadline:
                row = pg.admin.execute("SELECT wait_event_type FROM pg_stat_activity WHERE pid=%s",(contender_conn.info.backend_pid,)).fetchone()
                if row and row[0] == "Lock":
                    break
                time.sleep(0.02)
        finally:
            release.set()
        renewed = beat.result(timeout=10)
        scanning.result(timeout=10)
    assert renewed.lease_until > lease.lease_until
    assert conn.execute("SELECT status FROM task_jobs WHERE id=%s",(job.id,)).fetchone()[0] == "leased"
    assert conn.execute("SELECT lease_token FROM task_job_leases WHERE job_id=%s",(job.id,)).fetchone()[0] == lease.lease_token
