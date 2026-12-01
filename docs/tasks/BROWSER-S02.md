# BROWSER-S02 — 基于知识证据的客服回复

状态：done（证据期限/范围/固定版本、构建权限、共库与发送前重验及完整隔离UI验收通过）。依赖：C05 事实底稿、来源库与权益服务；S01 人工导入。审计记录：`docs/evidence/browser-s02-audit.md`。

## 目标

按账号使用可核验、当前有效的 KnowledgeCore 事实生成客服回复草稿。回复携带 Claim、Evidence、来源快照和 KnowledgeCore 版本引用；证据缺失、冲突、过期、权限失效或账号绑定变化时不生成可自动发送的事实答复，转人工处理。

## 实施前审计

- 当前设置将 `supportKnowledge` 自由文本标为“已核实 FAQ / 内容知识”，但没有 claim/evidence/source snapshot/rights/version 关联。
- `generate_local_reply()` 曾将文本精确匹配命名为 `verified-faq`；`reply_service.py` 会把自由文本作为 `verified_knowledge` 交给模型，模型返回中没有来源引用。
- 仓库已有 `KnowledgeCoreService`、Claims、Evidence 和 Rights/SourceSnapshot 校验，但客服账号没有 KnowledgeCore 绑定字段，也没有读取服务入口。
- API 默认 KnowledgeCoreService 与 C05 持久化 `ContentSourceLibrary` 的知识连接未明确共用；懒加载的 `get_topic_grounding()` 只重绑 KnowledgeService，KnowledgeCoreService 仍可能留在初始连接。
- `scripts/douyin-comment-worker.py` 会直接调用 `generate_reply_draft()`，不经过客服生成 API；任何实现必须让 Worker 使用同一知识存储并在点击发送前重验账号、知识版本和证据状态。

## 已实现

1. 自由文本 FAQ 命中来源标为 `operator-faq`，不再冒称 `verified-faq`；答案保留为人工复核草稿，`requires_human=true`。
2. 模型请求把自由文本标为 `operator_supplied_knowledge`，信任级别为 `unverified_reference_for_human_review`。模型答复保留给运营人员审核，设置 `human_review_reason=knowledge_evidence_required`，不能作为 Worker 的自动发送输入。
3. 设置页把知识字段标为“人工整理、尚未关联核验证据”，试答 UI 明示未关联证据。
4. Knowledge、KnowledgeCore 和默认 C05 来源库按同一 SQLite 连接及写锁组合；知识 API 路径的懒加载会统一服务连接。显式注入的测试服务继续保持注入边界。
5. 每账号可绑定 core ID、固定 version ID 与 content hash。客服知识核查询要求 core validated、version verified、无冲突，Claim 与 Evidence 均在 valid_from/valid_to/review_due_at 范围内且状态有效、来源 usable、Rights verified 且当前生效，并要求当前快照 hash 与已验证版本一致。Claim 声明了 locale/region/product version 范围时，只有账号上下文明确匹配才可选用；缺失上下文按不匹配处理。
6. 按问题匹配 Claim，模型只接收相关 Claim statement 和已过滤的 Evidence quote/locator/source snapshot/evidence ID。模型必须引用本次输入的 Evidence ID；缺引用或越权引用时拒绝回复。API 响应附带版本/hash 与 Evidence/Claim/Source 引用，UI 展示可核对的引用信息。
7. 抖音 Worker 用相同持久化来源库解析账号绑定；在准备阶段及诊断/运营规则检查后、调用点击前重新加载账号、Core、版本、Claim/Evidence/Rights/Source 状态，变化或读取失败即停止发送。仅能证明尚未点击时释放未尝试的占位并要求重新核对。没有已验证绑定时保留人工复核路径，不用手填文本 fallback 自动发出。
8. 只生成回复草稿/复用现有浏览器回复守卫，不新增平台消息 API、后台扫描或发布能力。客服自动回复分级仍由 S04 继续约束。
9. 设置页列出含有效证据的 verified/fresh Claim；运营人员可筛选并选择事实，服务端再检查有效期、证据、来源与权益，创建并立即验证不可变 Core 版本。新建核验失败保持草稿并返回原因，不显示为可绑定知识核；历史请求重试仍须通过当前快照重验，失效时返回当前状态及 usable=false，不沿用原成功记录冒充有效版本。验证成功后只预选原目标账号的未保存配置，运营人员仍需手动保存账号绑定。

## 实现规格

以上规格已逐项完成本机合成服务与隔离浏览器验收；真实模型质量和实际平台发送仍须按试点与 S04 授权边界独立验收。

## Given–When–Then

1. Given 账号绑定当前有效且有相关 Evidence 的已验证 KnowledgeCore；When 试答问题；Then 回复只使用输入 Claim/Evidence，并返回有效引用 ID 与当前 core/version/hash 上下文。
2. Given 未绑定知识核、草稿/冲突/过期 claim、撤销 evidence、不可用来源、无效 rights、快照 hash 不匹配或找不到相关 claim；When 试答；Then 不调用模型生成事实回复，结果需人工处理并包含稳定原因码。
3. Given 自由文本精确 FAQ 或模型可生成的答案；When 预览/Worker 处理；Then 标记 `operator_supplied_unverified` 且 `requires_human=true`，不会从此来源自动发送。
4. Given 生成草稿后账号映射、Core 当前版本、Claim 或 Evidence 改变；When Worker 点击发送前重验；Then 停止发送并要求重新生成/人工检查。
5. 任一生成或回查场景；Then 不调用平台发布/回复 API、不进行后台持续扫描；平台提交仍沿用现有浏览器守卫和 S04 授权。

## allowed_paths

`apps/api/main.py`、`apps/web-console/src/assets/editorial-support-controls.js`、`modules/knowledge/core_service.py`、`modules/support`、`modules/iam/domain/console_permissions.py`、`modules/operations/business_backup.py`、`scripts/douyin-comment-worker.py`、`tests/unit/support`、`tests/integration/test_support_knowledge_evidence.py`、`tests/integration/test_support_account_context.py`、`tests/integration/test_support_reply_quality.py`、`tests/integration/test_douyin_comment_jobs.py`、`docs/客服回复策略方案.md`、`docs/douyin-comment-automation.md`、`docs/tasks/BROWSER-S02.md`、`docs/evidence/browser-s02-audit.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。

专项验收与设置页刷新补充路径：`apps/web-console/src/assets/support-knowledge.css`、`tests/integration/test_support_knowledge_ui.py`、`tests/integration/test_workspace_navigation_ui.py`、`apps/web-console/src/assets/workspace-render.js`。设置页在明确的 loadSettings 完成阶段刷新账号，不依靠延迟定时器；固定版本选项须包含 core/version/hash，不得在保存其他字段时自动升级或解除绑定，未保存编辑立即使旧试答标为待重新核对。

邻接导出用例隔离路径：`tests/integration/test_workspace_state_ui.py`，仅在离线导出测量前排空之前的保存任务，不改变导出无写请求和脱敏断言。

## 验证

- 单元/API：验证 KnowledgeCore 核验条件、Claim 到 Evidence 关联、证据 ID 输出校验、自由文本人工复核、租户隔离、版本更新失效及稳定拒绝码。
- Worker/API 集成：验证 API 与 Worker 读取同一持久化 Core；证据撤销或版本变化后 Worker 不点击发送；无真实浏览器和平台网络。
- UI：验证筛选候选事实、创建并验证 Core、按账号绑定 Core、版本展示、引用/来源呈现、未保存变更使草稿失效。
- 运行客服、KnowledgeCore、C05 来源库的专项回归，以及 Node 语法、任务卡 precision、registry refs、`git diff --check`。

## 当前验证状态与限制

完整证据/API/Worker专项42项、UI专项7项及知识/权限/工作区邻接回归已通过；最新结果按唯一测试名称去重130项、无未解决失败，24个既有视觉场景零像素变化。详见审计记录。本阶段没有真实平台浏览器、账号、消息、发送或发布操作；S03线程隔离、S04放权与S05人工核实仍保留各自完整验收要求。
