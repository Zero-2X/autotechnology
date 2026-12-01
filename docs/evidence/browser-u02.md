# BROWSER-U02 本地验收证据

日期：2026-11-02。范围：主导航、任务工具、上下文入口、固定 hash 路由与原页面读取联动。保留浏览器发布流程，没有启停用户服务或访问真实平台。

## 完成内容

- 六个主入口放入明确的主导航 landmark。桌面“任务与工具”及手机“更多”打开同一原生 dialog，运营任务和排期从设置中的隐藏入口提升；工具也能直达审核、发布恢复、账号健康、运营规则及备份。
- 唯一导航协调器处理固定 hash、直接打开、刷新、前后退、面包屑、当前入口和页面标题。旧 showView 及 data-go/data-work-nav 等调用继续兼容，移除 workspace-design 的重复包装与导航重排。
- 内容、发布、账号、客服、设置增加上下文入口，复用原筛选和折叠；固定子路由不携带业务内容。非法/原型名称/编码注入路径只回到工作台。
- 打开编辑弹窗后改变历史路径仍保留未保存文字和编辑焦点。工具支持 Esc 与原入口焦点恢复，手机底部保持六个入口。
- 试点与发布队列订阅只读激活事件，使直达链接也刷新原本机数据；导航不触发平台动作。当前路径和试点提示按现有浏览器/人工方式表达，不新增平台发布 API。

## 可重放验证

```powershell
python -m pytest tests/integration/test_workspace_navigation_ui.py tests/integration/test_design_tokens_ui.py tests/integration/test_browser_recovery_ui.py tests/integration/test_account_health_ui.py tests/integration/test_console_auth_ui.py -q --tb=short
```

最终 9 passed，57.24 秒。新增完整页面导航测试覆盖路由/内容筛选、历史前后退、刷新、任务/排期列表、折叠定位、旧知识快捷入口、非法路径、未保存编辑文字、键盘和窄屏。试点接口返回合成计划，验证进入排期会重新 GET 原计划列表。

所有浏览器请求均被隔离路由拦截；只允许 GET/HEAD 及既有合成初始化 guard/state POST/PUT，没有 browser:open、发布、扫描、回复或审批确认。没有真实凭据读取、数据库连接或平台操作。

浏览器测试发现并修复旧全局规则隐藏任务按钮文字、清除手机任务行间距的问题；组件内恢复文字和自适应行高，并验证可见性与真实几何尺寸。早期筛选测试夹具的 ready 内容缺少审批，按既有迁移正确进入 review；已补齐合成审批，未放宽迁移规则。

已查看桌面及 390px 截图，工具入口可读、无页面/对话框横向溢出：

- `.local/quality-pilot/browser-u02/tools-desktop.png`
- `.local/quality-pilot/browser-u02/tools-mobile.png`
- `.local/quality-pilot/browser-u02/content-desktop.png`
- `.local/quality-pilot/browser-u02/health-mobile.png`

Node 语法、网页构建 `.local/browser-u02-build`、diff 空白及精确任务卡检查通过。计划、引用、OpenAPI 门禁沿用原基线通过：仍有计划内迁移缺项，OpenAPI catalog_missing=37、反向缺项=11；本项无 API 变更。收尾重建并检查代码清点。

## 源文件 SHA-256

|文件|SHA-256|
|---|---|
|apps/web-console/src/assets/workspace-navigation.js|f6b6eee6dfc8da8c2a20c7547738ebb477df0977fd0e075797c4d82d4e854e84|
|apps/web-console/src/assets/workspace-navigation.css|8eae2d07749dce9ccd8f8fe82dbdf376dce85f519aed0bf7526b451cb2bb5432|
|apps/web-console/src/assets/workspace-design.js|8f89281bad615d72fc092d76864f31bfa75bfeb551cea5639956154c33666af8|
|apps/web-console/src/assets/workspace-design.css|df0e5abd761da358873e637e6a48063fa4daf311891066737b484dc132497c46|
|apps/web-console/src/assets/publishing-queue.js|187e4c20912b767edaea5bb9fc0075487496f6278046d7b3675036086bae7f37|
|apps/web-console/src/index.html|c726863e898f2faab5d008e595041e6a63a3152e987d9cf188def513b278d18e|

## 边界

这证明本机导航及合成页面联动，不是生产部署或平台实际页面验收。导航不会撤销编辑，但没有代替 U05 的独立编辑页或 U09/U10 的全面组件/可访问性改造。内容搜索不写 URL，刷新后不保证保留搜索文本；业务设置和权限未因路由而改变。新旧静态资源需同版本加载，历史 U01 哈希保留当时验收快照。
