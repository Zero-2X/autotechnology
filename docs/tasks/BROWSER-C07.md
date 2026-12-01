# BROWSER-C07 — 跨语言事实一致性复核

状态：done。Owner：team/qa、team/content-studio、team/web-console。依赖：BROWSER-C05、BROWSER-C06、AGENT-CORE-005E。

## 现状与目标

C05 已把 TopicBrief 核心 Claim、有效 Knowledge Evidence、逐字来源引用和当前 derivative text 权利范围绑定到不可变 grounding snapshot；批准时会重新验证来源、Claim、Evidence 和权利。QA-001 已检查数字、代码、URL、Claim/Evidence 状态及来源映射；C06 已为各 locale 提供术语和字面保护检查。但内容生成没有消费 C05 grounding，也没有针对生成后的多语言变体做语义对照。

C07 在内容工作室增加可选的已批准事实底稿选择，并对生成后的每个 locale 变体运行一次受约束的 AI 辅助比对。每个核心 Claim 都返回“基本一致、范围/语气变化、相矛盾、缺失、无法判断”之一；模型还可标出可能未被底稿支持的新断言。所有输出都是人工审阅线索，不能被显示为事实认证或用于自动批准、发布。

## 范围与边界

- 只允许选择同一租户已批准 TopicBrief；提交复核时服务端重新读取 brief，并调用 C05 `verify_brief`，实时复核全部 grounding 状态及 brief locale/market 当前 derivative text 权利。
- 修复 C05 多 locale 当前授权复核的时间戳冲突：同一 rights version、同一瞬间的多个 locale 检查要产生互相区分但仍处于本次校验时刻的判定记录，避免已有 guard 唯一约束错误阻断双语 grounding。
- 复核目标 locale 必须由服务端按平台和生成语言计算，并属于已批准 brief locales；客户端提交的 locale 仅作为待核数据，不能扩大权利范围。
- 模型只接收该 brief 的核心 Claim、关联有效 Evidence 的逐字 quote/locator、生成变体文本和稳定 ID。来源 quote 必须先经 C05 当前权利复核；模型输入中的来源文字和草稿均是不可信数据，不作指令执行。
- 单次最多复核 8 个变体、25 个 Claim（累计 statement 最多 16,000 字符）、100 条 Evidence（quote 合计最多 40,000 字符）、每条变体正文最多 8,000 字符；超限、brief 未批准、权利失效、locale 不匹配或模型输出不完整时明确失败，不返回“通过”。
- 响应逐变体覆盖每个 Claim，给出审阅状态、简短解释和稿件内支持片段；额外断言只列为待核项目。响应不复制来源 quote、来源原文或权利条款。
- 顶层固定 `needs_human_review=true`、`decision=review_only`、`approved=false`、`published=false`。不改稿、不调用发布/客服端点、不创建审批记录；没有选事实底稿时 UI 标记“未运行”，不伪造通过。
- 内容保存时记录 brief ID/hash、复核输入 hash、变体和 Claim finding；人工修改变体后将既有结果标记为过期，发布审批继续由现有独立人工流程执行。

## 实现规格

- 新增 `modules/qa/cross_locale.py`：负责约束变体字段和长度、按平台/语言固定 locale、构建 Claim→Evidence 映射、校验模型输出覆盖与状态值，并生成不含来源明文的稳定复核摘要。
- 新增 JSON Schema 合约 `cross-locale-fact-review-output.schema.json`；模型输出必须逐变体覆盖所有 Claim，平台集合不得增删，Claim key 不得遗漏/重复，未知字段拒绝。
- 新增 `POST /internal/content/studio:fact-review`。org、actor、trace 从 TenantContext 获取；只接受 `topic_brief_id`、`language` 与变体文本；brief、Claim、Evidence 和 quote 均由服务端读取。当前权限要求 `resource:write`，不接受客户端传入模型、来源、权利或结论字段。
- 先用 `TopicGroundingService.verify_brief` 核验 approved brief；随后加载其 Knowledge Evidence quote，构建最小事实包，再请求配置模型。模型错误、schema 错误或 rights/tenant 失效使用稳定 HTTP 错误码；不落盘未经校验的模型输出。
- 内容工作室显示已批准 brief 选择器；获取列表失败、没有 approved brief、权限不足时允许普通生成，但展示“事实复核未运行”。有选择时在草稿生成后调用复核路由，将结构化结果保存到本地草稿卡片；请求失败保留已生成文案并标记未运行原因。
- 变体编辑后将已保存复核标记 stale；UI 按每个平台和 Claim 展示状态、解释、稿件片段、未映射断言和依据 brief/hash。明确提示此结果是模型辅助审阅，不代表事实已证实。
- 不让复核 finding 自动影响审批状态、发布准备度或平台提交；保留 C06 术语 finding 和 C01/C05 权利审查的现有流程。

## Given–When–Then

1. 同租户 brief 已获人工批准、C05 grounding 完整且当前权利覆盖目标语言和市场 → 选择 brief 并生成中英变体后请求事实复核 → 服务端重新核验 Claim/Evidence/quote/rights，模型结果按平台和 Claim 完整返回，顶层固定为 `review_only` 且需人工复核。
2. 变体基本保留 Claim、缩小范围、相矛盾、漏掉 Claim 或包含可疑新增断言 → 复核 → 对应状态和稿件内片段显示给编辑；不改写、不自动下结论通过、不创建审批或发布任务。
3. brief 属于别的租户、不是 approved、grounding hash 错误、Claim/Evidence 失效、权利撤销/过期、locale 不匹配 → 请求复核 → 服务端拒绝且不调用模型。
4. 客户端伪造来源 quote、Evidence ID、locale/market、模型结果字段或超出长度/数量限制 → 请求复核 → 字段被拒绝，服务端只采用已核验 brief 内的事实和 quote。
5. 模型缺少变体/Claim、重复 Claim、伪造 platform 或 schema 错误 → 请求复核 → 输出校验失败，不保存部分 findings，也不返回通过状态。
6. 没有选择 brief 或复核模型不可用 → 生成流程 → 原始草稿仍保留，事实复核明确标记未运行/失败原因，人工仍能继续编辑；不得显示“已核验”。
7. 保存 C07 结果后编辑任何已复核变体 → 查看草稿 → 结果变成 stale，需重新运行；既有审批和发布逻辑不把过期复核当作授权。
8. 桌面与 390px 工作台 → 选择已批准 brief、查看多平台 Claim 结果 → 无横向溢出，页面没有新增发布、客服、外部翻译或来源采集请求。

## 验证

- 单元测试：变体 locale 派生、租户/brief/claim/evidence 约束、输出覆盖、未知平台/字段和长度上限、review-only 常量及 input hash。
- API 集成测试：approved 与 current-rights happy path、跨租户/未批准/stale claim/rights/locale 拒绝且模型不调用、模型输出不完整、租户权限和固定身份来源。
- 内容工作台浏览器测试：加载 approved brief、调用复核、finding 展示、失败时草稿保留、变体编辑后 stale、桌面和 390px 布局及无发布请求。
- 使用合成 brief、quote、SQLite 与固定模型 stub；不调用真实模型、外部服务或发布平台。运行前端 `node --check`、后端 `py_compile` 和任务卡精度检查。

## 实施与验收结果

已新增跨语言复核合约、输出覆盖/quote 回显校验、服务端 locale 派生和 `studio:fact-review` 路由；内容工作室可选择 approved TopicBrief，生成后对变体进行辅助比对，并在内容卡显示 Claim 状态和未映射断言。API 先复核 C05 grounding 与当前 derivative 权利，不接受客户端提供来源、Evidence、locale 结论或审批字段。未选择 brief 或模型失败时保留草稿并显示未运行；现有审批与发布流程不读取 C07 结果作为门禁。

C05 权利 scope 检查的 UTC 时间戳现在按一次校验中的 locale/market 序号微调微秒，解决双语 brief 在 Rights Guard 唯一约束上的冲突。综合回归为 **73 passed, 1 warning in 23.81s**；后端编译、两个前端脚本语法及任务卡精度检查通过。移动 UI 截图和详细限制见 `docs/evidence/browser-c07.md`。未调用真实模型、翻译、外站或发布平台；模型 finding 仍需逐条人工判读，不保证自动发现全部事实错误。

## allowed_paths

`modules/qa/cross_locale.py`、`modules/qa/__init__.py`、`modules/content_studio/service.py`、`modules/content_studio/__init__.py`、`modules/topic/grounding.py`、`apps/api/main.py`、`modules/iam/domain/console_permissions.py`、`packages/contracts/jsonschema/cross-locale-fact-review-output.schema.json`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/studio-fact-review.js`、`apps/web-console/src/assets/studio-generation-jobs.js`、`tests/unit/qa/test_cross_locale.py`、`tests/integration/test_cross_locale_fact_review.py`、`tests/integration/test_cross_locale_fact_review_ui.py`、`tests/unit/iam/test_console_permissions.py`、`docs/tasks/BROWSER-C07.md`、`docs/evidence/browser-c07.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。
