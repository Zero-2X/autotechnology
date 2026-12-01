# BROWSER-A09 — 后台身份与角色权限

状态：done（本机实现与隔离验证，未创建真实身份或部署）。Owner：team/iam。依赖：BROWSER-A08。

## 实现规格

复用 owner/editor/reviewer/operator/viewer 角色语义，给本机控制台增加真实服务端身份边界。生产模式强制认证；开发默认保持现有兼容行为，可显式开启同一认证。身份由本机管理命令创建，不提供匿名注册或相信 X-Actor-Id/X-Role 请求头。测试仅使用临时合成凭据。

本机 SQLite 保存带随机盐的慢密码摘要、会话摘要、身份状态、角色及必要审计；会话有期限，注销、改密码、改角色、停用立即撤销。登录限流，通用失败提示；不存明文密码或会话令牌。Cookie 使用 HttpOnly/SameSite，修改请求校验会话派生 CSRF 与允许的 Origin。本机 HTTP 回环部署不宣称 HTTPS 公网验收。

服务端按操作区分读、编辑、审核、运营、发布及管理员设置；未知修改接口默认仅 owner，开发身份接口在认证运行时不可匿名绕过。整份 console/state 在原写锁和 revision 检查内进行差异授权：编辑不能伪造审批、发布事实或运营权限，审核者不能借审批修改正文，实际审核人由服务器记入。编辑已审批内容撤销审批。审批和发布路径保持浏览器实现。

网页增加登录、当前身份和注销入口，凭据不写入 localStorage；所有 API 请求携带会话及必要 CSRF，失效后停止业务请求并显示登录。角色提示不替代后端判断。后台评论生成调用仍有独立受限身份或本地调用路径，不能因认证接入而静默丢失现有能力。

allowed_paths：modules/iam/domain/console_permissions.py、modules/iam/infrastructure/__init__.py、modules/iam/infrastructure/console_auth.py、modules/iam/infrastructure/console_auth_v1.sql、apps/api/console_auth.py、apps/api/main.py、modules/operations/runtime.py、scripts/manage-console-users.py、scripts/start-workflow.ps1、scripts/start-workflow-production.ps1、scripts/douyin-comment-worker.py、modules/support/reply_service.py、adapters/douyin/comment_jobs.py、apps/web-console/src/index.html、apps/web-console/src/assets/console-auth.js、apps/web-console/src/assets/console-auth.css、packages/contracts/jsonschema/console-auth.schema.json、packages/contracts/jsonschema/workflow-runtime.schema.json、tests/unit/iam/test_console_auth.py、tests/unit/iam/test_console_permissions.py、tests/integration/test_console_auth_api.py、tests/integration/test_console_auth_ui.py、tests/integration/test_workflow_runtime.py、tests/integration/test_workflow_launcher.py、tests/integration/test_console_startup.py、tests/integration/test_douyin_comment_jobs.py、docs/runbooks/workflow-production.md、docs/runbooks/console-identities.md、docs/tasks/BROWSER-A09.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/evidence/browser-a09.md、docs/repo-inventory.md。

契约：console-auth.schema.json；本机 IAM SQLite 版本 1 的真实建表 SQL console_auth_v1.sql，保留既有合成 IAM 和业务数据库，不替换平台账号或浏览器会话。已有 console/state revision 和发布事实仍有效。

## Given–When–Then

1. 未登录或伪造身份头 → 生产读写业务接口 → 401，无业务副作用；启动诊断只公开最小健康与配置。
2. editor → 编辑内容 → 成功并撤销旧审批；夹带审批、发布事实或管理员设置 → 403。
3. reviewer → 仅审核 → 成功、服务端记录审核身份；夹带正文修改 → 403。
4. operator → 经原审批和运营规则后发布 → 保留浏览器路径；viewer/普通 editor 调同接口 → 403 且不启动 worker。
5. 会话到期、注销、角色更改、停用 → 再用旧 Cookie → 401；缺失 CSRF 或不允许的 Origin → 拒绝修改。
6. 编辑并发 revision 已变化 → 保存 → 409，不覆盖当前审批、正文或投递事实。
7. 登录及限流审计 → 检查存储、响应与日志 → 不含密码明文、原始会话令牌。
8. 控制台登录、注销和过期 → 隔离浏览器测试 → 页面可使用对应权限，凭据不落浏览器持久存储。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A09 --strict
python -m pytest tests/unit/iam/test_console_auth.py tests/unit/iam/test_console_permissions.py tests/integration/test_console_auth_api.py tests/integration/test_console_auth_ui.py -q

另回归生产启动、控制台 revision、审批、浏览器发布和评论 Worker。测试不连接真实平台、不创建真实用户、不启停用户服务。

执行结果：151 项回归通过，49 项补充权限/网页测试通过，最终身份关联专项 1 项通过。证据见 docs/evidence/browser-a09.md；首次配置与角色说明见 docs/runbooks/console-identities.md。

## 回滚

停止本工作区服务后恢复前一版本；保留 IAM 数据库和业务事实，不删除真实身份或会话文件。旧版本缺少认证，回滚前保持回环绑定并关闭自动运营，不能将回滚结果称作权限有效。未知发布结果继续回查，不能重发。
