# BROWSER-A10 本地验收证据

日期：2026-11-02。范围：启动交接、原任务恢复查询、队列迟到回执、人工确认及恢复组件。没有真实平台投递、回复、身份凭据读取或用户服务启停。

## 完成内容

- 本机占位执行 v2 增量迁移，保留旧数据；增加尝试标识、领取进程身份和时间。旧记录仍为 protocol_version=1。旧尝试不能释放或绑定新尝试。
- 通用浏览器和小红书在创建进程或入队前回调绑定 job_id；队列也先保存 job_id。模拟进程已经启动但 PID 写入失败后，重试关联原任务，未产生第二次启动。
- 活进程、未知进程、已填稿、提交中及未知结果不因超时而释放。v2 领取进程已停止且未绑定任务可恢复；明确未启动或已停止的提交前失败可重试。重新观察到运行状态时清除旧的“未启动”标记。
- 队列持续查询原任务，未知结果可接收迟到成功；暂停新发布和紧急停止时仍查询回执。单次循环复用恢复查询结果，避免逐队列重复扫描全部记录。
- 人工确认在占位库同一事务写入作品 ID、时间、操作者和说明，来源为 operator_confirmation；迟到失败不能覆盖。队列和网页投影同步该事实，全部平台核实后更新内容状态。
- 新恢复列表拒绝错配或缺失账号/任务身份的回执；状态文件缺失或损坏保持待核实。接口投影不包含完整浏览器诊断或认证 URL。
- 生产沿用发布角色权限；editor/viewer 无法提交人工确认。恢复面板支持查询原任务、填写作品 ID 和核实说明；查询和确认不调用发布入口。

## 可重放验证

```powershell
python -m pytest tests/unit/platform_adapter/test_browser_reservations.py tests/unit/platform_adapter/test_browser_launch_handoff.py tests/unit/platform_adapter/test_browser_recovery.py tests/unit/platform_adapter/test_browser_operator.py tests/unit/operations/test_browser_recovery.py tests/unit/operations/test_content_queue.py tests/unit/iam/test_console_permissions.py tests/integration/test_browser_recovery_api.py tests/integration/test_browser_recovery_ui.py tests/integration/test_platform_browser_api.py tests/integration/test_browser_job_binding.py tests/integration/test_xhs_launch_status.py tests/integration/test_console_auth_api.py tests/integration/test_console_startup.py -q
```

阶段回归：186 passed，37.30 秒；仅既有 Starlette/AnyIO 弃用提示。测试使用临时数据库、假进程、合成身份和本机页面路由，不访问真实平台。

补充旧“未启动”证据失效、viewer 权限和组件角色显示后：

```powershell
python -m pytest tests/unit/platform_adapter/test_browser_reservations.py tests/unit/platform_adapter/test_browser_recovery.py tests/integration/test_browser_recovery_api.py tests/integration/test_browser_recovery_ui.py -q
```

56 passed，23.10 秒。

最终加强账号/任务身份检查、复用同一恢复投影并精简确认响应后：

```powershell
python -m pytest tests/unit/operations/test_browser_recovery.py tests/integration/test_browser_recovery_api.py tests/integration/test_browser_recovery_ui.py -q
python -m pytest tests/integration/test_platform_browser_api.py::test_browser_receipt_recovery_reads_latest_job_and_preserves_account -q
```

10 passed，18.51 秒；既有回执恢复夹具补齐真实接口的账号与 root 参数后，专项 1 passed，7.74 秒。真实旧 SQLite 表迁移保留未知回执的测试通过。

Chromium 组件测试执行查询、角色变化、填写及确认，断言没有调用 browser:open 或发布路径，并检查转义和窄屏溢出。Node 执行实际网页回执恢复函数，验证人工确认投影更新作品 ID、来源及内容状态。

已查看以下桌面和 390px 窄屏截图，无表单溢出。截图内账号包含用于测试转义的合成标签文本：

- `.local/quality-pilot/browser-a10/pytest/test_recovery_panel_refreshes_0/recovery-desktop.png`
- `.local/quality-pilot/browser-a10/pytest/test_recovery_panel_refreshes_0/recovery-mobile.png`

Python 编译、JS 语法、网页构建和 diff 空白检查通过；构建 `.local/browser-a10-build`。任务卡、计划、引用、OpenAPI 检查通过；计划内迁移缺项及 OpenAPI catalog_missing=37、反向缺项=11 为原基线。收尾重建并核对代码清点。

## 源文件 SHA-256

|文件|SHA-256|
|---|---|
|adapters/platform_browser/reservations.py|00adc3428eb641e2bab2d0dabc81877ed936fd7ee555c31e4c875d2f7c40bdf2|
|adapters/platform_browser/reservations_v2.sql|d7a347f725a078c7d30dfd423c04388f5e7ad79332ea9cd06d09e887ba247061|
|adapters/platform_browser/state.py|6d94195bdd24e771097b9c19afaecae755593b80a6b22e48d49ae5d1571f1a3d|
|adapters/platform_browser/operator.py|625b7f35aa33ec53b678d32f4370110e372c2df1d966e7ddd3217f4c4a123421|
|adapters/xiaohongshu/operator.py|caad7c5d2417b56612c53094d2b848159fcddee801166eef05994f0463ff9d06|
|modules/operations/browser_recovery.py|4d0a4521c8c83b0b06e02b6fde08b0a2a49aacf05a9de8fc89afe45af03e753e|
|modules/operations/content_queue.py|4a1f1a474341f0c714e7cb99cca22fe5b36592c748c5c57e7b13b7fdd54723f6|
|apps/api/main.py|70f5be3232d8ed3dbee6a1a5b7cd43bdd441a3b76a66eadaccb4de0c76dc18b6|
|apps/web-console/src/assets/browser-recovery.js|4da70bb9364d292b2533c4a5d0720c8174dc091f2a78479ab31f396b6489a548|
|apps/web-console/src/index.html|18f73018081ee8841ae12924ce7f41cec8a0c2fcf1591e0fbe80885764fbe5fc|
|packages/contracts/jsonschema/browser-recovery.schema.json|56cff0ba2f009ea082b929e4c6d889198e192458d8b57d48162a5577b76b9e47|

## 边界

本项证明本机恢复协议及隔离场景，未执行真实平台发布或证明外部作品可见性。人工确认按用户报告记录，不称为平台自动核实。“暂时没找到作品”不会解锁未知任务。身份未知或旧版无编号记录仍需核实，不能删除事实后重发。

备份恢复由 A12 继续实现；更完整的审批版本与正文绑定由 C11 完善。完整项目目标仍有后续清单，不以 A10 代替整个目标完成。
