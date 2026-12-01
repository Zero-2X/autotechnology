# 工作区导航与任务入口

BROWSER-U02。六个主入口为工作台、内容库、发布队列、评论与私信、账号、设置。桌面侧栏的“任务与工具”和手机顶栏的“更多”打开同一个工具对话框，可直达运营任务、排期、审核、异常恢复和常用管理区。手机保留六个底部入口。

## 可收藏的路径

路径写在当前页面的 URL fragment 中；不更换服务地址，不保存账号、正文或凭据，也不表示操作授权。

|Hash|目标|
|---|---|
|#/overview|工作台|
|#/content|全部内容|
|#/content/draft、review、ready、submitted、published|对应内容状态；每个状态是独立子路径，如 #/content/review|
|#/publishing|发布队列|
|#/publishing/recovery|原任务恢复面板|
|#/accounts|账号列表|
|#/accounts/health|账号健康与停止|
|#/inbox|自动回复工作区|
|#/inbox/manual|人工处理折叠区|
|#/tasks|运营任务|
|#/pilot|试点与排期|
|#/settings|常用设置|
|#/settings/operations|运营规则，打开所需折叠祖先|
|#/settings/knowledge|知识与试答|
|#/settings/backup|业务导入导出卡片|

直接打开、刷新、前进和后退均按固定路径恢复页面/内容状态筛选。未知路径回到工作台，不把 hash 拼成选择器，不跟随任意外站。内容搜索文字保留在当前页面，刷新后不从 URL 恢复搜索词。

上下文入口复用已有控件和区块；切换只定位、打开折叠和聚焦。它不会审核、打开平台浏览器、查询平台消息、发布、回复、确认回执或切换自动化规则。查看试点和发布队列会刷新已有本机只读数据；平台动作仍通过原业务按钮及 A09/A11 的服务端检查。

## 维护约定

`window.showView(view)` 保持兼容，委托 `window.__workspaceNavigation.go(route)`；底层 renderWorkspaceView 只负责原视图渲染。workspace-design 不再重排导航或重复包裹 showView。新增页面入口应登记到 workspace-navigation 的固定 routes/context，保留同一导航协调器。

页面激活后发出 `workspace:navigate`，detail 为 `{view,route}`。订阅者只刷新本机只读数据和界面投影，不应在事件中启动发布/扫描/回复 Worker。当前试点及发布队列已迁移到该事件，避免仅监听某一个旧按钮导致直达链接不刷新。

原编辑弹窗打开时，历史导航不关闭、重建或隐式保存弹窗，也不把焦点移到背景。普通切换聚焦页面标题或目标折叠摘要。工具使用原生 dialog，Esc 关闭并回到触发按钮；选择目标后焦点转到工作区。

所有角色都可查看已授权的工作区入口；导航不是权限边界，真实读写仍由服务端执行。新工具样式针对原任务按钮的旧全局隐藏/零间距规则做组件内约束；旧 DOM 的全面迁移仍留给 U09。

回滚静态代码时可以清除 hash 使用旧页面；路由不能当作可重放的业务命令。本项不启停真实服务，不更改任何平台发布方式。
