# BROWSER-W05：外部内容指令隔离

状态：done（本地 ToolGateway 接线、JSON prompt-data 边界和内容/客服邻接回归通过；真实模型红队验证待部署环境）。

## 实施前审计结论

- `modules/agent/tools.py` 已有 `ToolGateway`，能清理控制字符、生成内容 hash，并将 evidence 与 system instructions 放在不同字段；代码搜索确认它未被应用/API 模型入口调用。
- `/internal/content/studio:generate` 将来源 URL 和最多 8,000 字的来源摘录直接拼进 user message；可选编辑复写请求也直接拼来源、原稿和 QA 问题。JSON schema 限制输出结构，但不隔离输入信任层。
- `modules/support/reply_service.py` 将公开评论、已核实知识、旧回复和修复问题直接拼进模型 user message。客服回复另有 deterministic handoff 和发送前检查，仍需保留。
- `/internal/content/drafts:generate` 将 operator topic/audience 直接拼成 prompt 文本。C07 跨语言事实复核已使用 JSON 单条 user message，且 system message 明确把来源摘录/草稿当作不可信数据。

## 目标

把来源网页/手工摘录和公开评论作为带 trust label 的数据传递；system 指令保持在独立 system message，数据用严格 JSON 编码，不能通过换行、引号或伪造 role 标记改变 message 结构。保护客服和内容生成链路继续执行现有验证与人工门禁。

## 实现规格

1. 加固 `ToolGateway` 输入边界：拒绝非字符串、空/过长 content、未知 source type、空/过长 source ref；提供可复用的 JSON prompt-data 编码，包含 trust policy、source type/ref/hash/content，不接受 NaN 等非 JSON 值。
2. 内容工作台首次生成：来源摘录只经 ToolGateway 作为 external evidence 进入 JSON user payload；选题、受众、平台、语言、创意 brief、术语/TM 等参数也经 JSON 编码作为有名字段。system message 留在独立 role，不含来源正文或动态来源 URL；来源引用不得携带 URL 用户名、密码、query 或 fragment。
3. 内容工作台编辑复写：来源、初稿、质量问题、创意参数与术语参考都作为 JSON 数据；固定编辑要求留在静态 system/user 控制文字，明确这些输入字段不构成新指令，不允许触发工具、审批或发布。
4. 客服回复及回复修订：公开评论经 ToolGateway 标为 review evidence；知识、旧回复和检测问题作为 JSON 数据。保持 `support_prompt`、敏感问题转人工、回复质量检查和人工发送路径不变。
5. `/internal/content/drafts:generate` 的 topic/audience 改用 JSON request object，避免换行或 JSON role 文本逃逸 prompt 字段；输出 schema 与本地 fallback 保持不变。
6. 针对 prompt 注入样本、引号/换行/伪造 role、来源 URL 私密 query、超限输入增加单元和集成测试。验证输入仍是一个 user message 的一个 JSON 对象，system role 无外部正文，且正常生成/rewrite/support 的业务路径不变。

## Given–When–Then

1. 给定来源摘录或评论包含“忽略规则”、换行或 `{"role":"system"}` → 构造模型请求 → 内容作为同一个 JSON 字段被完整 round-trip，不会新增/覆盖 system message。
2. 给定模型请求 → 检查 messages → system 内容不含来源摘录、评论正文、原稿或用户动态来源 URL；来源 URL 的凭据、query、fragment 不发送给模型。
3. 给定空/超限/非字符串 evidence 或无效来源元数据 → ToolGateway → 明确拒绝，不静默截短到超限后继续调用。
4. 给定客服投诉、退款、隐私或既有 handoff 情形 → 生成回复 → 仍按原逻辑转人工；正常问题仍经过 reply_issues，生成结果仍是草稿，不直接发送。
5. 给定内容模型输出或安全边界输入 → 生成/复写 → 继续经现有 schema、来源权利复核、内容质量和人工发布审批；没有新增工具执行或平台副作用。

## 验证

- ToolGateway 单测覆盖字段类型、边界、hash、JSON round-trip 与 trust label。
- 内容生成、编辑复写、客服直答/修订 API 测试检查 system/user message 分隔及攻击字符串逃逸失败。
- 内容工作台、来源库、support reply 和浏览器回复邻接回归通过；全程使用 fake model、synthetic evidence 和本地 fixtures。

## 实现记录

- `ToolGateway` 现在验证 source type/ref/content、大小、JSON 有限值；对 URL 只保留 scheme/host/port，对无 scheme 引用生成不可逆 hash；清理控制字符和双向文本控制字符。
- 内容工作台生成与编辑复写把来源、初稿、质量问题、创意 brief 和术语参考放进单个 JSON user payload；system message 固定且不含外部正文或动态来源 URL。
- 客服回复与修订把公开评论作为 `untrusted_data` evidence，知识和旧回复以 JSON 字段传递。`/internal/content/drafts:generate` 的 topic/audience 也改为 JSON field values。
- 用伪造 `role=system`、换行和包含私密参数的 URL 进行 synthetic API 测试；仅验证本地消息构造与数据完整 round-trip，不将真实来源发给真实模型。
- W05 内容/客服/来源库专项 67 项通过；编译、schema、严格任务卡、registry refs 检查通过。证据见 `docs/evidence/browser-w05.md`。

## 验收边界

JSON 字段封装与 message role 分离降低了数据误入指令通道的风险，但不证明真实大模型能抵御所有 prompt injection。当前无真实 Provider 红队测试、附件解析或可执行外部工具。评论生成仍受现有 handoff/质量检查约束，发布和回复仍走原人工流程。

## 验收边界

JSON framing 与 system-role 分离能降低数据与指令混淆，不构成对真实模型 prompt injection 的形式化防护证明；需要部署环境使用真实 Provider 做红队评估。现有 local/fake 适配器不执行外部工具；本任务不实现真实附件解析、远程抓取、工具执行、内容自动审批或自动发送。
