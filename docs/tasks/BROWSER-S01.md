# BROWSER-S01 — 现有浏览器消息能力及接入

状态：done（合成数据与隔离页面验收）。依赖：无。证据：`docs/evidence/browser-s01.md`。

## 实施前审计

- 小红书 `XiaohongshuInboxOperator` 与 `open-xhs-session.py` 已有一次性可见浏览器扫描/回复准备路径；扫描器尝试通用消息行选择器并读取 `data-id`，但项目没有真实页面验收记录。`/internal/xhs/accounts/{account}/capabilities` 将客服能力诚实标为 `manual_import`，后台持续扫描关闭。页面“打开账号”会触发一次扫描尝试，另有禁用的扫描提示按钮，原入口文案相互矛盾。
- 原工作台会导入没有稳定 ID 的扫描行，重扫可能重复建会话；重复判断也没有按账号范围隔离。实际生效的跨平台人工导入弹窗原已默认 `unknown` 并可记录来源链接，但提交处理器没有按账号/ID 去重。旧的 XHS 专用导入 fallback 与当前跨平台入口并存，旧入口风险默认值也已与收件箱文案对齐为 `unknown`。
- 抖音浏览器接入限于运营人员选定视频的评论：读取官方页面已请求的评论数据、以作者和原文唯一绑定 DOM 行、每轮最多点击发送一次并刷新核验。它不是通用私信收件箱，也不证明其他平台已有消息接入。
- `SupportInboxService` 当前为 Fake/人工输入的独立内存服务，发送恒为 `SEND_DISABLED`，没有接到现有网页收件箱 API。客服策略文档保留了这一边界；持久化、知识证据、会话隔离和人工接管留给后续 S02–S05。
- 本项只修复当前工作台的一次性扫描导入、人工导入幂等和能力文案，不新增平台连接或发布/回复 API，不更改浏览器发送策略。

## 目标

让工作台准确表达当前消息接入成熟度，并使 XHS 一次性扫描结果只导入可稳定回查的消息；同一账号和平台消息 ID 幂等，账号之间互相隔离。手动导入的真实消息默认待判定，只有人工选择低风险后才符合现有受控回复条件。

## 实现规格

1. 收件箱明确标注：以人工导入/回复草稿为当前已用路径；小红书扫描是未在真实页面验收的一次性尝试，不是后台持续扫描或已验证能力。保留手动导入入口和现有浏览器流程。
2. 扫描导入只接受非空正文和符合 `[A-Za-z0-9._:-]{1,200}` 的稳定平台消息 ID；不合格行计入跳过数，不生成伪平台 ID。提示用户无稳定 ID 的消息应手动导入并在官方页面人工回复。
3. 扫描去重键为当前账号 ID + 平台消息 ID；当前批次内部重复也只导入一次。其他账号的相同 ID 不得误判为重复。
4. 手动导入的风险首选值为 `unknown`。人工录入稳定 ID 时，如同一账号已有该 ID，则打开既有会话，不新增重复会话；不同账号可各自导入。没有 ID 的人工导入只供人工处理。
5. 不调整 `/internal/*` 平台操作端点、平台发布 API、XHS/Douyin 浏览器发送守卫、账号策略或客服自动回复授权。

## Given–When–Then

1. 给定扫描返回有效 ID、无 ID、格式非法 ID、空正文、历史重复和批次重复 → 导入扫描结果 → 仅有效且未见过的行创建会话，并显示导入/重复/跳过计数。
2. 给定两个 XHS 账号出现相同消息 ID → 各自扫描/导入 → 每个账号仅在自己的会话集合内去重。
3. 给定运营人员打开“导入真实消息” → 表单出现 → 风险默认值是待判定；人工选择低风险才记录 low。
4. 给定同账号手动录入已存在的平台消息 ID → 确认导入 → 打开既有会话，列表数量不增加；无 ID 输入仍可供人工处理。
5. 任一扫描、导入或 UI 状态检查 → 结果 → 没有真实平台浏览器、消息、发布或发送写操作。

## allowed_paths

`apps/web-console/src/index.html`、`apps/web-console/src/assets/xhs-inbox-controls.js`、`tests/unit/support/test_xhs_inbox_import.py`、`tests/integration/test_xhs_inbox_import_ui.py`、`docs/tasks/BROWSER-S01.md`、`docs/evidence/browser-s01.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。

## 验证

- Node 单元回归：稳定 ID 校验、账号范围去重、批次去重、无 ID/非法 ID/空正文跳过。
- Playwright 合成 UI 回归：默认风险待判定、同账号手动重复 ID 不增建会话、收件箱能力文案准确、没有外部网络请求。
- 运行相关 XHS inbox 单测/集成测试、Node 语法、任务卡 precision、registry refs 与 `git diff --check`。
- 仅使用合成账号、合成状态与模拟 HTTP 路由；不启动真实平台浏览器，不读取账号凭证，不发送消息或执行发布。

## 验收边界

本项不验证小红书真实消息页结构、消息 ID 稳定性或账号风控表现。即使一次性扫描在合成测试通过，能力仍保持未验收；生产页面/权限只能通过后续明确的人工、小流量验收记录升级。跨平台客服接入、知识证据、持久化与人工接管分别由 S02–S05 处理。

## 实际完成与验证

- 新增 `apps/web-console/src/assets/xhs-inbox-controls.js`，对扫描快照中的正文和平台 ID 做严格校验；扫描导入按账号 + 平台消息 ID 去重，并在同一批次内消除重复；输出扫描、导入、重复、跳过计数。
- `openXhsBrowser()` 只把有有效稳定 ID 的扫描行加入会话。无正文、无 ID 或 ID 格式非法的扫描行被跳过，并提示人工从官方后台核对/导入。
- 当前跨平台手动导入处理器按账号 + ID 查重。同账号重复会打开已有会话；不同账号可保存相同 ID。默认风险仍是待判定；无 ID 会话不能进入已有稳定 ID 回复路径。
- 收件箱文案已明确一次性读取尚未通过真实页面验收、不会后台持续扫描；小红书账号入口改为“打开消息页并尝试读取”，另显示列表读取未验收提示。保留 `manual_import` 能力声明。
- 定向命令 `python -m pytest tests/unit/support/test_xhs_inbox_import.py tests/integration/test_xhs_inbox_import_ui.py tests/integration/test_xhs_inbox_operator.py tests/integration/test_xhs_inbox_navigation.py tests/integration/test_local_draft_api.py::test_xhs_capabilities_separate_login_from_publish_and_inbox tests/integration/test_local_draft_api.py::test_xhs_capabilities_reflect_browser_submit_opt_in -q`：17 passed，1 项既有 Starlette/AnyIO 弃用警告。
- `node --check apps/web-console/src/assets/xhs-inbox-controls.js` 通过；task precision `scoped=1 precise=1 gaps=0`；`git diff --check` 通过（仅显示仓库已有 CRLF 行尾提示）。
- 所有验证使用合成状态和模拟路由，无真实平台网络请求或浏览器会话；未发送消息、未发布内容、未修改平台 API/发送守卫/账号风控策略。
