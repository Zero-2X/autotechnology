# BROWSER-U02 — 整理导航与任务入口

状态：done（本地导航、隔离页面验收）。Owner：team/web-console。依赖：BROWSER-U01。证据：docs/evidence/browser-u02.md。导航说明：docs/workspace-navigation.md。

## 实现规格

保留六个主入口：工作台、内容库、发布队列、评论与私信、账号、设置。主导航使用明确 nav landmark；任务与排期从设置中的隐藏入口提升到统一“任务与工具”对话框，桌面侧栏和手机顶栏均可打开。对话框提供待审核内容、发布恢复、账号健康、运营规则、备份等只导航入口，保持现有任务按钮 ID/事件和生产权限。

新增唯一 workspace-navigation 协调器，核心 showView 通过它切换页面，移除 workspace-design 的重复 showView 包装和导航重排；已有 data-go/data-work-nav 等入口沿用 showView 或同一协调器。路由仅允许固定 #/view[/section]，不把 hash 拼接成选择器，不执行 URL 中的动作。支持直接打开、刷新、前进/后退、当前位置及 document.title；未知路由归一到工作台，不跳外站。

内容、发布、账号、客服、设置提供少量上下文入口：内容全部/待审核、发布队列/恢复、账号列表/健康、自动回复/人工处理、常用设置/运营规则/知识/备份。复用现有筛选及折叠区，路由只定位、打开折叠和聚焦，不执行审核、发布、扫描、回复或更改业务设置。内容状态筛选有固定子路由，前后退恢复筛选；保留搜索文字。编辑弹窗打开时路由切换不关闭或重建弹窗，不抢走编辑焦点。

账号“当前路径”文案按现有浏览器/人工流程表达，移除该投影中暗示正使用平台发布 API 的旧兜底文案；不修改后端发布、平台能力元数据或已有浏览器流程。手机保持六个底部入口，“更多”在顶栏，工具对话框支持 Esc、键盘焦点和返回原入口。

allowed_paths：apps/web-console/src/index.html、apps/web-console/src/assets/workspace-navigation.js、apps/web-console/src/assets/workspace-navigation.css、apps/web-console/src/assets/workspace-design.js、apps/web-console/src/assets/workspace-design.css、apps/web-console/src/assets/publishing-queue.js、tests/integration/test_workspace_navigation_ui.py、docs/workspace-navigation.md、docs/tasks/BROWSER-U02.md、docs/evidence/browser-u02.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/repo-inventory.md。

契约：只新增固定 UI hash 路由、window.__workspaceNavigation.go 和 workspace:navigate 只读页面激活事件（detail.view/route），不增加 API 或业务字段；试点和发布队列用事件刷新原只读数据，保留旧 showView(view) 调用方式及现有业务按钮。导航状态不写入业务快照，不在 URL 存账号、正文、凭据或发布命令。界面基础使用 U01 变量。

## Given–When–Then

1. 任意主页面 → 打开任务与工具 → 任务/排期/待审核/恢复/健康均可直达，面包屑、当前入口、标题与目标一致。
2. 直接打开合法子路由/刷新/前进后退 → 渲染 → 目标视图和筛选正确，折叠祖先打开；非法路由只回到工作台，不执行动态选择器或外部操作。
3. 内容筛选与旧快捷入口 → 切换 → 同一协调器更新 hash，筛选返回一致，搜索文字保留。
4. 编辑弹窗已有未保存文字 → 通过历史切换路由 → 弹窗和文字保留，不聚焦背景控件或隐式保存。
5. 桌面和 390px 窄屏 → 键盘/点击导航 → 六个主要入口可读，工具对话框无横向溢出，Esc 关闭并返回触发点。
6. 使用所有导航入口 → 查看请求 → 不调用 browser:open、发布、扫描、回复、审批确认；只允许既有假初始化/只读查询，测试不连接真实服务。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-U02 --strict
python -m pytest tests/integration/test_workspace_navigation_ui.py tests/integration/test_design_tokens_ui.py tests/integration/test_browser_recovery_ui.py tests/integration/test_account_health_ui.py tests/integration/test_console_auth_ui.py -q

使用完整本地页面、合成状态和拦截全部请求的 Chromium 进行导航/历史/焦点/弹窗保留及桌面/手机截图验收；不启动后台、不读取真实账号或执行实际平台操作。

## 回滚

恢复本项导航代码、静态 HTML 和样式；业务数据和服务接口未变。旧页面不认识新 hash 时可清除 fragment 回到原工作台，禁止把 URL 当作重放发布动作的命令。保留历史验收证据。
