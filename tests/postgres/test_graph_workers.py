from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, Event
from uuid import uuid4

import pytest

from orchestration import GraphDefinition, GraphError, GraphInterrupt, GraphRegistry, GraphRunner
from orchestration.checkpoint import Checkpoint, PostgresCheckpointer
from orchestration.human import HumanTaskService, PostgresHumanTaskStore
from orchestration.persistence import PostgresGraphPersistence


NOW = datetime(2026, 11, 3, tzinfo=timezone.utc)


def runner(pg, node, *, clock=None):
    registry = GraphRegistry()
    registry.register(GraphDefinition("content", 1, nodes=(node,)))
    return GraphRunner.for_production(registry, connection=pg.connect(), clock=clock, lease_seconds=2)


def start(instance, org, actor, **kwargs):
    return instance.run(org_id=org, actor_id=actor, graph_key="content", input_refs={},
        idempotency_key="start", trace_id="g01-test", **kwargs)


def test_graph_restart_idempotency_and_tenant_isolation(pg):
    calls = []
    node = lambda state: calls.append(state["org_id"]) or {"result_refs": {"out": "private://fixture/result"}}
    org, actor, other = (str(uuid4()) for _ in range(3))
    first = start(runner(pg, node), org, actor)
    restored = runner(pg, node)
    assert start(restored, org, actor)["id"] == first["id"]
    assert len(calls) == 1
    with pytest.raises(GraphError) as error:
        restored.replay(org_id=other, actor_id=actor, run_id=first["id"])
    assert error.value.code == "GRAPH_RUN_NOT_FOUND"
    assert start(restored, other, actor)["id"] != first["id"]
    assert len(restored.checkpointer.list(org_id=org, run_id=first["id"])) == 4


def test_cached_worker_cannot_resume_finished_run_with_new_key(pg):
    calls = []
    def node(state):
        calls.append(True)
        if len(calls) == 1:
            raise GraphInterrupt("human://fixture/review")
        return {"result_refs": {"out": "private://fixture/result"}}
    org, actor = str(uuid4()), str(uuid4())
    stale = runner(pg, node)
    waiting = start(stale, org, actor)
    fresh = runner(pg, node)
    result = fresh.resume(org_id=org, actor_id=actor, run_id=waiting["id"],
        idempotency_key="resume-a", trace_id="g01-test")
    assert result["status"] == "succeeded"
    assert start(stale,org,actor)["status"] == "succeeded"
    with pytest.raises(GraphError) as error:
        stale.resume(org_id=org, actor_id=actor, run_id=waiting["id"],
            idempotency_key="resume-b", trace_id="g01-test")
    assert error.value.code == "GRAPH_STATE_INVALID"
    assert len(calls) == 2
    assert stale.resume(org_id=org, actor_id=actor, run_id=waiting["id"],
        idempotency_key="resume-a", trace_id="g01-test")["status"] == "succeeded"


def test_graph_same_start_competition_executes_once(pg):
    calls = []
    node = lambda state: calls.append(state["run_id"])
    instances = [runner(pg, node) for _ in range(4)]
    org, actor = str(uuid4()), str(uuid4())
    barrier = Barrier(4)
    def execute(instance):
        barrier.wait(timeout=10)
        return start(instance, org, actor)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(execute, instances))
    assert len({r["id"] for r in results}) == len(calls) == 1
    restored = runner(pg, node)
    assert start(restored, org, actor)["status"] == "succeeded"
    assert len(calls) == 1


def test_graph_leases_reject_stale_owner_and_expired_renewal(pg):
    stores = [PostgresGraphPersistence(pg.connect()) for _ in range(4)]
    org, run = str(uuid4()), str(uuid4())
    barrier = Barrier(4)
    def claim(i):
        barrier.wait(timeout=10)
        return stores[i].claim_lease(org_id=org, run_id=run, worker_id=f"worker-{i}",
            now=NOW.isoformat(), expires_at=(NOW+timedelta(seconds=2)).isoformat())
    with ThreadPoolExecutor(4) as pool:
        outcomes = list(pool.map(claim, range(4)))
    assert sum(outcomes) == 1
    old = f"worker-{outcomes.index(True)}"
    future = NOW + timedelta(seconds=3)
    assert stores[0].claim_lease(org_id=org, run_id=run, worker_id="replacement",
        now=future.isoformat(), expires_at=(future+timedelta(seconds=2)).isoformat())
    assert not stores[0].release_lease(org_id=org, run_id=run, worker_id=old)
    assert not stores[0].renew_lease(org_id=org, run_id=run, worker_id=old,
        now=future.isoformat(), expires_at=(future+timedelta(seconds=2)).isoformat())


def test_human_task_concurrent_claim_and_restart_resolve(pg):
    services = [HumanTaskService(store=PostgresHumanTaskStore(pg.connect())) for _ in range(4)]
    org, run = str(uuid4()), str(uuid4())
    task = services[0].interrupt(org_id=org, run_id=run, task_type="review",
        input_refs={"qa": "private://fixture/qa"}, idempotency_key="handoff")
    assert services[1].interrupt(org_id=org, run_id=run, task_type="review",
        input_refs={"qa": "private://fixture/qa"}, idempotency_key="handoff").id == task.id
    actors = [str(uuid4()) for _ in range(4)]
    barrier = Barrier(4)
    def claim(i):
        barrier.wait(timeout=10)
        try:
            return services[i].claim(org_id=org, task_id=task.id, actor_id=actors[i])
        except GraphError as error:
            assert error.code in {"HUMAN_TASK_CONFLICT", "HUMAN_TASK_STATE_INVALID"}
    with ThreadPoolExecutor(4) as pool:
        winners = [x for x in pool.map(claim, range(4)) if x]
    assert len(winners) == 1
    restored = HumanTaskService(store=PostgresHumanTaskStore(pg.connect()))
    result = restored.resolve(org_id=org, task_id=task.id, actor_id=winners[0].assigned_to,
        result_refs={"evidence": "evidence://fixture/review"})
    assert restored.get(org_id=org, task_id=task.id).result_refs == result.result_refs
    with pytest.raises(GraphError) as error:
        restored.get(org_id=str(uuid4()), task_id=task.id)
    assert error.value.code == "HUMAN_TASK_NOT_FOUND"


def test_checkpoint_duplicate_append_rolls_back_and_connection_survives(pg):
    org, actor = str(uuid4()), str(uuid4())
    instance = runner(pg, lambda state: None)
    result = start(instance, org, actor)
    latest = instance.checkpointer.latest(org_id=org, run_id=result["id"])
    checkpointers = [PostgresCheckpointer(pg.connect(), initialize=False) for _ in range(2)]
    checkpoint = Checkpoint(result["id"], org, latest.sequence+1, latest.state, None, NOW.isoformat())
    barrier = Barrier(2)
    def save(cp):
        barrier.wait(timeout=10)
        try:
            cp.save(checkpoint)
            return True
        except Exception as exc:
            from orchestration.state import StateViolation
            import psycopg
            assert isinstance(exc, (StateViolation, psycopg.errors.UniqueViolation))
            return False
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(save, checkpointers)) == 1
    for cp in checkpointers:
        assert cp.latest(org_id=org, run_id=result["id"]).sequence == checkpoint.sequence


def test_graph_lock_timeout_rolls_back_connection(pg):
    import psycopg
    org, actor = str(uuid4()), str(uuid4())
    instance = runner(pg, lambda state: None)
    result = start(instance, org, actor)
    locker = pg.connect()
    locker.execute("SELECT 1 FROM graph_runner_runs WHERE org_id=%s AND run_id=%s FOR UPDATE",(org,result["id"]))
    contender = PostgresGraphPersistence(pg.connect(), initialize=False)
    with pytest.raises(psycopg.errors.LockNotAvailable):
        contender.update_run(result)
    locker.rollback()
    assert contender.get_run(org_id=org, run_id=result["id"])["status"] == "succeeded"


@pytest.mark.parametrize("same_key", [False,True])
def test_resume_rechecks_state_after_waiting_for_other_worker(pg,same_key):
    calls = []
    def node(state):
        calls.append(True)
        if len(calls) == 1:
            raise GraphInterrupt("human://fixture/review")
    org, actor = str(uuid4()),str(uuid4())
    waiting = start(runner(pg,node),org,actor)
    instances = [runner(pg,node) for _ in range(2)]
    barrier, finished = Barrier(2),Event()
    for index, instance in enumerate(instances):
        original = instance.persistence.claim_lease
        def claim(*, _index=index, _original=original, **kwargs):
            barrier.wait(timeout=10)
            if _index == 1:
                assert finished.wait(timeout=10)
            return _original(**kwargs)
        instance.persistence.claim_lease = claim
    def resume(index):
        try:
            return instances[index].resume(org_id=org,actor_id=actor,run_id=waiting["id"],
                idempotency_key="same-resume" if same_key else f"resume-{index}",trace_id="g01-test")
        finally:
            if index == 0:
                finished.set()
    with ThreadPoolExecutor(2) as pool:
        first,second = pool.submit(resume,0),pool.submit(resume,1)
        assert first.result(timeout=15)["status"] == "succeeded"
        if same_key:
            assert second.result(timeout=15)["status"] == "succeeded"
        else:
            with pytest.raises(GraphError) as error:
                second.result(timeout=15)
            assert error.value.code == "GRAPH_STATE_INVALID"
    assert len(calls) == 2


def test_hard_exited_graph_requires_expiry_and_explicit_recovery(pg):
    import json
    import os
    from pathlib import Path
    import subprocess
    import sys
    org, actor, identity = (str(uuid4()) for _ in range(3))
    source = """
import json,os,sys
import psycopg
from orchestration import GraphRegistry,GraphDefinition,GraphRunner
c=json.load(open(sys.argv[1],encoding='utf-8'))
connection=psycopg.connect(**c,options='-c search_path='+sys.argv[2])
registry=GraphRegistry()
def crash(state): os._exit(23)
registry.register(GraphDefinition('content',1,nodes=(crash,)))
from datetime import datetime,timezone
runner=GraphRunner.for_production(registry,connection=connection,lease_seconds=2,clock=lambda:datetime(2026,11,3,tzinfo=timezone.utc))
runner.run(org_id=sys.argv[3],actor_id=sys.argv[4],run_id=sys.argv[5],graph_key='content',input_refs={},idempotency_key='start',trace_id='g01-test')
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(str(p) for p in sys.path if p)
    # Migrate before launching the child; Worker startup does not race DDL.
    restored = runner(pg,lambda state: {"result_refs":{"out":"private://fixture/restored"}},clock=lambda:NOW)
    child = subprocess.run([sys.executable,"-c",source,pg.config_path,pg.schema,org,actor,identity],
        cwd=Path(__file__).resolve().parents[2],env=env,capture_output=True,text=True,timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    assert child.returncode == 23,child.stderr
    assert restored.persistence.get_run(org_id=org,run_id=identity)["status"] == "running"
    with pytest.raises(GraphError) as error:
        restored.recover(org_id=org,actor_id=actor,run_id=identity)
    assert error.value.code == "LEASE_CONFLICT"
    restored._clock = lambda: NOW+timedelta(seconds=3)
    with pytest.raises(GraphError) as error:
        restored.resume(org_id=org,actor_id=actor,run_id=identity,idempotency_key="resume",trace_id="g01-test")
    assert error.value.code == "GRAPH_RECOVERY_REQUIRED"
    assert restored.recover(org_id=org,actor_id=actor,run_id=identity)["status"] == "paused"
    result = restored.resume(org_id=org,actor_id=actor,run_id=identity,idempotency_key="resume",trace_id="g01-test")
    assert result["status"] == "succeeded"
    assert [a.status for a in restored.attempts[identity]] == ["failed","succeeded"]
