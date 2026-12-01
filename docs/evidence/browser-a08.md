# BROWSER-A08 本地验收证据

日期：2026-11-02。范围：生产启动配置、开发豁免边界、网页目标地址和隔离执行器测试。没有启动或停止用户现有服务，没有真实平台投递、评论发送或账号策略变更。

## 结果

- 增加明确的 development/production 模式。生产进程无视继承的开发直发开关；未知模式失败。后端与浏览器启动器使用同一判断。
- 提交前不再写死 development_direct_publish=True。新任务带 runtime_mode，生产任务不能在开发 worker 中取得豁免。小红书审批失效或运营策略不允许时不点击；审批有效且策略允许时仍执行原自动提交路径。
- 生产启动默认关闭评论调度和历史回执轮询，通过显式参数分别启用。内容生成队列保持原行为。
- 启动器不再按模型状态强杀占用端口的进程。复用前检查服务身份、工作区指纹、模式和全部有效开关；网页端口另检查目标地址。
- CheckOnly 不产生 `.local`，不启动进程、不改变调用者环境，也不打印凭据。生产构建单独存放，网页使用启动器固定地址；离线时不自动尝试 8000。
- 新增脱敏 runtime 契约、只读端点和生产运行说明。没有数据库迁移或平台 API 发布改造。

## 可重放验证

```powershell
python -m pytest tests/unit/operations tests/unit/platform_adapter/test_browser_operator.py tests/unit/platform_adapter/test_browser_recovery.py tests/unit/platform_adapter/test_browser_visibility.py tests/integration/test_workflow_runtime.py tests/integration/test_workflow_launcher.py tests/integration/test_console_api_recovery.py tests/integration/test_console_startup.py tests/integration/test_browser_job_binding.py tests/integration/test_platform_browser_api.py tests/integration/test_operations_policy_api.py tests/integration/test_xhs_launch_status.py tests/integration/test_youtube_browser_wizard.py -q
```

结果：186 passed，111.57 秒；只有既有 Starlette/AnyIO 弃用提示。PowerShell 测试复制启动器到临时工作区，用本机合成 HTTP 服务模拟端口占用，并将 Start-Process/Stop-Process 替换为立即失败函数；成功复用、模式/指纹/版本/开关不匹配和网页地址冲突均执行了实际脚本分支。

网页地址只读提示补充后：

```powershell
python -m pytest tests/integration/test_console_api_recovery.py tests/integration/test_console_startup.py tests/integration/test_browser_capabilities_api.py tests/unit/test_browser_capabilities.py -q
```

26 passed，10.42 秒。Node 执行实际地址选择、迁移、设置加载和地址采纳函数；原独立网页预览的开发连接恢复继续有效。没有把逻辑执行测试描述为截图验收。

最终补充非法进程模式不能被生产任务标记掩盖的检查后：

```powershell
python -m pytest tests/unit/operations/test_runtime.py tests/integration/test_workflow_runtime.py -q
```

21 passed，5.64 秒。另有 Python 编译、JS 语法检查、网页构建通过，构建目录为 `.local/browser-a08-build`。

任务卡精度、计划一致性、注册引用和 OpenAPI 检查通过。计划内未创建迁移及 OpenAPI catalog_missing=37、反向缺项=11 为既有基线。代码清点在新增任务卡后出现指纹变化，收尾重新生成清点报告并核对。

## 源文件 SHA-256

|文件|SHA-256|
|---|---|
|modules/operations/runtime.py|af63d514eac60686ccb9a0356d6a125ec0a5d6426e955a73bc3211cd5a2dbca7|
|modules/operations/approvals.py|0c765cd759ca4e3e9af6e0adc14d0d2ff2b7d4627543c4a7c2677ac9e1c89ae6|
|scripts/start-workflow.ps1|ee73d41fd51d1a0a3c044779c84547267d58a2b18ee56b098e9baffa7ffb8363|
|scripts/start-workflow-production.ps1|4f3a9687a8f223fcf9a89569add4e19fca0120489cda7fc9a345b22b4084583a|
|apps/api/main.py|b5f2a787df91e99c494843ca021b3c50f07662d9b1a3ccf353899c5365b30753|
|scripts/open-platform-session.py|d7b7f976d747e9723cf80ce6b9ed0658ecc7be0e3d216e582044862235c17509|
|scripts/open-xhs-session.py|0b3ecb42605b4b79cd6e14235d9cbe4386f03a4e1ed2aa2862dca4310afab092|
|apps/web-console/src/index.html|2618282818e0c6c3f42e6738653474a5454bbbb9a7ea207a16439d07905362f5|
|packages/contracts/jsonschema/workflow-runtime.schema.json|223f676166a9f4c13869911014eebbe9cd6914ddb9900832bdef2c26ff4b774f|

## 边界

这是本机配置和隔离测试验收，未宣称真实生产部署。后台角色权限属于 A09，公网开放未验收。生产模式保留原通用浏览器非开发路径与小红书审批后自动提交路径。模式切换前须停止原服务及 worker；同一工作区仍共用业务数据，不支持开发/生产并行隔离。审批版本与任务内容的完整绑定由 C11 继续实现。已有提交事实、回执和未知结果保护继续保留。
