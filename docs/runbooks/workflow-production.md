# 本机生产模式启动

BROWSER-A08 保留浏览器发布，增加启动模式边界。BROWSER-A09 接入本机控制台身份与权限，首次使用前按 `console-identities.md` 创建本机管理员。这里的 production 表示关闭开发审批豁免并强制登录的本机运行配置；服务仍只监听 127.0.0.1，不能把这份配置当作公网部署验收。

## 检查配置

在工作区 PowerShell 执行：

```powershell
.\scripts\start-workflow-production.ps1 -CheckOnly
```

只输出工作区指纹、服务标识、端口、模式和有效开关，不输出凭据，不创建目录、不构建、不启动进程、不改变当前 PowerShell 环境。自定义端口可加 `-ApiPort 18000 -WebPort 18766`，两个端口必须不同且在 1024–65535 范围。

## 启动与切换

1. 核对未完成的发布任务。已经点击发布、结果未知或等待验证的任务先保留并回查，不重新投递。
2. 切换模式前停止本工作区原 API、网页和浏览器 worker。不要同时用不同端口运行同一工作区的开发、生产服务；它们共用 `.local` 业务数据和浏览器资料。脚本不会停止任何端口进程，运行中的 worker 也不会因更改环境变量而热切换。
3. 执行以下入口，然后在输出的网页地址查看状态：

```powershell
.\scripts\start-workflow-production.ps1
```

已有服务只有在服务标识、工作区指纹、模式和全部有效开关一致时才能复用。旧版本没有身份端点、服务属于其他工作区、模式不同或后台开关不同都会明确报错。启动失败时查看 `.local/api-production-<端口>.err.log` 或 `.local/web-production-<端口>.err.log`；已启动的部分服务保留，处理后再次执行同配置可复用。不要通过杀掉未知端口进程解决冲突。

生产网页构建位于 `.local/web-console-production-dist`，开发网页保留 `.local/web-console-dist`。启动器写入目标 API 地址，网页不会因 API 失联退回 8000。`start-web-console.ps1` 和 `restart-web-console.ps1` 仍是原型网页入口，不承担生产模式启动；生产模式使用上面的完整工作流入口。

## 有效开关

|设置|开发入口默认|生产入口默认|
|---|---|---|
|WORKFLOW_MODE|development（或继承已设置模式）|production|
|WORKFLOW_DEV_DIRECT_PUBLISH|1；显式 0 可关闭|始终 0；后端也屏蔽继承的 1|
|COMMENT_AUTOMATION_ENABLED|1；显式 0 可关闭|0|
|PUBLISH_RECONCILIATION_ENABLED|1；显式 0 可关闭|0|
|WORKFLOW_AUTH_REQUIRED|0；显式 1 可开启|始终要求认证|
|WORKFLOW_WEB_ORIGIN|启动器的网页地址|启动器的网页地址，认证 CORS 只允许这个 Origin|

需要启用后台任务时使用独立参数：

```powershell
.\scripts\start-workflow-production.ps1 -EnableCommentAutomation
.\scripts\start-workflow-production.ps1 -EnablePublishReconciliation
```

这些参数仅启动既有调度循环，不授予账号、内容或回复权限；原运营策略继续生效。内容生成队列循环保持既有行为。历史回执轮询不新增平台 API 发布能力。更改参数时需重启对应 API 进程，不能复用旧开关的服务。

如绕过 PowerShell 直接运行 uvicorn，须在启动进程环境设置 `WORKFLOW_MODE=production`；自定义网页端口时也设置对应的 `WORKFLOW_WEB_ORIGIN`，缺省为 `http://127.0.0.1:8766`。后台两个变量仅在值为 `1` 时开启。不设置模式保留旧开发兼容规则，但 Python 入口本身不会缺省打开开发直发。未知模式拒绝创建 API 应用。

## 发布行为与任务兼容

通用平台保留已有路径：开发模式可按原开关直发，生产模式按原非开发路径填稿及人工最终确认。小红书保留已审批、运营策略允许的自动提交；提交前再次读取审批与运营规则。生产不会借开发变量跳过检查。

新浏览器任务写入 `runtime_mode`。生产任务即使被当前版本的开发 worker 接走，也不能获得开发豁免；老任务没有此字段时依当前进程模式。旧版小红书 worker 沿用代码更新时间检查，不能复用旧代码处理新任务。本次不承诺审批版本与任务正文的完整绑定，该项由 C11 继续完善。

只读 `/internal/operations/runtime` 返回 `workflow-runtime.schema.json` 定义的启动快照，包括认证是否必需和网页 Origin。它不是身份认证凭据，不含密钥、Cookie、账号资料或工作区绝对路径。模式、认证及后台开关在启动后保持不变，不提供网页热切换。

## 回滚

停止本工作区服务与 worker 后恢复原代码并重新构建网页，保留 `.local` 任务与回执。旧启动器可能重新默认开启开发直发和评论任务，恢复前明确核对开关。未确认的提交继续按未知结果处理，不自动重发。
