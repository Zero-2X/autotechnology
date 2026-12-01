# BROWSER-U10 — 响应式和可访问性

状态：done（主要页面五种视口、键盘/弹窗/命名/触屏/状态与动效隔离验收通过）。依赖：U01/U02/U07–U09。

## 实施前审计

合成服务下检查 9 个页面、320/390/768/1440px：初始页面无整页溢出；发现 16 类未关联标签的控件，部分可见按钮/折叠标题高度不足 32px。原生导航 dialog 已有浏览器焦点行为；普通业务模态框缺少统一焦点循环、背景隔离、标题关联和关闭后焦点恢复。U01 已有减少动效变量，U10 继续验证实际效果。

## 实现规格

1. 为主内容建立可聚焦的跳过导航入口，保留页面主标题定位；输入和按钮具有可见键盘焦点。
2. 关联现有单字段标签与 input/select/textarea，补齐任务搜索/筛选等没有可见标签的控件名称；不根据 placeholder 猜测标签，不更改字段值或保存规则。
3. 普通、动态创建和嵌套业务弹窗具备可识别标题；打开后焦点进入当前最上层对话框，Tab/Shift+Tab 循环；关闭后返回有效触发入口。Esc 使用原关闭处理器；登录框不可通过 Esc 绕过。
4. 弹窗打开时隔离后台界面；保留身份模块已有的 inert 所有权，不能在登录失效时解锁后台。原生 dialog 的浏览器行为继续有效。
5. 密集桌面按钮至少 36px；窄屏/粗指针主要交互至少 44px，输入字号至少 16px；不截断长名称、长 ID 或主操作。
6. 320/390/768/1024/1440px 下验证主页面与展开组件；表格可在独立、可聚焦、命名的区域内横向滚动；普通页面不整页横向滚动。弹窗、JSON、编辑表单和底部导航不遮住末尾操作。
7. Toast 作为礼貌实时状态通知；减少动效偏好下动画/过渡不持续播放；指定语义文字/状态颜色满足正常文字对比度要求。
8. 视图投影、命名、焦点与样式变更不得触发平台动作或改变发布/客服授权。

## Given–When–Then

1. 给定只用键盘的用户 → 从跳过导航进入工作区 → 主内容获得焦点，按钮焦点清楚。
2. 给定主要页面/生成与编辑表单 → 检查可见控件 → 都有关联 label 或明确名称，字段值保持。
3. 给定普通/动态/嵌套/原生对话框 → 打开、Tab、反向 Tab、Esc/关闭 → 焦点留在最上层并在关闭后恢复；登录锁不被绕过。
4. 给定窄屏、长文案与展开的卡片/账号表格 → 操作 → 触屏控件足够大，横向滚动限制在表格区域。
5. 给定减少动画偏好或状态通知 → 展示 → 无持续动效，状态通知可被辅助技术感知。

## allowed_paths

`apps/web-console/src/index.html`、`apps/web-console/src/assets/workspace-accessibility.js`、`apps/web-console/src/assets/workspace-accessibility.css`、`tests/integration/test_workspace_accessibility_ui.py`、`docs/tasks/BROWSER-U10.md`、`docs/evidence/browser-u10-audit.md`、`docs/design-system.md`、`docs/browser-development-plan.md`、`docs/task-registry-browser.yaml`。

主 landmark 修正补充路径：`apps/web-console/src/assets/content-editor-page.js`（编辑区内层 main 改为普通容器）。

## 验证与回滚

静态脚本/资源/registry/precision/refs、前端构建、合成服务 Chromium 五种视口及键盘/标签/焦点/身份锁/减少动效回归。真实辅助设备和真实平台动作不用于本次本地验收。回滚时移除新模块及对应入口属性；业务处理器无需迁移。
