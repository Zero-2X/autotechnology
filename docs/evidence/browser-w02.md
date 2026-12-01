# BROWSER-W02 本地验收记录

日期：2026-11-03

## 完成范围

- `GraphPersistence` 提供内存、SQLite 和 PostgreSQL DB-API 实现。数据库适配器维护 schema migration version 1；GraphRun 和首个 GraphAttempt 在同一事务写入。
- GraphRun 投影、start/resume 幂等记录、attempt/node 历史和有时限 worker lease 跨 GraphRunner 实例恢复。SQLite 集成测试覆盖成功、waiting、failed、进程中断、tenant 隔离、输入 hash 冲突、过期 lease 恢复和敏感输出拒绝。
- 运行中的 GraphRun 只有在 lease 过期且显式调用 `recover()` 转入 paused 后才能恢复执行；执行过程不会从 checkpoint 重放审计 outbox。
- 生产构造要求 `PostgresGraphPersistence` 与 `PostgresCheckpointer`。默认内存构造保留给单元测试。

## 验证

- `python -m pytest tests/unit/orchestration tests/integration/test_graph_persistence.py -q`：26 passed。
- `python -m compileall -q orchestration tests/unit/orchestration tests/integration/test_graph_persistence.py`：通过。
- `python scripts/check_json_schemas.py`：`schema_errors=0`。检查器现将 `oneOf`/`anyOf`/`allOf` 联合 schema 的闭合属性约束应用在各分支，而非错误要求联合根对象包含普通对象字段。
- `python scripts/check_task_card_precision.py --strict --task BROWSER-W02 --registry docs/task-registry-browser.yaml`：`precise=1 gaps=0`。
- `python scripts/check_task_card_registry_refs.py`：`checked=157 errors=0`。
- `git diff --check`：无空白错误；Git 对工作区若干既有文件打印 LF/CRLF 转换提示。

## 验收边界

PostgreSQL 由 fake DB-API connection 验证 SQL、migration ledger、唯一约束调用、事务回滚与恢复查询；本机没有真实 PostgreSQL 服务，因此不作为生产部署验收。测试没有使用平台 API、真实账号或发布流程。
