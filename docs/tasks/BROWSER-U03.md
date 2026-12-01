# BROWSER-U03 — 待办异常优先的首页

状态：done（异常优先顺序/准确计数、已处理排除、七入口只导航、空态创建/预览、加载及桌面/390px验收通过）。依赖：U01 设计变量、U02 导航协调器。范围仅限首页展示与导航，不改变账号、内容、客服或发布状态。

## 实施前审计

- 当前 `workspace-design.js` 已将旧首页隐藏并挂载简约首页，但首页主次是“继续制作内容”和近期内容；账号、发布和客服数字是总量，不能指出最急的异常。
- 当前内容队列仅统计 `ready/submitted`，忽略 `deliveries` 中的 `failed`、`outcome_unknown` 和 `verification_required` 等需要回查的结果。
- 客服待处理按 `status !== 'done'` 计数，会把 `verified` 计入未完成，并且不区分待核实发送、转人工和普通新消息。
- 首页没有显示全局紧急停止、账号待登录/待检查、待审核内容和未完成运营任务；旧 HTML 存在虚构固定平台连接态，但已被当前样式隐藏，不应恢复到新首页。
- `#calmHome` 由 `workspace-design.js` 根据后台状态渲染；可以在该模块派生只读队列，保留现有导航、内容预览和平台浏览器发布路径。

## 实现规格

1. 在首页顶部展示动态“现在需要处理”队列，优先级依次为全局紧急停止、需要平台回查/失败的发布结果、账号未就绪、客服待核实或人工处理、待审核内容、未完成任务。
2. 所有计数只从当前 `state` 读取：完成/已核实内容不计入阻塞；客服 `done/verified` 不计入待处理；`sent_unverified`、`escalated`、`human_owned` 单独说明。
3. 每一行提供准确数量、简短状态说明和只导航的入口；打开发布/账号/客服页面不自动执行发布、扫描、回复、登录或审批。
4. 没有需要优先处理的项目时显示平静的空状态，并保留继续创作与最近内容入口。后台尚未载入时显示加载状态，不显示示例统计。
5. 首页继续采用克制的留白、单一层级和轻量状态色，适配桌面与窄屏；保留内容预览和现有浏览器发布行为。

## Given–When–Then

1. 给定紧急停止、发布失败/结果未知/待回查、账号未就绪和客服人工队列 → 打开工作台 → 按规定优先级显示实际状态与数量，点击只导航到对应工作区。
2. 给定客服 `done/verified` 和已完成内容 → 渲染待办 → 不把它们计入未完成数量。
3. 给定无待优先处理事项 → 渲染工作台 → 显示空状态，继续创作和最近内容入口仍可用。
4. 给定后台状态未加载 → 打开工作台 → 显示加载态，不显示 seed 示例数字。
5. 使用首页所有队列入口 → 检查行为 → 不发出平台发布、登录、消息扫描、回复或审批写操作。

## allowed_paths

`apps/web-console/src/assets/workspace-design.js`、`apps/web-console/src/assets/workspace-design.css`、`docs/tasks/BROWSER-U03.md`、`docs/evidence/browser-u03-audit.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。

补充验收路径：`docs/evidence/browser-u03-u06-acceptance.md`、`tests/integration/test_workspace_ui_acceptance.py`、`tests/integration/test_workspace_navigation_ui.py`。

## 验证

- 静态检查：首页状态聚合 JavaScript 语法、任务卡 precision、registry JSON 和差异空白。
- 隔离页面验收：桌面/窄屏、异常排序、清空状态、加载态及每个入口只导航不触发平台动作。本轮按用户“整体检查 bug 后继续”的要求运行合成服务专项回归。

## 验收边界

本项只把当前工作区已有状态汇总为首页只读行动队列。账号真实登录、平台任务真实回执和客服实际处理仍以平台和后端记录为准；不以首页计数替代运营核实。
