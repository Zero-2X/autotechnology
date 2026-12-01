# BROWSER-S04 — 自动回复分级放权

状态：done（本机实现、服务/API/Worker、合成 DOM 和隔离 UI 验收完成；不包含真实平台发送验收）。依赖：S02 已验收的证据知识回复；S03 已验收的稳定会话/账号绑定。审计记录：`docs/evidence/browser-s04-audit.md`。

## 目标

保持客服默认人工导入、生成草稿、人工复制发送。需要启用浏览器自动回复时，必须按账号显式授权，并且只允许运营人员逐条触发的低风险回复。服务端从已保存会话重新核验账号、消息、风险和回复资格；平台按钮只在官方会话中唯一匹配后点击。发送结果不确定时停止重试并交给人工回查。

## 实施前审计

- 运营规则默认关闭 `allow_browser_reply`；小红书还需要本机 `XHS_ALLOW_EXPERIMENTAL_REPLY` 环境开关。账号健康、全局停止、低风险、稳定消息 ID、唯一平台行/输入框/发送按钮及发送后待核实已有部分守卫。
- 抖音评论任务已经有账号/作品范围、回复时段、每日上限、最小发送间隔、持久消息状态和发送后回查；S04 不降低这些约束。
- 小红书回复入口的低风险值和消息 ID 来自浏览器请求载荷；后台虽检查全局运营规则，但没有把 thread ID、账号、平台消息 ID、会话风险和待发送文本绑定到已保存收件箱记录。
- 小红书工作台按钮会在发送后暂存 `sent_unverified`，但 API 入口没有按账号/消息做持久化一次性 claim；直接重放请求可绕过前端按钮禁用。
- 设置页只有全局客服自动回复开关；小红书没有与抖音一致的账号级授权/限额配置。客服草稿生成已接 S02，但浏览器发送端不核验草稿是否由当前有效 KnowledgeCore/Evidence 支持或发送文本是否被人工编辑。
- 当前 XHS 发送由运营人员逐条点击工作台按钮启动，未配置后台持续扫描。S04 不新增后台扫描、跨平台私信 API 或发布路径。

## 实现规格

1. 默认级别为 `manual_draft`。人工复制回复、官方页面人工发送始终可用；全局自动回复开关默认关闭。任何其他级别必须有账号级显式 opt-in，账号暂停、受限、登录/验证异常或紧急停止时立刻禁止。
2. 小红书每次浏览器发送必须带 thread ID、账号 ID、消息 ID、原始消息和待发送文本；服务端重新加载状态，验证 thread 唯一、平台为小红书、账号唯一且一致、当前消息 ID 匹配、风险由当前线程记录为 `low`、线程未处理，并且文本和已保存草稿完全一致。不得信任客户端 risk/account/message/thread 组合。
3. 自动发送只接受服务端生成、来自当前账号绑定有效 KnowledgeCore、含有效 Evidence 引用且未被编辑的回复草稿。人工改写或无证据草稿仍可人工复制发送，但不走自动按钮。
4. 每次自动回复按账号+平台消息 ID 原子 claim，设置账号每日上限、同会话最小间隔和允许时段。重放/并发重复请求只返回已处理/待核实结果，不创建第二个发送任务。点击之后的异常按结果不明处理，不自动重试；只有能证明尚未点击时才可释放 claim。
5. 保留页面身份核对、唯一消息行/输入/按钮、发送前紧急停止和账号健康复核；发送后必须平台回查。`reply_submitted` / 未知状态在确认回查前不可再次发送。
6. 抖音既有评论自动回复不扩大评论范围；只保留已验证作品、账号启用、有效知识、人工风险/意图规则、限额/间隔/时段、单轮单条和发送后回查。新增公共规则时不得使其变宽。
7. 不触碰平台发布 API、登录凭据、账号真实性流程、消息扫描范围；不对真实账号发送消息。

## Given–When–Then

1. 给定默认新安装规则或缺失账号授权 → 请求 XHS 自动回复 → 服务端拒绝，人工复制流程仍可用。
2. 给定 thread/account/message/risk/text 任一项与后台会话不符或未绑定 → 调用浏览器发送入口 → 在启动浏览器任务前拒绝。
3. 给定风险为 low 但模型草稿无当前有效 Core/Evidence、过期或已编辑 → 自动发送 → 转人工/只提供人工发送。
4. 给定同一账号/消息 ID 并发或重复请求 → 自动发送 → 只产生一次 claim/任务；已点击或结果不明不得重试。
5. 给定超出日限额、会话冷却、时段或全局/账号健康边界 → 自动发送 → 被服务端策略拒绝并记录原因。
6. 给定发送按钮唯一且操作成功 → 返回 → 状态待平台核实；回查前重复请求不再点击。
7. 任一操作 → 结果 → 不增加平台后台扫描、不改发布路径、不触发真实平台写入。

## allowed_paths

`apps/api/main.py`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/operations-policy-controls.js`、`scripts/open-xhs-session.py`、`adapters/xiaohongshu/inbox.py`、`adapters/xiaohongshu/operator.py`、`modules/operations/policy.py`、`modules/support/browser_reply_store.py`、`modules/support/automatic_reply_store.py`、`modules/support/browser_reply_guard.py`、`modules/support/reply_service.py`、新增的客服回复授权/回执存储模块、相关 schema/contract、`docs/tasks/BROWSER-S04.md`、`docs/evidence/browser-s04-audit.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。

专项验收路径：`tests/unit/support/test_automatic_reply_store.py`、`tests/integration/test_xhs_reply_authorization.py`、`tests/integration/test_xhs_reply_worker.py`、`tests/integration/test_xhs_reply_ui.py`、`tests/integration/test_xhs_inbox_operator.py`、`tests/integration/test_xhs_launch_status.py`、`tests/unit/operations/test_policy.py`。

## 验证

- 服务/API：默认关闭、账号级授权、账号/thread/message/risk/text 不匹配、无效证据/知识版本、单次 claim、并发/重放、日限额、会话冷却、时段、紧急停止、发送未知和人工回查状态。
- UI/浏览器：账号授权状态明确、编辑草稿撤销自动资格、唯一账号/消息行/输入/按钮守卫保持、人工复制发送不受自动资格影响、已处理状态不展示可重发按钮。
- 按用户“整体检查 bug 后继续开发”的授权运行隔离服务、API、合成浏览器及 UI 定向回归，同时执行 Python/JavaScript 语法、任务精度、registry 与差异检查。不打开真实平台账号，不发送真实消息。

## 当前实现记录

- 运营策略现在要求客服回复同时满足全局开关与账号级授权；设置页新增小红书账号级 opt-in、每账号每日上限、同会话最小间隔和可选回复时段。
- 成功的线程回复生成只有在当前已绑定 KnowledgeCore/Evidence 且返回证据引用时才签发 15 分钟一次性授权；本地 SQLite 保存账号、线程、消息 ID、回复哈希、知识核上下文和授权状态。
- XHS 浏览器发送 API 从后台状态重新加载线程，验证账号/平台/稳定消息 ID/low 风险/未处理状态/已保存回复与授权一致，并复核当前 KnowledgeCore 版本；不读取客户端传来的风险作为事实。
- 自动发送 claim 按账号和消息 ID 原子去重，执行每日上限与同会话冷却；页面加载/唯一控件/运营规则等点击前失败可以释放，点击后结果不明保持不可重试。
- UI 仅对当前有效证据草稿显示逐条发送；编辑或保存为不同文本时撤销授权。人工复制/官方页面发送仍可使用。

本机验收完成：307 个不同用例最终通过（316 次最终报告执行去重），24 个固定视觉场景零像素变化。覆盖账号/环境/风险/知识门、并发占用、排队过期、任务绑定、点击前变更与点击后异常、前端编辑保护和结果不明、发布与抖音邻接回归。61 个 JS、11 个 Python AST、构建、任务精度、registry 与空白检查通过。完整证据和测试准备中的规则恢复说明见 `docs/evidence/browser-s04-audit.md`。未操作真实账号；S05 人工接管和回查继续独立验收。

## 验收边界

done 只证明上述本机实现与隔离验收。自动发送仍只供经过批准的单账号低频试点，不代表真实平台页面已验收或常规扩量授权。
