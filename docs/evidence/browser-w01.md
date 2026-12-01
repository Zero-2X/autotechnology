# BROWSER-W01 验收证据：Agent 输入输出契约

日期：2026-11-03

## 变更

- `AgentRegistry` 按 Draft 2020-12 编译深复制 schema，启用格式校验和本地 `$ref` 解析；同一 schema ref 内容不可变，并生成规范 JSON 的 SHA-256。
- `AgentDefinition` 暴露输入、输出 schema hash；新增 `agent-definition-v2.schema.json` 与生成器映射，既有 v1 schema 保持不变。
- `AgentRunner` 使用 Registry 验证输入和输出，并仅保存已校验输出的隔离副本。
- Planner、Research、Rights Provenance、Transform、QA 五个领域 Agent 改用 `register_schema()` 登记不可变 schema。

## 验证

- `python -m pytest tests/unit/agent tests/integration/test_agent_core_005b_research.py tests/integration/test_agent_core_005c_rights_provenance.py tests/integration/test_agent_core_005d_transform.py tests/integration/test_agent_core_005e_qa.py`：39 passed。
- `python -m compileall -q modules/agent`：通过。
- `python scripts/check_task_card_precision.py --strict --task BROWSER-W01 --registry docs/task-registry-browser.yaml`：`scoped=1 precise=1 gaps=0`。
- Browser task registry 引用检查：`browser_registry_refs=1 errors=0`。
- `git diff --check`：退出码 0；Git 对工作区已有改动提示 LF/CRLF 转换提醒。

## 边界与后续

- 测试使用 fake provider；未访问外部模型、平台账号或发布接口。
- `AgentRegistry` 目前仍为进程内注册表。本任务没有引入 AgentDefinition 数据库持久化；恢复后的运行契约持久化随 W02 检查点工作单独评估。
