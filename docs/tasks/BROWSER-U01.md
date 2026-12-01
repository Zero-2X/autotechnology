# BROWSER-U01 — 统一设计变量

状态：done（本地视觉基础、隔离页面验收）。Owner：team/web-console。依赖：BROWSER-A12。证据：docs/evidence/browser-u01.md。设计说明：docs/design-system.md。

## 实现规格

将现有多层 :root 颜色定义收敛到 assets/design-tokens.css，定义语义色、字体层级、间距、圆角、阴影、控件尺寸和动效时长。保留旧 --ink/--line/--blue 等别名，避免一次重写全部页面；新版主控件、登录、账号健康、发布恢复和能力清单采用共同变量。旧页面和更深层 DOM 迁移留给 U09，不在本项整理导航或改业务状态。

视觉方向：白色主内容、轻暖灰侧栏、近黑主要操作；成功/警告/危险保留易区分的语义色。正文 14px、阅读区 16px、新版公共控件辅助文字最小 12px，标题和分区有统一层级；统一控件边框、44px 标准高度、圆角和留白，减少各模块独立灰色与字号。使用系统字体，不引入字体/CDN 请求，不生成图片。

改造现有 product-finish 层而非继续追加一整层覆盖样式；移除已有重复 :root 调色。公共 focus-visible 有清楚边界，减少动画偏好生效；操作状态仍同时用文字说明。保持现有按钮 ID、事件、账号、发布及回复规则。

allowed_paths：apps/web-console/src/assets/design-tokens.css、apps/web-console/src/assets/product-finish.css、apps/web-console/src/assets/workspace-design.css、apps/web-console/src/assets/console-auth.css、apps/web-console/src/assets/account-health.css、apps/web-console/src/assets/browser-recovery.css、apps/web-console/src/assets/platform-capabilities.css、apps/web-console/src/index.html、tests/integration/test_design_tokens_ui.py、docs/design-system.md、docs/tasks/BROWSER-U01.md、docs/evidence/browser-u01.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/repo-inventory.md。

契约：无 API/业务数据/数据库变更；design-tokens.css 是唯一新版 token 定义，旧别名保持兼容。A12 文件哈希保留当时验收快照，不回写历史证据。

## Given–When–Then

1. 旧页面与新安全控件混用 → 加载完整本机页面 → 公共颜色、字号、控件高度及边界一致，原按钮仍可导航/聚焦。
2. 桌面与 390px 窄屏 → 查看工作台、账号页及登录表单 → 无页面横向溢出，按钮和长文案可读。
3. 键盘聚焦及减少动画偏好 → 控件操作 → 焦点可见，动效按偏好禁用；状态有文字而非仅颜色。
4. 语义变量临时变化 → 查看主要操作及登录控件 → 共同变量生效，无新增远程字体/图片请求；不调用真实平台。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-U01 --strict
python -m pytest tests/integration/test_design_tokens_ui.py tests/integration/test_account_health_ui.py tests/integration/test_browser_recovery_ui.py tests/integration/test_console_auth_ui.py -q

完整页面用隔离 Chromium 路由供应本地静态代码和合成 API 数据，拦截所有外部请求；保存桌面/窄屏截图并目视核对。视觉修改只做有意义的浏览器验收，不建立逐条镜像 CSS 的单元测试。

## 回滚

恢复本项 CSS 和 head 引用，不改变业务数据；原 token 别名保留兼容。旧缓存页面与新资源混用时刷新同一版本静态资源；不启停用户服务。
