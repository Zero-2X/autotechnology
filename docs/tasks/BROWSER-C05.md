# BROWSER-C05 — 事实底稿与证据定位

状态：done。Owner：team/topic、team/content-studio、team/web-console。依赖：BROWSER-C01、C03、C04；复用现有 TopicBrief、Knowledge Claim/Evidence 与 C01 来源库。

## 现状与目标

现有 TopicBrief 已记录受众、问题、Claim 和 evidence plan，但 `evidence_refs` 只是自由文本；只要列表非空，`e:1` 这样的占位字符串也能满足锁定检查。已有 KnowledgeService 能建立版本化 Claim/Evidence，却默认连接到独立的内存 Provenance 数据库；`create_evidence` 不会把 quote 与来源材料逐字比对。C01 则已持久化不可变 SourceSnapshot、经 hash 校验的实际摘录和当前用途权利版本。

C05 把这些实现接成一条可审计链：入围机会 → TopicBrief 核心 Claim → Knowledge Claim → 实际来源快照 → 精确 quote/locator → 当前用途权利版本。事实与引用由人手工填写和复核；系统只负责校验引用确实存在、关联完整、状态可用和用途授权覆盖目标市场/语言。

## 范围与边界

- 增加 TopicBrief 列表和详情读取，供来源工作台查看入围机会、草稿及已有事实底稿。
- 允许编辑从 shortlisted opportunity 建立 TopicBrief；创建时每项 `evidence_refs` 必须为空，禁止在 API 中伪造已有证据引用。
- 增加 C05 人工核证命令：按 brief 的核心 Claim 建立/复用 Knowledge Claim；每条 Evidence 必须指向一个同租户 C01 SourceSnapshot，quote 必须逐字出现在该不可变摘录中；服务端根据 quote 的出现序号生成字符区间 locator，不接受客户端自报位置。
- 每个核心 Claim 至少关联一条 Evidence；每个 required evidence plan 至少有一条对应 Evidence。Evidence 只能映射到 Claim 声明过的 plan key。
- Evidence 要求 SourceSnapshot 当前状态为 `usable`、实际材料 hash 正确、当前 rights version 已核验且覆盖该 brief 的每个 locale/market 与 `derivative` text scope。视频用途复核留给后续媒体阶段；C05 不生成视频或内容。
- C05 核证命令只由 `approval:review` 身份执行；成功后写入 Knowledge Evidence/Claim 状态，并将 Claim ID、Evidence ID、来源快照 ID/hash、rights version ID、quote hash 和 locator 的固定快照关联到草稿。事实记录保存在 C01 `source-library.sqlite3`，不复制来源正文或授权条款到 TopicBrief。
- TopicBrief 锁定与批准时，在持有 C01 来源库写锁期间重新校验 Claim/Evidence 状态、精确 quote/locator、来源快照和当前权利范围；任何撤销、投诉暂停、过期、快照不可用、引用错位或状态不匹配都阻断状态转换。
- 草稿核证可用新幂等命令替换；旧 Claim/Evidence 不删除，留在 Knowledge 审计历史。锁定/批准后仍按现有不可变版本规则处理。
- 通过 supersede 建立的 C05 后继版本保持 draft，必须重新核证来源和用途后再由另一审核者批准；不继承旧版本的 lock 状态或 Evidence 引用。
- 新增来源工作台“事实底稿”区域：从 shortlisted opportunity 创建简报，逐条编辑 Claim，选 C01 可用快照、选取原文 quote、显示生成的 locator，预览 Claim-Evidence 对应关系；审核者可核证、锁定或批准。桌面和 390px 均可操作。
- 知识内容、Claim 和 quote 均由操作者提交；不调用模型/Agent，不自动翻译、改写或生成事实，不访问外网，不创建发布或回复任务。

## 实现规格

- C05 `TopicGroundingService` 复用 C01 `ContentSourceLibrary.connection` 和共享写锁；Knowledge Claim/Evidence 写回来源库，TopicBrief 只保存引用 ID、hash、locator 与版本快照。
- ground 请求仅接收 `claim_key`、`plan_key`、`source_snapshot_id`、逐字 `quote` 和 occurrence；Evidence ID、Claim ID、URL 和 locator 均由服务端解析或生成。
- 每条 Claim 与 required plan 都须被真实 Evidence 覆盖；保存前复核快照材料 hash、逐字位置、当前 rights version、市场、locale 和 derivative text scope。
- default app composition 提供固定 `topic-brief-policy/v1` gate。Grounding 之后再由不同审核者锁定或批准；后继版本从未核证的 draft 开始。
- 来源工作台由人操作创建、选取原文和核证。桌面与窄屏布局使用同一流程，不触发模型推理、翻译、采集、发布或回复动作。

## 数据与契约

- KnowledgeService 的 C05 实例使用 `ContentSourceLibrary.connection`，即 C01 来源库 SQLite；共享来源库锁，保证 quote/权利复核与 C01 状态变更不会并发穿插。
- 将 source-library 离线备份 allowlist 扩展为完整 Knowledge Entity/Claim/Evidence、关联、命令、事件和现有 KnowledgeCore 表；恢复后 Claim、Evidence、状态事件和 C01 来源快照仍可连接。不得备份身份、浏览器登录数据或密钥。
- 扩展 `topic-brief.schema.json`：增加可空 `grounding_package_id`、`grounding_content_hash`、`grounding_revision` 和 `grounding_snapshot`；Claim spec 可选绑定 Knowledge Claim ID。创建简报时 grounding 为空；C05 核证后写入 ID/hash 快照。
- 新增 `topic-grounding.schema.json`，限定核证请求字段和响应映射；不接受自由填写 claim/evidence ID 或 locator。
- TopicBrief 的 `input_snapshot_hash` 和 lock hash 必须覆盖 grounding snapshot，核证变更后旧 hash 不得继续有效。
- 默认组合注入固定版本 `topic-brief-policy/v1`：机会必须仍在 shortlist，事实底稿须有完整 grounding 和一致的 Claim/Evidence/plan 关系；批准者必须与创建者不同。不匹配或未配置的政策版本 fail closed。

## 实施与验收结果

默认应用注入固定版本 `GroundedBriefPolicyGate`；核证、锁定和批准会在 C01 来源库共享写锁下核验 Claim/Evidence、source snapshot 和当前 derivative text 权利。测试发现并修复了工作台创建 Claim 时读取错误 DOM 类型的问题。单元、API、浏览器 UI 与离线恢复专项验收已完成，结果见 `docs/evidence/browser-c05.md`。

## Given–When–Then 验收

1. 选题机会已 shortlist → 编辑创建 TopicBrief 且 evidence refs 为空 → 草稿可读取；创建命令中的 `e:1`、任意 URL 或非 UUID 文本证据引用被拒绝。
2. 草稿含多个 Claim/evidence plan → 审核者为每个 Claim 提交实际快照和原文 quote → 每条 Claim 建立/关联 Knowledge Claim，Evidence 的 source snapshot、rights version、quote hash 和服务端 locator 被持久化，并且 required plan 与每条 Claim 均有证据。
3. quote 不在该快照摘录中、出现序号越界、plan key 未关联该 Claim、快照跨租户、材料 hash 不匹配或来源状态非 usable → 核证失败，不写入可锁定的 grounding snapshot。
4. 当前权利未核验、已撤销/投诉暂停/过期、没有覆盖 brief locale/market 或用途不足 → 核证及后续锁定均被服务端拒绝，不能靠旧评分快照或 UI 隐藏按钮绕过。
5. 核证命令同 key 同 payload 重放 → 返回同一 Claim/Evidence/brief 快照；同 key 不同 payload → 稳定幂等冲突；陈旧 brief version → 版本冲突且不覆盖新草稿。
6. grounding 完成后，C01 quote、Claim、Evidence 或当前 rights version 发生撤回/过期/失效 → 尝试锁定/批准 → 事务内复核发现变化并拒绝；已锁定/批准 TopicBrief 内容仍不可原位改写。
7. 离线备份并恢复 source-library → C01 快照/材料/rights、Knowledge Claim/Evidence、关系和事件仍可追溯；未注册表结构仍由备份器拒绝。
8. 来源工作台桌面和 390px 事实底稿流程 → 创建、选取 quote、核证及查看关系 → 无横向溢出；页面无模型、翻译、外网或发布请求。

## 验证计划

- 单元/集成覆盖精确 quote 与 locator、Claim-plan 关联、当前 rights 复核、跨租户隔离、幂等/版本冲突、TopicBrief hash/锁定门禁、离线备份恢复和权限路由。
- 使用合成来源、临时 SQLite 和本地浏览器；不读取真实订阅、不访问外站、不调用模型、不操作平台。
- `node --check` 前端脚本，构建本地静态包并检查桌面/390px 截图。

验收命令及截图路径记录于 `docs/evidence/browser-c05.md`。浏览器测试使用合成 C01 数据和本地路由；未执行真实发布、翻译、模型推理或外站访问。

## allowed_paths

`modules/topic/brief.py`、`modules/topic/grounding.py`、`modules/topic/__init__.py`、`modules/content_studio/source_library.py`、`modules/operations/offline_backup.py`、`modules/iam/domain/console_permissions.py`、`apps/api/main.py`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/topic-grounding.js`、`apps/web-console/src/assets/topic-grounding.css`、`packages/contracts/jsonschema/topic-brief.schema.json`、`packages/contracts/jsonschema/topic-grounding.schema.json`、`tests/unit/topic/test_grounding.py`、`tests/unit/topic/test_brief.py`、`tests/unit/iam/test_console_permissions.py`、`tests/unit/operations/test_offline_backup.py`、`tests/integration/test_topic_brief.py`、`tests/integration/test_topic_grounding_api.py`、`tests/integration/test_topic_grounding_ui.py`、`docs/topic-grounding.md`、`docs/runbooks/workflow-backup-and-restore.md`、`docs/tasks/BROWSER-C05.md`、`docs/evidence/browser-c05.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`、`docs/repo-inventory.md`。
