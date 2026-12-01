# 控制台身份与权限

BROWSER-A09 为当前本机工作台接入持久化登录与角色控制。它管理的是工作台使用者，不是小红书、抖音等平台账号，也不会替换已有浏览器登录资料。

## 首次配置

在工作区终端创建第一个管理员：

```powershell
python scripts/manage-console-users.py create owner --roles owner
```

按终端提示输入并确认 15–128 个字符的密码，输入不会回显。不要把密码放进命令行、聊天、截图或配置文件。代码交付和测试不会为你生成默认真实密码，也没有匿名注册入口。

完成后按 `workflow-production.md` 启动完整工作流。打开启动器给出的 127.0.0.1 网页地址，使用控制台用户名和密码登录。生产模式强制认证，设置 `WORKFLOW_AUTH_REQUIRED=0` 也不能关闭。开发模式保持原兼容行为，需要测试认证时可在启动前设置：

```powershell
$env:WORKFLOW_AUTH_REQUIRED = '1'
.\scripts\start-workflow.ps1 -Mode development
```

启动器固定唯一网页 Origin，自定义端口也会传入后台；不能混用 localhost 和 127.0.0.1，或从另一个网页端口绕过该配置。`-CheckOnly` 显示 authentication_required 和 web_origin，不创建用户或读取密码。

## 用户管理

```powershell
python scripts/manage-console-users.py create writer --roles editor
python scripts/manage-console-users.py create reviewer --roles reviewer
python scripts/manage-console-users.py create operator --roles operator
python scripts/manage-console-users.py create observer --roles viewer
python scripts/manage-console-users.py list
python scripts/manage-console-users.py roles writer --roles editor reviewer
python scripts/manage-console-users.py password writer
python scripts/manage-console-users.py disable writer
python scripts/manage-console-users.py enable writer
```

改密码、改角色、停用和重新启用都会撤销该用户原来的所有会话。至少保留一个启用的 owner；删除最后管理员角色或停用最后管理员会被拒绝。用户名区分规则统一为小写，允许 3–64 个字母、数字、点、下划线和连字符。

会话撤销阻止该用户发起新请求，不会自动撤销已经授权排队或已经提交的平台任务；这些任务仍按队列和运营策略处理，需要停止时使用相应运营控制，不能通过重发来恢复。

管理命令属于本机工作区维护权限，不作为一个公开 HTTP 管理入口。持有操作系统和工作区文件写权限的人仍能修改本机程序或存储；这个边界不等于隔离恶意本机程序。

## 角色边界

|角色|允许的核心操作|
|---|---|
|owner|查看、编辑、审核、发布、运营设置和身份维护|
|editor|查看、生成及修改内容和工作任务；不能审批或执行发布|
|reviewer|查看、记录人工复核；不能借审批修改正文或客服知识|
|operator|查看、编辑、账号运营、评论和原有浏览器发布；不能修改管理员运营策略或授予角色|
|viewer|只读查看，不能保存、审核、发布或运行运营任务|

权限取自服务器会话，不接受 X-Role、X-Actor-Id 等请求头冒充身份。登录者拥有多个角色时合并权限。未知修改接口默认只向 owner 开放。页面显示身份和权限错误，后端仍独立检查每次请求。

`console/state` 不是一个可跳过检查的批量入口。保存时在原有写锁和 revision 校验内比较新旧状态：编辑者不能夹带审批或发布结果；审核者不能顺便修改正文；已审批正文被改动会撤销审批。审核人和审核时间由服务端写入。已有审批或发布事实的内容不能通过整份状态保存删除。导入已审批备份的恢复流程由 A12 继续完善，不能用普通编辑伪造历史审核。

后台评论 Worker 直接调用共享的本机回复生成服务，不借用人的 Cookie、不保存万能 HTTP 令牌，也没有匿名内部调用豁免。原账号知识、质量检查、风险规则与浏览器回复流程保持不变。

## 会话与诊断

会话有效期 8 小时，退出立即撤销。密码、原始会话标识和 CSRF 值不写入 localStorage；会话 Cookie 使用 HttpOnly、SameSite=Strict，HTTPS 请求额外设置 Secure。本机 HTTP 回环模式继续可用，本项没有宣称公网 HTTPS 或企业 SSO/MFA 验收。

修改请求同时校验允许的 Origin 和会话派生 CSRF 值。缺失身份返回 401，无对应权限或校验失败返回 403，工作流 revision 冲突仍返回 409。身份服务不可用时页面停止业务请求，不降级成匿名访问。会话失效后同一个用户重新登录可保留当前未提交编辑，不自动重放写请求；换用户登录会重新载入后台数据。

错误登录按用户名和连接来源限流，用户名不存在、密码错误和停用使用相同提示。不要用真实密码进行反复失败测试。开发故障排查使用合成身份与临时数据库。

身份存储位于 `.local/console-auth.sqlite3`，版本 1 的 SQL 位于 `modules/iam/infrastructure/console_auth_v1.sql`。身份与会话操作的审计和同库操作在同一事务提交；审核身份随业务状态原子写入。HTTP 请求审计仅表示请求结果，不是平台投递回执。普通工作流 JSON 导出不包含身份库；其备份与敏感数据处理仍受 A12 的后续验收约束。

## 实现依据与范围

密码使用随机盐及 PBKDF2-HMAC-SHA-256 600,000 次迭代；参数参考 [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)。Cookie 与 CSRF 分别设置，避免将 SameSite 当成 CSRF 校验的替代；参考 [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)。

此项验收覆盖本机身份、HTTP 权限和控制台会话，不表示真实平台发布权限或浏览器作者身份已验证。发布仍经过原草稿审批、运营策略、账号会话和平台页面检查；不新增平台 API 发布。
