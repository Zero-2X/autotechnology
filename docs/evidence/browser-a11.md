# BROWSER-A11 本地验收证据

日期：2026-11-02。范围：跨进程策略更新、账号观察与显式恢复、点击前停止、权限和网页控制。未修改真实账号、读取凭据、启停用户服务或执行真实平台发布/回复。

## 完成内容

- 共用有明确 Owner 的原子 JSON 文件锁；策略增加单调 revision 和最近 200 条安全事件。并发账号观察保留其他账号与全局停止；旧整份保存返回冲突。写盘失败、损坏或检查点之后的策略丢失均不重建放行配置。
- 观察状态区分 unknown、healthy、登录/验证要求、restricted 和 paused；不以缓存的 connected 冒充健康证明。restricted/paused 必须显式恢复，恢复不启用已关闭的自动回复。
- 新任务携带策略版本；通用浏览器、小红书和抖音评论流程在开始及真正点击前检查最新规则，准备控件/填稿中的暂停也能阻断点击。最终检查合并持久队列，原内容丢失或快照损坏时停止。
- 保留 A10 已提交任务回查。已确认没有点击的回复释放未尝试领取，未知或已提交事实不释放；停止操作不新建投递。
- operator 可暂停和显式恢复账号、全局停止；全局恢复需要 owner 与当前 revision。后台沿用生产登录、CSRF 和权限，界面处理 409 时刷新但不自动重试旧修改。
- 账号页新增观察记录、原因输入、账号暂停/恢复及全局停止控制。原设置页停止入口也携带 revision；成功操作刷新原策略投影。

## 可重放验证

```powershell
python -m pytest tests/unit/operations tests/unit/platform_adapter/test_browser_reservations.py tests/unit/platform_adapter/test_browser_recovery.py tests/unit/platform_adapter/test_browser_launch_handoff.py tests/unit/test_browser_reply_store.py tests/unit/test_browser_capabilities.py tests/integration/test_browser_capabilities_api.py tests/integration/test_account_health_api.py tests/integration/test_account_health_ui.py tests/integration/test_browser_stop_boundaries.py tests/integration/test_browser_job_binding.py tests/integration/test_browser_recovery_api.py tests/integration/test_browser_recovery_ui.py tests/integration/test_platform_browser_api.py tests/integration/test_console_auth_api.py tests/integration/test_console_startup.py -q
```

阶段回归：177 passed，76.69 秒。最终补充持久队列计数、损坏内容快照及账号/内容同编号时仍执行平台限制后：

```powershell
python -m pytest tests/unit/operations/test_policy.py tests/unit/operations/test_account_health.py tests/integration/test_account_health_api.py tests/integration/test_browser_stop_boundaries.py tests/integration/test_browser_job_binding.py -q
```

57 passed，21.33 秒。仅既有 Starlette/AnyIO 弃用提示。测试使用临时文件/SQLite、独立 Python 进程、假按钮与隔离 Chromium 页面，无真实平台访问。覆盖多进程合并、磁盘写失败、陈旧配置、策略丢失、状态粘性、角色权限、控件准备时停止及原任务绑定。

Chromium 控件测试覆盖操作权限、暂停/恢复、全局停止、409 不重试、原策略投影刷新、HTML 转义和窄屏溢出；平台提示读取测试排除正文、评论和编辑框中的引用文本，识别独立合成警告。已查看桌面及 390px 窄屏截图：

- `.local/quality-pilot/browser-a11/pytest/test_account_controls_permissi0/health-desktop.png`
- `.local/quality-pilot/browser-a11/pytest/test_account_controls_permissi0/health-mobile.png`

Python 编译、JS 语法、网页构建和 diff 空白检查通过；构建目录 `.local/browser-a11-build`。任务卡、计划、引用、OpenAPI 检查通过；原基线仍含计划内迁移缺项及 OpenAPI catalog_missing=37、反向缺项=11。收尾重建并检查代码清点。

## 源文件 SHA-256

|文件|SHA-256|
|---|---|
|infra/foundation/local_json.py|93dad5f3a35be7f1d64367e570e75aaf91875df40efba5c792a31898096728a9|
|modules/operations/policy.py|f28e5b52777d64c3114253862fcbed51969a06fe272eb0150f96a1807398fa62|
|modules/operations/account_health.py|6798f98c6cea067783d63a3b25c5f6e2886f34512a0ae02e5fb939f1c2928ed2|
|apps/api/main.py|9d3cd5c12dbf6a2b8e19645daf2afcc86133bfaac3e98a2ba6d177515b5405fc|
|apps/web-console/src/assets/account-health.js|4af4d8baa7d33ab60b5b75914aade5f1d34a79ed60a492d54f6759f74747ae33|
|packages/contracts/jsonschema/operations-safety.schema.json|f8cb5f61ab4be84811713258b196db619b26e4a7ef86fcbdbb7a263012c42466|

## 边界

这证明本机机制与合成场景，未验收真实平台 DOM、账号作者身份或外部投递。平台提示检测为有限可见文本观察，不预测平台风控。停止发生在最终授权之后，已开始的点击仍可能送达；按原任务核实，不能据停止状态重发。新代码需统一重启才对运行进程生效，本次没有执行生产重启。备份恢复由 A12 继续实现。

## 后续边界补充（2026-11-02）

在 A12/U01 收尾复查时发现：登录/验证异常观察会阻断动作，但保留已配置的回复开关；显式恢复之前只保留开关原值，可能重新放行旧回复配置。现显式恢复统一在同一原子更新中关闭该账号回复，即使恢复前配置为 true，也需后续单独开启。普通登录观察的原流程不变。

补充 unknown/login_required/verification_required 三类单元场景和 operator HTTP 场景，复用上面的最终专项命令：61 passed，30.54 秒。没有修改真实账号。Python 编译和 diff 空白检查通过。当前 policy.py SHA-256：`f52003b336c22b08369d9ee37386c235b3e4857200439a4aeadbd656e55ffc69`；前表保留该项初次验收时的源码快照。
