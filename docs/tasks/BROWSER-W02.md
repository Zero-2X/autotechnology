# BROWSER-W02：生产持久化检查点

状态：done（SQLite 重启恢复和 PostgreSQL DB-API 契约已本地验收；真实 PostgreSQL 部署验收留待提供数据库环境）。

## 实施前审计结论

- `orchestration/checkpoint.py` 已有追加式 `SQLiteCheckpointer` 和 `PostgresCheckpointer`；两者保存经过 `validate_state()` 的 bounded state。Postgres 实现通过注入 DB-API connection，当前没有生产连接配置。
- `GraphRunner` 默认使用 `InMemoryCheckpointer`。即便注入持久化 checkpointer，`runs`、`attempts`、`nodes`、`commands`、`resume_commands`、`_leases`、`audit` 和 `outbox` 仍是进程内字典/列表。
- 新 GraphRunner 实例无法从 checkpoint 恢复 GraphRun 元数据；重启后无法按 tenant + idempotency key 查回原 run，也无法安全恢复 resume 命令和 worker lease。
- PostgreSQL 检查目前使用 fake DB-API connection；没有真实 PostgreSQL 服务可供集成验收。现有发布流程不依赖此 GraphRunner。

## 目标

让同一个 tenant 的 GraphRun 在进程重启后可恢复其状态与幂等边界。开发继续支持 SQLite；生产路径显式注入 PostgreSQL 持久化组件，未配置时不得声称具备生产恢复能力。Checkpoint 仍只保存引用和运行上下文。

## 实现规格

1. 定义 runner persistence port，持久化 GraphRun 当前投影、追加式 GraphAttempt/NodeExecution、启动与恢复命令幂等记录、worker lease；现有 Checkpointer 接口或新 adapter 必须与该 port 使用同一 tenant/run 身份。
2. 实现 SQLite 开发适配器和 PostgreSQL 生产适配器，提供版本化有序迁移/初始化、唯一约束及事务边界。GraphRun 与初始 attempt 原子创建。相同 tenant + idempotency key + request hash 返回已有结果；hash 不同拒绝。不同 tenant 不得命中或读取同一记录。
3. `GraphRunner` 使用注入的持久化 port 读写生命周期状态，并能在新实例中恢复 waiting/paused/failed run 的最新有效 checkpoint、GraphRun 与 attempt 序号；running run 在过期 lease 和显式恢复步骤完成前不得自动重放节点。
4. 单次节点输出仍只写入 `validate_state()` 允许的 bounded refs/state；checkpoint 不保存正文、prompt、PII、媒体二进制或凭证。Checkpoint 不是审计真源，审计 Outbox 不得因恢复重放。
5. 默认 `InMemoryCheckpointer`/内存 runner 继续用于单元测试；生产构造路径必须显式要求 PostgreSQL 持久化依赖，避免静默退化到内存。

## 边界

- 只覆盖 orchestration 的 GraphRun/Checkpoint 恢复，不改现有业务库、发布账号或浏览器发布流程。
- 不自动重放未知外部副作用。恢复节点依赖 Application Use Case 的幂等保护；本任务不连接平台 API。
- 未提供真实 PostgreSQL 服务时，DB-API fake 测试只能证明 SQL/事务契约，不能作为生产部署验收。

## 实现记录

- 新增 `GraphPersistence` port、内存适配器、SQLite 适配器及 PostgreSQL DB-API 适配器。数据库 schema 使用版本 1 migration ledger；run 与初始 attempt 在同一数据库事务创建，幂等键和租户键由唯一约束保护。
- `GraphRunner` 重启时从持久层重建 run、attempt 和 node 历史；waiting/failed/paused 可从 checkpoint 继续。running run 要先过期 lease，再显式 `recover()` 为 paused；节点执行期间的 worker lease 会在正常/异常退出时释放，进程硬退出时保留到过期。
- resume 命令保留请求 hash 与完成结果；重复完成请求返回原结果，冲突 hash 拒绝。Checkpoint 继续经过 `validate_state()`，审计 outbox 不从 checkpoint 重建或重放。
- PostgreSQL 构造必须显式提供 `PostgresGraphPersistence` 和 `PostgresCheckpointer`；`for_production()` 将同一 DB-API connection 交给两者。现有发布仍走浏览器流程。

## Given–When–Then

1. 给定 SQLite 持久化 runner 成功创建并完成 GraphRun → 新建 GraphRunner 但复用同一数据库 → 相同 start key/hash 返回原 run，节点调用数不增加，checkpoint 和 run status 可读取。
2. 给定 GraphRun 在人工 interrupt、pause 或确定失败后已有 checkpoint → 关闭并重建 runner → 依 tenant/run 恢复状态，再用新 resume key 继续；attempt 序号递增且之前的 checkpoint/attempt/node 记录保留。
3. 给定同一 tenant 的幂等 key 已被不同输入 hash 使用 → 重启后再次提交 → 拒绝并保持原 run 不变；另一 tenant 使用同一 key → 不读取前一 tenant 的 run。
4. 给定运行有有效 worker lease → 第二个 worker 领取 → 冲突；lease 过期并执行显式恢复后才允许恢复 paused/failed run；未经恢复的 running checkpoint 不自动执行节点。
5. 给定 State 含未允许字段、敏感值或完整正文 → checkpoint save/restore → fail closed，数据库与返回值中只存在引用和运行上下文。
6. 给定生产构造未提供 PostgreSQL persistence → 创建 production runner → 明确失败；单元测试仍可显式使用 InMemory/SQLite adapter。

## 验证

- SQLite restart 集成测试覆盖 start/resume 幂等、waiting/failed 状态恢复、attempt/node 历史、tenant 隔离、输入 hash 冲突、expired lease 恢复和拒绝正文 checkpoint。
- PostgreSQL fake DB-API 测试覆盖 migration ledger、事务回滚、append-only、唯一幂等键和恢复查询；真实 PostgreSQL 环境未提供。
- W02 专项 26 项 orchestration 单元/集成测试通过；Python compileall 通过；schema、任务卡精度和 registry 引用检查通过；`git diff --check` 无空白错误（Git 输出仅有工作区现有 LF/CRLF 提示）。
- 确认测试没有调用平台 API、真实账号或发布流程。
