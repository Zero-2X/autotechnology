# BROWSER-A09 本地验收证据

日期：2026-11-02。范围：本机控制台身份、角色权限、状态保存边界及登录组件。没有创建真实用户，没有读写真实身份库，没有启停用户原有服务或执行真实平台发布、回复。

## 完成内容

- 新增 IAM SQLite v1 建表 SQL、用户管理 CLI、加盐密码摘要、8 小时会话摘要、登录限流和身份审计。角色、密码或状态更改及注销撤销旧会话；保留至少一个启用的 owner。
- production 强制认证；开发兼容模式保持原行为，可显式开启相同认证。启动快照新增 authentication_required 与 web_origin，端口复用会比较这些字段。
- 浏览器 Cookie 为 HttpOnly/SameSite，修改请求独立校验 CSRF 与 Origin。只允许配置的网页 Origin 携带凭据读取后台。伪造身份头被替换为服务端会话身份。
- 复用五种角色，对内容、审批、账号运营、评论、发布和管理员操作分别授权；未知修改路由仅 owner。原浏览器发布路径和运营策略仍生效。
- 整份 console/state 在既有写锁及 revision 检查内执行差异授权，防止编辑夹带审批和发布记录、审核者修改正文或知识；服务端写入审核人，编辑撤销旧审批。并发旧 revision 仍返回 409。
- 登录页、当前身份、退出和失效锁定接入网页。会话不写 localStorage；同一用户会话失效后重新登录保留未提交编辑，不自动重放写请求。不同身份重新载入数据。
- 评论 Worker 改为调用与 HTTP 接口相同的本机回复服务，保留知识、质量和风险逻辑，无匿名 HTTP 豁免或用户会话借用。

## 验证命令与结果

```powershell
python -m pytest tests/unit/iam/test_console_auth.py tests/unit/iam/test_console_permissions.py tests/integration/test_console_auth_api.py tests/integration/test_workflow_runtime.py tests/integration/test_workflow_launcher.py tests/unit/operations/test_runtime.py tests/integration/test_console_startup.py tests/integration/test_console_api_recovery.py tests/integration/test_support_account_context.py tests/integration/test_support_reply_quality.py tests/integration/test_douyin_comment_jobs.py tests/unit/test_douyin_comments.py tests/unit/test_comment_worker_diagnostics.py tests/integration/test_platform_browser_api.py tests/integration/test_operations_policy_api.py tests/integration/test_browser_job_binding.py -q
```

151 passed，75.53 秒；仅既有 Starlette/AnyIO 弃用提示。全部账号、密码、Cookie、角色、浏览器与 HTTP 服务均为临时合成对象。原浏览器发布、运营规则、状态并发和客服生成回归通过。

补充未知同前缀路由、审核者知识修改、登录连接超时和会话契约检查后：

```powershell
python -m pytest tests/unit/iam/test_console_permissions.py tests/integration/test_console_auth_api.py tests/integration/test_console_auth_ui.py -q
```

49 passed，14.43 秒。最后增加关联日志身份不能由 X-Actor-Id/X-Org-Id 冒充的专项检查：1 passed，3.20 秒。

真实 Chromium 隔离组件测试覆盖登录、Cookie/CSRF 携带、跨目标不附带凭据、注销、会话失效停止请求和同用户重新登录保留当前编辑。所有网页与 API 都由测试路由返回合成数据，不访问真实平台。

已查看桌面与 390px 窄屏截图，表单、按钮、错误区域无溢出：

- `.local/quality-pilot/browser-a09/pytest/test_login_cookie_csrf_logout_0/login-desktop.png`
- `.local/quality-pilot/browser-a09/pytest/test_login_cookie_csrf_logout_0/login-mobile.png`

Python 编译、JS 语法、网页构建与 diff 空白检查通过；构建目录 `.local/browser-a09-build`。任务卡、计划一致性、引用及 OpenAPI 门禁通过；原计划迁移缺项及 OpenAPI catalog_missing=37、反向缺项=11 基线未改变。最终重建代码清点报告并校验。

## 源文件 SHA-256

|文件|SHA-256|
|---|---|
|modules/iam/domain/console_permissions.py|0640719dc8e486404955c2da9124e3fd3305a64c7bb83c17a9b0c038df298d93|
|modules/iam/infrastructure/console_auth.py|5579ac1a9f49513c4ef732f68bdb986c6d5579505c3d710d6abc0470b6256e0d|
|modules/iam/infrastructure/console_auth_v1.sql|9d09e98bc0bf3b85c7ca6ba2dcc413face144a7b246a4f9c24ecb7e738c3e72b|
|apps/api/console_auth.py|7625560c7fc561e34fedfdd9e8fa72e5711aa9f12add887c60c3e4fa81ac4eaa|
|apps/api/main.py|e14c7d2d816d32914804b7b5a94f85c27aa8e82a3ebf0904f773b29153ac9aa4|
|modules/operations/runtime.py|44984d97edd29a4c4b93a2d4ec80ea12e5eb18ce20a55b8ad8c32b8ee9f072f7|
|scripts/manage-console-users.py|2242dfe1cde59364aaa7563b71b7f2c226e9c5ed5210fe910a211c0f6c682a4c|
|scripts/start-workflow.ps1|663e9cb3c3e24702043f422b59981186d1f397a5973908ca5c69ddd420e0c457|
|modules/support/reply_service.py|39e0eb9207a81541cb75e59c2b78260e505f8db72315ea530ebf099232c595df|
|scripts/douyin-comment-worker.py|cfd9ed5e81928c935dc83dfb1d78b3f224ff101156733f653f40febbf5576d24|
|apps/web-console/src/assets/console-auth.js|e4b198e94dadc4bf332ae65b9d70aa09d60bc1a7270105802430f0125df273bb|
|apps/web-console/src/assets/console-auth.css|1e336bd3335064e09a557b1ba9090d442d90784072ab1ce9a57219926fc045c0|
|apps/web-console/src/index.html|6c15e3aa5164b77e709e03210b7576070d7b5b1d0aae8da860eb2b4efa5e7464|

## 验收边界

此项完成本机身份和权限实现，未宣称真实部署、远程 HTTPS、SSO/MFA、平台账号身份或发布结果验收。首次运行由本机维护者通过 CLI 输入自己的密码；没有默认真实账号。角色撤销针对新 HTTP 请求，不等同于取消已授权排队或已提交的任务。

审批版本与任务正文的完整绑定仍由 C11 完善，恢复已审批备份由 A12 完善。网页其余设计清单继续按 U 系列执行，本次截图仅验证登录组件。完整目标仍有后续任务，未将 A09 子项当作整个项目已完成。
