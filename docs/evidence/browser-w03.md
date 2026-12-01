# BROWSER-W03 本地验收记录

日期：2026-11-03

## 完成范围

- 新增 `HumanTaskStore` 的内存、SQLite 和 PostgreSQL DB-API adapter。SQLite/PG schema 初始化包含 migration version 1；任务按 tenant 与幂等键隔离。
- HumanTask 状态采用 `waiting -> claimed -> resolved`。Claim/resolve 通过条件更新处理并发冲突，拒绝过期任务、非领取人操作、敏感字段和非引用值。
- QA 输出 `qa_passed=None` 进入证据补充任务；`False` 进入人工复核任务。GraphInterrupt 使用 `human://task/{id}` 引用。
- task result 经 HumanTaskService 与 GraphRunner authorizer 绑定 tenant、run、领取人及 result refs。GraphRunner 恢复时将 `evidence://` 引用合入 bounded `evidence_refs`，QA 节点再次运行；仍未通过则失败关闭。
- 不新增平台 API、发布动作或自动审批。当前没有接入生产 HTTP API、人工任务 UI 或生产 GraphRunner composition。

## 验证

- `python -m pytest tests/unit/orchestration tests/integration/test_graph_persistence.py tests/integration/test_human_handoff.py -q`：33 passed。
- `python -m compileall -q orchestration tests/unit/orchestration tests/integration/test_graph_persistence.py tests/integration/test_human_handoff.py`：通过。
- `python scripts/check_json_schemas.py`：`schema_errors=0`。
- `python scripts/check_task_card_precision.py --strict --task BROWSER-W03 --registry docs/task-registry-browser.yaml`：`precise=1 gaps=0`。
- `python scripts/check_task_card_registry_refs.py`：`checked=157 errors=0`。
- `git diff --check`：无空白错误；Git 对工作区现有文件打印 LF/CRLF 转换提示。

## 验收边界

PostgreSQL adapter 由 fake DB-API 验证 migration、参数化 SQL 和条件更新契约；没有真实 PostgreSQL 服务或多 worker 环境。`HumanTaskService.audit` 仍为进程内列表，生产使用需接入现有审计服务。测试没有使用平台 API、真实账号或发布流程。
