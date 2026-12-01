# BROWSER-W03：证据补充与人工接管分支

状态：done（本地 SQLite 重启闭环、QA fail-closed 和 PostgreSQL DB-API adapter 契约已验收；生产/API/UI 部署验收留待接入环境）。

## 实施前审计结论

- `orchestration/human.py` 的 `HumanTaskService` 只使用进程内 dict；重启丢失任务、领取人和 result refs。`interrupt()` 没有幂等键，重复执行可能创建重复任务。
- `claim()` / `resolve()` 没有存储层条件更新；多 worker 可能同时领取。`expires_at` 只存不检查。
- `require_human()` 只抛 `GraphInterrupt`；GraphRunner 能将其变为 waiting，但没有从 task service 读取已解决结果并恢复 run 的入口。
- `route_quality()` 将 `qa_passed=None` 分到 `needs_evidence`、`False` 分到 `human_review`、`True` 分到 `approved`，但仓库中没有业务节点实际调用它。Topic Grounding 和 QA 已有独立来源/证据校验，本任务只接入引用，不绕过校验。

## 目标

缺证据或需要人工复核时创建可恢复、租户隔离、幂等的 HumanTask；人工提交引用结果后，只有显式的 resolve 和 resume 操作才能继续 GraphRun。任务与 checkpoint 只保留不透明引用，不保存正文或凭证。

## 实现规格

1. 定义 HumanTaskStore port，提供内存、SQLite、PostgreSQL DB-API adapter；数据库初始化有版本记录，task 与 `(org_id, idempotency_key)` 唯一约束，所有读写带 tenant 条件。
2. 固定状态机 `waiting -> claimed -> resolved`；claim/resolve 使用条件状态更新，过期任务不可领取/解决。相同幂等键和 request hash 返回同一任务，不同 hash 拒绝。
3. 增加质量分流接入：已通过返回继续；缺证据创建 evidence task；需要复核创建 review task 并抛 `GraphInterrupt`；任务解决后从持久层返回 result refs 供图节点重新校验。人工结果不得直接改成 QA/rights 已通过。
4. 增加 `resume_run` 显式桥接：校验 task 属于传入 tenant/run、状态已 resolved、操作者约束符合领取人，再将人工 result refs 交给 `GraphRunner.resume()` 的幂等决策输入；不创建平台发送动作。
5. 不在 task、checkpoint 或审计 payload 中保存完整正文、prompt、PII、媒体二进制或凭证；调用方必须传入经验证的 evidence/artifact/private refs。

## 边界

- 不改变 Topic Brief、Grounding、QA 或 Rights Provenance 的接受规则；任务结果仍要经过这些既有校验。
- 不接真实账号、发布 API、客服发送或自动审批；本任务只提供图执行的人工补证据/复核基础设施。
- PostgreSQL fake DB-API 测试不等同于真实生产数据库或多 worker 部署验收。
- 本任务没有新增 HTTP API、人工任务 UI 或生产 GraphRunner composition；接入方需同时注入 `HumanTaskService` 到 content graph、并把 `authorize_resume` 配给 `GraphRunner`。

## 实现记录

- `HumanTaskStore` 现有内存、SQLite、PostgreSQL DB-API 实现。任务表按 tenant + idempotency key 唯一化，schema migration ledger 记录 v1；claim/resolve 用条件状态更新并检查过期时间。
- `HumanTaskService.quality_handoff()` 将 `qa_passed=None` 路由到 evidence task、`False` 路由到 review task，使用 `human://task/{id}` 进入 GraphInterrupt。请求和结果只能存不透明引用。
- Content graph 的 QA 节点可以注入 HumanTaskService。task resolved 后，`GraphRunner` 通过配置的 authorizer 校验 tenant/run/领取人/result refs；resume 后 quality port 重新运行。复核仍失败则 run fail closed，不会因人工 task 已解决而自动变为通过。
- `GraphRunner.resume()` 把人工 `evidence://` result refs 合并进有界 State 的 `evidence_refs`，其余引用进入 `result_refs`。持久化的是引用，不含正文。
- HumanTaskService 的 `audit` 列表目前仍为进程内记录，未进入 append-only 审计库；任务状态和领取/结果本身已持久化。生产使用前需接入现有审计服务。

## Given–When–Then

1. 给定相同 tenant/run/type/input refs 和同一 idempotency key → 任务服务重启后重复创建 → 返回同一 HumanTask；相同 key 不同 refs → 明确拒绝；不同 tenant 不得读取该任务。
2. 给定一条 waiting task → 两个 worker 同时 claim → 只有一个成功；过期任务 claim/resolve → 明确拒绝；不允许状态倒退。
3. 给定质量 gate 缺失证据或需要人工复核 → 运行图 → 创建相应 task 并进入 waiting，checkpoint 只含 `human://` 引用和 bounded state。
4. 给定 task 已由领取人解决并写入 evidence/artifact refs → 显式 `resume_run` → GraphRunner 使用该 decision 恢复；task 未解决、跨 tenant/run 或其他 actor → 不执行恢复。
5. 给定 task result refs 只是人工提交值 → resume 后仍运行原 QA/rights 检查；无论 task 类型都不得直接将审批状态设为通过。
6. PostgreSQL 构造和 SQLite 重启恢复分别可通过 adapter 测试；默认内存 adapter 仍可用于单元测试。

## 验证

- HumanTask 单元测试覆盖状态机、幂等、tenant 隔离、过期、领取人约束、QA 分流和敏感字段拒绝。
- SQLite 集成测试覆盖服务重启、GraphInterrupt -> resolve -> resume 闭环与跨 tenant/run 拒绝。
- PostgreSQL fake DB-API 测试覆盖迁移版本、SQL 参数化、条件状态更新与冲突拒绝；报告真实 PostgreSQL 验收限制。
- W03 + orchestration 专项 33 项测试通过；Python compileall、schema、任务卡精度与 registry 引用检查通过；`git diff --check` 无空白错误（Git 输出仅有工作区 LF/CRLF 提示）。
- 确认测试无平台 API、账号和发布副作用。
