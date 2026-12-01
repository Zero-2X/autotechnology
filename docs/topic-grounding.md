# 事实底稿与证据定位

## 当前流程

1. 在“选题评估”中把一个机会人工入围。
2. 在来源工作台“事实底稿”区域建立 TopicBrief 草稿，填写目标受众、问题、原创角度、语言/市场和可核实的核心 Claim。
3. 具备审核权限的人员从 C01 当前可用快照中选择每条 Claim 的依据。在实际摘录中选中原文，使用“使用选中文本”生成 quote；服务端按出现序号计算 `excerpt:chars:start-end` locator。
4. 服务端核对快照状态和材料 hash、quote 精确匹配、claim 与 evidence plan 关系、当前 rights version 及每个目标 locale/market 的 derivative text 范围。全部通过后，创建/复用 Knowledge Claim、创建并验证 Knowledge Evidence，并把 ID/hash/locator 快照绑定到 TopicBrief。
5. 与创建者不同的审核者以 `topic-brief-policy/v1` 批准简报时，系统重新读取 C01 并复核全部引用与当前用途；来源快照、证据状态、Claim-plan 关系或授权变化会阻断批准。

事实内容、Claim 文本和 quote 都由人手工填写。系统不根据来源自动总结或生成 Claim，不改写 quote，也不会自动翻译、生成视频、发布或回复。

## 存储与接口

- `TopicBrief`、评估机会和锁定状态位于 `.local/topic-intelligence.sqlite3`（认证生产模式）。
- C05 `KnowledgeService` 与 C01 来源快照、实际摘录、RightsRecordVersion 共用 `.local/source-library.sqlite3`；来源正文和授权条款不复制进 TopicBrief。
- `GET /internal/topic-briefs`、`GET /internal/topic-briefs/{id}`：按当前组织列出或读取简报。
- `POST /internal/topic-briefs`：从已入围机会建立草稿；证据引用由 C05 服务器流程关联。
- `POST /internal/topic-briefs/{id}:ground`：审核者提交 `expected_version_no` 与 `evidence[]`。每项只接受 `claim_key`、`plan_key`、`source_snapshot_id`、逐字 `quote`、`occurrence`；客户端不能指定 Claim/Evidence ID、locator 或 rights version。
- `POST /v1/topic-briefs/{id}/approve`：批准前执行完整 C05 复核并锁定该版本。

核证命令在 TopicBrief 命令表里先登记幂等请求，再使用派生幂等键写入 Knowledge 记录。进程中断后，相同 key 和 payload 可继续完成；同 key 不同 payload 会在 Knowledge 写入前冲突。核证过程中可能先留下已提交的 Knowledge Claim/Evidence，若后续 TopicBrief 写入中断，重试会复用这些记录。新的核证版本不会删除历史对象。

来源库锁覆盖核证和锁定期间的 C01 状态读取，避免撤权与批准交叉。TopicBrief 的 grounding snapshot 保存 Claim/Evidence、SourceSnapshot、rights version、内容 hash 和 locator；它不保存 quote 或来源正文。`input_snapshot_hash` 和 lock hash 覆盖 grounding snapshot。

已锁定的 C05 简报被 supersede 时，新版本创建为 draft，不继承旧版本 Evidence/锁定状态；它需要重新选取当前来源、核证并完成独立审批。

## 当前边界

- 目前只验证 derivative text 使用范围。视频、图片、语音授权需要媒体阶段再次按用途核验。
- 目标 market/locale 必须由人明确填写；不从 IP、域名或来源 URL 推断。
- 非认证开发模式仅供本机开发；生产角色与审核权限由控制台认证层限制。
- 默认 API 组合注入 `GroundedBriefPolicyGate`，只接受 `topic-brief-policy/v1`，并要求 shortlist、完整 grounding 和独立审核者。其他政策版本 fail closed；更复杂的组织政策仍可通过 `BriefPolicyGate` 注入。

## 离线恢复

source-library 备份包含 Knowledge Entity/Claim/Evidence、关系、事件、命令与 KnowledgeCore 表；旧版未初始化 Knowledge 表的 26 表 source-library 数据库仍可恢复。恢复后先运行 C01 来源与用途检查，再打开事实底稿工作台。发布前的当前来源/权利检查不会因恢复备份而豁免。
