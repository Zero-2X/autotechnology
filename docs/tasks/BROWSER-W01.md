# BROWSER-W01：Agent 输入输出契约

状态：done。

## 审计结论

- `modules/agent/AgentRegistry` 已按租户和 Agent 版本登记输入、输出 schema 引用，并在入口校验输入。
- Registry 当前只浅复制 schema 映射；调用方可以在注册后修改 schema 内容，导致历史 AgentDefinition 的契约含义漂移。
- Planner、Research、Rights Provenance、Transform、QA Agent 在 Registry 初始化后通过公开 `schemas` 映射的 `setdefault()` 注入 schema；快照化后需要迁移到显式注册方法。
- `AgentRunner` 对输出直接读取公开 schema 字典并调用 `jsonschema.validate`，没有复用 Registry 的输出校验边界，也未启用格式校验。
- `infra.foundation.agent_output.AgentOutputRegistry` 已覆盖通用 Agent 输出 schema 的版本迁移；本任务只补强 `modules/agent` 的输入/输出 schema 绑定，不重复实现迁移注册表。
- `agent-definition.schema.json` 已有固定 `$id`；本任务保留该契约，新增 v2 文件承载完整 Definition 和 schema hash。

## 目标

让每个 AgentDefinition 固定引用注册时的输入、输出 schema 内容，并让 AgentRunner 统一通过 AgentRegistry 验证模型输入和输出。schema hash 随 Definition 暴露，使调用方可将 Definition 版本与准确契约内容绑定。

## 实现规格

1. `AgentRegistry` 初始化和 `register_schema()` 都深复制 schema，按 JSON Schema Draft 2020-12 编译离线 validator，并计算规范化 JSON 的 SHA-256；同一 ref + 同一 hash 可幂等复用，同一 ref 的内容变更必须拒绝。格式校验启用 `FormatChecker`。schema 不可解析、引用不可离线解析或不是有效 JSON Schema 时，Agent 不得启动。
2. `AgentDefinition` 增加 `input_schema_hash` 与 `output_schema_hash`，在 `as_contract()` 和 `agent-definition-v2.schema.json` 中作为必填 64 位小写 SHA-256 字段；保留既有 v1 schema。Agent key、租户及递增版本行为保持不变。
3. Registry 的 `schemas` 读取返回深复制视图；校验只使用已登记并编译的快照。`validate_input` 和 `validate_output` 对 schema ref/hash 不匹配 fail closed，并返回与调用方隔离的 payload 副本。五个领域 Agent 通过 `register_schema()` 装载自身 schema。
4. `AgentRunner` 的输出统一调用 `AgentRegistry.validate_output`，只把验证后的副本写入 AgentRun 和输出 hash；输入仍由 Registry 校验。对外错误维持稳定错误码，不包含模型 payload 或 schema 内容。
5. 更新 JSON Schema 生成器对 AgentDefinition v2 的字段映射，并补充对 schema 外部修改、格式错误、输出拒绝、hash 固定和 payload 副本隔离的测试。

## 边界

- 只改 AgentDefinition 的输入/输出契约注册和运行时验证；不引入数据库持久化、队列或生产 checkpoint（后续 W02）。
- 不改通用 `AgentOutputRegistry`、模型供应商、prompt、工具权限策略或现有审核状态。
- 不改账号管理、发布、平台 API 或浏览器发布流程。

## Given–When–Then

1. 给定注册表和一组有效 schema，创建 AgentDefinition → 返回值包含输入/输出 schema 引用及固定 hash，Definition 版本仍按租户递增。
2. 给定 Registry 已初始化 → 修改调用方原始 schema 或修改 `registry.schemas` 返回值 → 输入/输出验证结果和已登记 hash 不变化。
3. 给定 schema 使用 `uuid` 等格式约束 → 提交格式错误的输入或模型输出 → AgentRunner 在产生成功 AgentRun 前以相应 schema 错误码拒绝。
4. 给定符合输出 schema 的模型输出 → AgentRunner 完成运行 → 保存值和 hash 来自验证后的隔离副本；调用方后续修改原始对象不会改变 AgentRun。
5. 给定未知 schema、无效 schema、未登记/篡改的 schema hash 或无法离线解析的 `$ref` → 注册或校验 → fail closed，错误中不回显 payload/schema 内容。

## 验证

- 运行 `tests/unit/agent/test_registry.py`、`tests/unit/agent/test_runner.py` 及 Agent 核心集成测试。
- 运行 AgentDefinition JSON Schema 合同校验、Python 编译、任务卡精度检查、registry 引用检查和 `git diff --check`。
- 确认没有发布 API 或平台账号操作发生。

证据：`docs/evidence/browser-w01.md`。
