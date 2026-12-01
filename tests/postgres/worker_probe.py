"""Synthetic subprocess worker used only by explicit PostgreSQL acceptance."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config",required=True)
    parser.add_argument("--schema",required=True)
    parser.add_argument("--org",required=True)
    parser.add_argument("--worker",required=True)
    parser.add_argument("--workers",type=int,default=4)
    args = parser.parse_args()
    if not args.schema.startswith("g01_test_") or not args.schema.removeprefix("g01_test_").isalnum():
        parser.error("test schema required")
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    import psycopg
    from apps.worker.main import create_worker_runtime
    from apps.worker.runtime import WorkerSettings
    from infra.foundation.task_claim import TaskClaimStore
    from infra.foundation.task_failure import TaskFailureStore
    from infra.foundation.task_failure_facade import TaskFailureFacade
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if config.get("host") not in {"127.0.0.1","::1"}:
        parser.error("loopback required")
    with psycopg.connect(**config,options=f"-c search_path={args.schema} -c lock_timeout=1500 -c statement_timeout=10000") as conn:
        conn.execute("INSERT INTO test_worker_barrier(worker_id) VALUES(%s)",(args.worker,))
        conn.commit()
        deadline = time.monotonic()+20
        while True:
            registered = conn.execute("SELECT count(*) FROM test_worker_barrier").fetchone()[0]
            conn.commit()
            if registered == args.workers:
                break
            if time.monotonic()>deadline:
                raise TimeoutError("subprocess barrier timed out")
            time.sleep(0.02)

        def handler(job, context):
            context.checkpoint()
            conn.execute("INSERT INTO test_worker_effects(job_id,worker_id) VALUES(%s,%s)",(job.id,args.worker))
            conn.commit()

        runtime = create_worker_runtime(settings=WorkerSettings(worker_id=args.worker,org_id=args.org,batch_size=1),
            claim_store=TaskClaimStore(conn,dialect="postgresql"),
            failure_facade=TaskFailureFacade(TaskFailureStore(conn,dialect="postgresql")),
            handlers={"fixture":handler})
        completed = 0
        for _ in range(50):
            tick = runtime.run_once()
            assert not tick.failed_jobs
            completed += tick.completed_jobs
            if tick.claimed_jobs == 0:
                break
        print(json.dumps({"worker":args.worker,"completed":completed}),flush=True)


if __name__ == "__main__":
    main()
