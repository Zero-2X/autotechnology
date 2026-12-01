# BROWSER-C08 — 原创贡献记录

状态：done。Owner：team/content-studio、team/canonical-content、team/web-console。依赖：BROWSER-C01、BROWSER-C05、BROWSER-C07、CANON-001。

## 现状与目标

C01 保存来源快照与用途权利，C05 将已批准 TopicBrief、Claim、Evidence 和当前权利绑定到 grounding snapshot；CanonicalContent 已保存不可变版本、来源引用及编辑差异，C07 可复核生成变体与底稿的事实一致性。现有链路没有把某个具体平台稿件的作者自述贡献、AI 参与方式、关联 Claim/来源和该稿件版本指纹保存成可回看的记录。

C08 为内容工作室草稿增加可选贡献记录入口。每条记录绑定本地草稿 ID、平台变体、服务端派生 locale、变体 SHA-256、同租户已批准且当前有效的 C05 TopicBrief；保存用户选择的贡献类别、简述、方法说明、Claim 关联和服务端从 grounding snapshot 派生的来源快照 ID。记录为追加式、租户隔离、幂等，并可按草稿查询。

## 范围与边界

- 接受的贡献类别：`analysis`、`experiment`、`implementation`、`synthesis`、`critique`、`explanation`、`translation_adaptation`；AI 参与方式为 `human_authored`、`human_ai_assisted`、`ai_generated`、`human_translation_adaptation`。
- `recorded_by`、`recorded_at`、平台 locale、brief grounding hash、关联来源 ID、变体 hash 和记录 ID 均由服务端确定；客户端不得指定操作者、来源文字、作者身份、审核状态、原创度或认证结论。
- 每次写入前要求 brief 为 `approved`，调用 C05 `verify_brief` 当前复核 Claim、Evidence、来源快照与 derivative text 权利；所选 Claim key 必须存在于该 brief，相关来源 ID 从其 grounding Evidence 计算，不信任客户端传入。
- 变体正文只用于服务端计算内容指纹，不写入贡献表或响应。记录只留来源/Claim 标识、哈希、短说明及审计元数据，不复制来源正文或权利条款。
- 每条记录固定 `attribution_basis=author_declaration`、`verification_status=self_reported_unverified`、`independently_verified=false`；AI 参与方式是作者声明。UI 明示“本人/编辑声明，未经独立核验”，不能显示为原创认证、版权结论或原创度分数。
- 草稿或变体后来编辑时，工作台将已加载记录标为“对应旧版本”；历史记录不被覆盖或删除。列表查询支持租户范围内按 draft ID 读取。
- 内容卡只有在其生成上下文绑定了 `topic_brief_id` 时可新建记录；没有已批准底稿、grounding/权利服务不可用或 locale 未授权时，说明原因，不写入记录。现有生成、审核和发布状态不改变。
- 增加 `POST /internal/content/studio:contributions` 与 `GET /internal/content/studio/contributions`；写入要求 `resource:write`，查询遵循当前 `resource:read`。不调用模型、翻译、外部来源、平台发布或客服接口。

## 实现规格

- 新增 `modules/content_studio/contributions.py`，复用应用现有 SQLite 连接；建立租户范围的追加式记录/幂等表，拒绝 UPDATE/DELETE。请求严格校验字段、长度、数量、UUID、平台和枚举；内容指纹为服务端对平台、locale、标题、正文、标签和 CTA 规范化后计算的 SHA-256。
- 服务端通过 `TopicBriefService.get` 读取 brief，通过 `TopicGroundingService.verify_brief` 在 C05 共享锁内复核；根据 brief `claim_specs` 校验 Claim key，并从 `grounding_snapshot.evidence` 为选中的 Claim 派生去重后的 source snapshot IDs。空 Claim 关联表示声明为跨 Claim 的贡献，来源集合为空且 UI 明示。
- 新增 `content-contribution-record.schema.json`，输出包含固定自述/未核验标记，不允许额外字段或正文。追加记录保存 idempotency key 和 request hash；同键同请求返回原记录，同键异请求返回冲突。
- 内容工作台支持从草稿卡片打开贡献记录表单、加载已批准 brief Claim、提交自述并查看历史记录。成功后结果进入现有租户草稿状态；现有变体编辑路径把相应记录标记为旧版本。
- 新增单元、API 集成和浏览器集成测试，覆盖当前权利复核、租户隔离、Claim 映射、幂等冲突、禁止伪造元数据/字段、正文不落库、追加式约束、历史版本 stale 和 390px 显示。

## Given–When–Then

1. 草稿绑定同租户已批准 brief，C05 grounding 与当前权利有效，变体 locale 被授权 → 选择贡献类别、AI 参与方式、说明及可选 Claim 后保存 → 返回服务端生成的 actor/time/hash/来源映射和固定 `self_reported_unverified` 标记，正文不进入存储。
2. 使用同一租户下同一幂等键和相同请求重试 → 创建 → 返回相同记录；同键不同载荷 → 请求 → 返回冲突且不新增记录。
3. brief 未批准、跨租户、grounding 或 Claim/Evidence/source 失效、权利撤销、locale 未授权、Claim key 不属于 brief → 创建 → 拒绝且不写记录。
4. 客户端提交来源 ID、作者 ID、认证/核验结论、任意字段或超限正文 → 创建 → 严格拒绝；客户端请求只提供变体正文用于哈希，不在数据库、响应或错误文本中回显正文。
5. 编辑已记录变体 → 重新查看草稿 → 原记录保留并标记对应旧版本，不被覆盖，不影响审批或发布状态。
6. 390px 内容卡打开记录表单和历史 → 窄屏查看 → Claim 标签、记录说明及自述提示可读且无横向溢出；没有发布/客服/翻译/外站请求。

## 验证

- 单元测试：严格字段、枚举/长度、平台 locale、变体 hash、Claim 映射、来源派生、租户范围、追加式表、幂等重放/冲突及正文不持久化。
- API 集成测试：approved + current-rights 成功路径；未批准、跨租户、撤权、stale grounding、伪造输入和权限失败；route 返回固定自述标志。
- 内容工作台浏览器测试：表单、提交、历史记录显示、变体修改 stale、草稿状态不变、桌面和 390px 无横向溢出、无外部动作。
- 使用合成 brief、SQLite、固定 C05 stub 和本地 Chromium；不调用真实模型、外部来源或发布平台。运行 `node --check`、`py_compile` 和任务卡精度检查。

## 实施与验收结果

已新增 `StudioContributionService`、严格 JSON Schema 和两个租户范围 API。写入时先重验 approved TopicBrief 的 C05 grounding、Claim/Evidence/source 和当前 rights；平台 locale 服务端派生，Claim 关联只能选底稿中已有 key，来源快照 ID 按 grounding Evidence 推导。记录采用追加写、租户内幂等键和服务端 actor/time/trace；变体正文仅参与服务端 SHA-256 计算，不进入记录或响应。所有结果固定 `author_declaration`、`self_reported_unverified`、`independently_verified=false`。

内容工作台的生成稿卡可打开多平台贡献表单并查阅历史；编辑文案或视频变体后，原记录标记为对应旧版本，底稿/复核信息不影响审批与发布状态。C05/C07/C08 与 canonical content、权限回归合计 **109 passed, 1 warning in 33.19s**。Python 编译、前端语法、C08 schema 单独结构检查、任务卡精度检查及 390px 浏览器检查通过。完整 JSON Schema 扫描被另一未跟踪的 `topic-pool.schema.json` 阻断，该文件报告顶层对象未闭合且缺少 required 列表；本任务没有改动该文件。详细命令和截图见 `docs/evidence/browser-c08.md`。

## allowed_paths

`modules/content_studio/contributions.py`、`modules/content_studio/__init__.py`、`apps/api/main.py`、`modules/iam/domain/console_permissions.py`、`packages/contracts/jsonschema/content-contribution-record.schema.json`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/studio-contributions.js`、`tests/unit/content_studio/test_contributions.py`、`tests/integration/test_studio_contributions.py`、`tests/integration/test_studio_contributions_ui.py`、`docs/tasks/BROWSER-C08.md`、`docs/evidence/browser-c08.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。
