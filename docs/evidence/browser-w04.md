# BROWSER-W04 本地验收记录

日期：2026-11-03

## 审计结论

- 五个领域 Agent（Planner、Research、Rights Provenance、Transform、QA）使用 `AgentRunner`，请求对象已有 `cost_limit_cents` 与 `timeout_ms`，但 Runner 原来没有强制检查这些字段或验证 Provider 返回计量。
- `ModelGateway`/`BudgetService` 现有功能未接入以上领域 Agent；BudgetService 的状态在进程内。因此本任务只补强每次 AgentRun 的执行上限和重试，不声称实现组织级跨进程预算。

## 完成范围

- 模型调用前校验请求成本预算、超时类型和定义上限，以及可选请求 tenant；校验失败不会触发模型调用。
- AgentRunner 支持 1–3 次的明确尝试上限，默认 1 次；仅 `MODEL_TIMEOUT`、`PROVIDER_UNAVAILABLE` 和对应 Python 超时/连接异常可重试。schema、成本、延迟、租户和业务错误不重试；退避最多 1 秒。
- 多次尝试时，每次请求的成本包络根据剩余预算和剩余尝试数计算。未知失败成本按该次分配额扣减；Provider 报告的实际成本与延迟在返回后校验，超限立即失败并保留报告值。
- `AgentAttempt`、`AgentRun` 和不含 prompt/输入/输出的 Runner events 暴露尝试数、预算包络、已报告成本/延迟和安全错误码。五个领域 Agent 在成功返回路径通过 AgentRunLedger 逐次保存计量及失败尝试元数据，不保存正文。
- 未改变 W01 schema pin、QA/rights 审核规则及浏览器发布实现。

## 验证

- `python -m pytest tests/unit/agent tests/unit/model_gateway tests/unit/orchestration tests/integration/test_agent_core_005b_research.py tests/integration/test_agent_core_005c_rights_provenance.py tests/integration/test_agent_core_005d_transform.py tests/integration/test_agent_core_005e_qa.py tests/integration/test_graph_persistence.py tests/integration/test_human_handoff.py -q`：94 passed。
- `python -m compileall -q modules/agent tests/unit/agent`：通过。
- `python scripts/check_json_schemas.py`：`schema_errors=0`。
- `python scripts/check_task_card_precision.py --strict --task BROWSER-W04 --registry docs/task-registry-browser.yaml`：`precise=1 gaps=0`。
- `python scripts/check_task_card_registry_refs.py`：`checked=157 errors=0`。
- `git diff --check`：无 whitespace error；Git 输出工作区文件 LF/CRLF 转换提示。

## 验收边界

- `AgentRunner.events` 与 `AgentRunLedger` 仍是进程内数据；Runner 内存可查询失败尝试，但没有跨进程持久成本账本。组织日/月 BudgetService 未接入领域 Agent 或 GraphRun。
- 同步 ModelPort 的硬墙钟 timeout 仍由真实 Provider 实现；Runner 验证请求超时上限和 Provider 返回的 latency。
- 如果外部 Provider 不遵守请求成本包络并实际超额收费，Runner 只能在响应后失败关闭和记录，无法追回费用。真实 Provider、真实 PostgreSQL、多 worker 和生产配置均未验收。
- 测试仅使用隔离 fake/local adapter，没有平台账号、平台 API 或发布副作用。
