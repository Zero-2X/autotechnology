# BROWSER-W04：任务成本及重试预算

状态：done（本地 Agent 执行边界、受限重试与计量回归通过；跨进程组织预算和真实 Provider 验收待接入生产环境）。

## 实施前审计结论

- `AgentDefinition` 已固定单 Agent 的 `cost_limit_cents` 和 `timeout_ms`，五个领域 Agent 也将这两个值放进模型请求；但 `AgentRunner` 既不核对请求是否超出定义，也不核对 Provider 返回的成本和延迟。
- `AgentRunner` 当前只调用一次模型。重试策略没有统一边界；底层 `ModelGateway` 的 `max_retries` 可由调用方传入任意大值，但该网关当前并未接入五个领域 Agent。
- `BudgetService` 现有组织/任务日月预算是进程内实现，尚未与图运行、领域 Agent 或持久化账本连接，不能作为跨进程、跨 worker 的生产总账。
- 同步 `ModelPort` 的实际墙钟超时由 Provider 自身执行；Runner 只能检查请求超时上限和 Provider 报告的延迟，不能安全中断任意阻塞 Provider。

## 目标

在五个领域 Agent 共用的 `AgentRunner` 边界，执行 AgentDefinition 的单次任务成本上限和超时上限；提供默认关闭、上限固定的瞬态故障重试预算；以脱敏事件和每次尝试记录实际调用指标。

## 实现规格

1. 调用模型前，校验请求预算和超时均为合法整数且不超过 AgentDefinition 上限；请求带 tenant 时必须与 run tenant 一致。不合规时 fail closed，不调用 Provider。
2. Runner 的重试次数由构造时的明确策略设置，`max_attempts` 只允许 1–3，默认 1。仅对 `MODEL_TIMEOUT`、`PROVIDER_UNAVAILABLE` 重试；schema、成本、延迟、租户、权限和业务错误不得重试。按剩余总预算分配每次请求的成本上限；故障没有可信成本回执时，保守消耗本次分配额。Runner 限制发出的请求包络，不可阻止不遵守包络的外部 Provider 实际超额计费，遇此情况失败关闭并如实记账。
3. Provider 实际成本和报告延迟必须是非负整数，成本不得超过本次分配额，延迟不得超过请求超时。超限时记录失败并阻止输出进入成功/审核状态；同步墙钟超时执行责任留给 Provider。
4. 每次尝试只记录序号、预算分配、成本、延迟、状态和安全错误码；不得在事件中加入 prompt、请求正文、原始输出或凭据。AgentRun 对外摘要显示总尝试数、报告成本和总报告延迟。
5. 保持 W01 schema pin、现有 QA/rights gate 与 browser publishing 流程不变；不添加组织级持久化成本总账。本地 `BudgetService`、跨进程账本和生产 Provider 接线继续列为后续工作。

## Given–When–Then

1. 给定请求预算或超时高于 AgentDefinition 上限、类型错误或 tenant 不同 → 执行 Agent → Provider 调用次数为 0，产生明确安全错误。
2. 给定 `max_attempts=1` → 遇到瞬态故障 → 不重试；给定有效策略 2–3 次 → 只在指定瞬态错误后继续，每次请求预算受剩余额约束，失败无可信回执时保守扣减。Provider 返回实际计费超过请求上限时立即失败，该超额属于 Provider/计费合同违约，不声称 Runner 可以追回费用。
3. 给定 schema/权限/成本/延迟错误 → 执行 Agent → 不重试且不返回成功输出。
4. 给定 Provider 返回负数/错误类型/超限成本或延迟 → 执行 Agent → 记录有限指标并失败关闭；合法成本和延迟则进入成功摘要。
5. 给定任意调用轨迹 → 检查 Runner 事件 → 仅见调用元数据、hash、计量和安全错误码，不见输入、输出、prompt 或凭据。
6. 五个领域 Agent 通过同一 Runner 执行，并保持其既有 schema 校验和后置业务 gate。

## 验证

- AgentRunner 单元测试覆盖预算/超时/tenant 校验、有限重试、错误分类、计量与脱敏事件。
- 五个领域 Agent 及既有 Agent 契约专项回归通过。
- 真实模型 Provider 的硬超时、跨进程日/月预算、持久化成本账本及真实 PostgreSQL 部署均不在本地验收范围。

## 实现记录

- `AgentRunner` 在模型调用前核验单 Agent 预算、超时和请求 tenant；超出定义上限或请求格式非法时不调用 Provider。
- `max_attempts` 支持显式 1–3 次配置，默认 1 次；只有 timeout/provider unavailable 继续重试，使用有上限的退避。预算按剩余额和剩余次数分配；无可信成本回执的瞬态失败保守扣减本次额度。
- 每次尝试保存安全错误码、成本/延迟回执和分配/扣减额；AgentRun 对外摘要不暴露正文。五个领域 Agent 的账本逐次保存成功运行中的尝试计量，不记录 prompt 或输出正文。
- 响应成本与延迟校验失败、schema/business 校验失败时不会返回成功结果。超过请求上限的 Provider 实际收费只能检测并报告，无法由 Runner 撤销。
- W04 专项及 W01–W03 邻接回归 94 项通过；编译、schema、任务卡精度、registry 引用检查通过。证据见 `docs/evidence/browser-w04.md`。

## 验收边界

当前 `AgentRunLedger` 和 `AgentRunner.events` 都是进程内实现；失败任务的尝试可在 Runner 实例内查询，但尚无跨进程持久化成本账本。组织/任务日月 `BudgetService` 仍未接入领域 Agent/GraphRun。真实 Provider 的硬墙钟超时必须由其 ModelPort 实现；本地只验证其请求上限和返回延迟。未接入真实模型或 PostgreSQL，也没有改变浏览器发布流程。
