# BROWSER-A05 — 会话失效与安全恢复

状态：done（本地实现与隔离验证）。Owner：team/operations。依赖：BROWSER-A04。

## 实现规格

浏览器状态采用加锁读改写、同目录临时文件、fsync 和原子替换，避免读到半个 JSON 或并发刷新抹掉提交记录。会话所有者标记同样原子建立。通用发布在点击前持久化 submitting_publish；runner 重启不得重新执行已开始提交或交由人工确认的任务。明确未点击的缺失按钮错误可回到 draft_prepared 保留人工窗口，仍不自动重放。

状态查询使用 PID + 创建时间核对进程，权限不足或旧记录缺少身份时保持未知，不因超时/锁文件推断进程死亡。确认进程停止：提交前任务提示重新打开；正在提交、人工草稿和平台验证中断转结果待核实。保存的登录状态与当前浏览器运行分开报告。

SQLite 占位保护 requires_requery 和历史提交状态，重新登录/普通失败不能解除未知结果；不改成 API 发布。

allowed_paths：adapters/platform_browser/state.py、adapters/platform_browser/identity.py、adapters/platform_browser/operator.py、adapters/platform_browser/reservations.py、adapters/xiaohongshu/session.py、adapters/xiaohongshu/operator.py、scripts/open-platform-session.py、scripts/open-xhs-session.py、apps/web-console/src/index.html、tests/unit/platform_adapter/test_browser_recovery.py、tests/unit/platform_adapter/test_browser_reservations.py、tests/integration/test_browser_job_binding.py、docs/tasks/BROWSER-A05.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/evidence/browser-a05.md、docs/repo-inventory.md。

契约：原状态字段兼容，新增 runner_pid/runner_created_at、runtime_state、recovery_action、message（均非秘密）。不新增数据库字段，仅调整原状态的保守转换；无迁移。状态文件损坏报错而非清空覆盖。未知投递由既有人工核实路径处理。

## Given–When–Then

1. 并发会话更新 → 刷新登录和提交证据 → 两者都保留，读取始终为完整 JSON。
2. 原子替换失败 → 写入 → 原文件不变；临时文件清理，不伪造成功。
3. PID 已退出或复用 → 读取 → 提交前可重新打开，提交开始后必须回查。
4. 无权限检查进程/旧记录无 PID → 读取 → 不判定已停止，不重启。
5. 提交后出现登录失效或普通失败 → 记录 → 占位仍不能重领。
6. 重新登录恢复连接 → 读取 → 旧发布回执保留，已提交任务不能自动重放。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A05 --strict
python -m pytest tests/unit/platform_adapter/test_browser_recovery.py tests/unit/platform_adapter/test_browser_reservations.py tests/unit/platform_adapter/test_browser_operator.py tests/integration/test_browser_job_binding.py tests/integration/test_platform_browser_api.py tests/integration/test_xhs_launch_status.py tests/integration/test_xhs_inbox_navigation.py -q

新增测试只用临时文件、假进程和隔离对象，不操作真实浏览器账号。

执行结果：158 项相关测试通过，包含网页启动、原浏览器发布及客服回归；证据见 `docs/evidence/browser-a05.md`。任务卡严格检查、计划一致性、注册表引用、编译检查通过。已有 OpenAPI 目录差异和计划迁移警告未作为本任务新增问题处理。

## 回滚

回退代码前停用待处理浏览器任务，保留 JSON、目录所有者标记、SQLite 占位及全部回执。旧版本不认识新的恢复约束，不能把未知任务自动交回旧 runner。临时文件非业务真源。
