# BROWSER-A10 — 发布异常恢复

状态：done（本机实现与隔离验证，未执行真实平台操作）。Owner：team/operations。依赖：BROWSER-A05、BROWSER-A09。

## 实现规格

保留浏览器发布，完善启动交接、原任务查询和人工核实。发布占位增加 v2 版本、尝试标识、领取进程身份和时间；真实 SQLite v2 增量迁移保留历史数据。启动器在 Popen/命令入队前回调绑定 job_id；队列同样先保存 job_id。启动后异常不能被当成未启动释放。v2 领取进程已停止且尚未绑定任务可重新领取；旧版无任务记录不能按超时猜测释放。活进程或身份未知不因时间推断停止。

失败重试需要未提交证据及停止的进程或明确未启动标记；发布、验证中、草稿待人工和未知结果保持不可重复提交。原任务延迟成功可更新，已人工核实事实不被迟到失败覆盖。占位/队列记录的结果必须与原任务账号和平台对应。

队列对 dispatching/submitted/outcome_unknown/verification_required 的原任务持续查询，保留 job_id、账号和投递事实。仍运行的任务继续等待；已知提交前失败可显式更新后重新排队；未知结果不自动重发。读取原任务即使失败也不启动新浏览器。

增加发布恢复列表及人工“已在平台确认发布”操作，要求作品 ID 和核实说明，记录服务端时间、操作者及 operator_confirmation 来源；不伪称平台自动核实，不以“没找到”作为重试许可。确认在占位库内原子保存，队列通过同一结果投影收敛。网页提供刷新原任务和确认入口，不触发真实投递。生产沿用发布角色权限。

allowed_paths：adapters/platform_browser/reservations.py、adapters/platform_browser/reservations_v2.sql、adapters/platform_browser/state.py、adapters/platform_browser/operator.py、adapters/xiaohongshu/operator.py、modules/operations/browser_recovery.py、modules/operations/content_queue.py、modules/iam/domain/console_permissions.py、apps/api/main.py、apps/web-console/src/index.html、apps/web-console/src/assets/browser-recovery.js、apps/web-console/src/assets/browser-recovery.css、packages/contracts/jsonschema/browser-recovery.schema.json、tests/unit/platform_adapter/test_browser_reservations.py、tests/unit/platform_adapter/test_browser_launch_handoff.py、tests/unit/operations/test_content_queue.py、tests/unit/operations/test_browser_recovery.py、tests/integration/test_browser_recovery_api.py、tests/integration/test_browser_recovery_ui.py、tests/integration/test_platform_browser_api.py、tests/integration/test_xhs_launch_status.py、tests/unit/iam/test_console_permissions.py、docs/runbooks/browser-publish-recovery.md、docs/tasks/BROWSER-A10.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/evidence/browser-a10.md、docs/repo-inventory.md。

契约：browser-recovery.schema.json；browser-reservations-v2 为本机 SQLite 增量版本，迁移 SQL 为 reservations_v2.sql，无共享业务数据库变更。旧行保留 protocol_version=1，不猜测其提交结果。确认数据和原任务身份在同一占位事务写入；队列不是另一个事实来源。

## Given–When–Then

1. 子进程启动后父进程保存 PID 失败 → 请求失败后重试 → 保留原 job_id，不能再次启动。
2. 领取后、绑定前 API 退出 → v2 原领取进程确认停止 → 可恢复未启动任务；活进程、未知或旧记录保持等待/核实。
3. 原任务点击后网络断开/浏览器退出 → 查询 → 未知结果，不能自动重发。
4. 队列已标未知，原任务迟到成功 → 后台查询 → 更新同一任务为已提交，不启动新进程。
5. 活的旧发布窗口或草稿待人工 → 再次发布 → 拦截，避免人工窗口与新任务重复。
6. operator 确认已发布并提供作品 ID/说明 → 持久化 → 可刷新恢复，迟到失败不降级；viewer/editor 调确认接口 → 403。
7. 状态文件缺失/损坏/身份错配 → 列表查询 → 保留原任务及未知结果，不作成功或安全重试推断。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A10 --strict
python -m pytest tests/unit/platform_adapter/test_browser_reservations.py tests/unit/platform_adapter/test_browser_launch_handoff.py tests/unit/operations/test_browser_recovery.py tests/unit/operations/test_content_queue.py tests/integration/test_browser_recovery_api.py tests/integration/test_browser_recovery_ui.py -q

使用临时数据库、假进程和隔离网页；不读取真实身份凭据、不启停真实浏览器、不发布或回复。

执行结果：186 项阶段回归通过；56 项补充测试、最终恢复模块 10 项及兼容回执专项 1 项通过。证据见 docs/evidence/browser-a10.md；操作说明见 docs/runbooks/browser-publish-recovery.md。

## 回滚

停止本工作区服务与 worker 后恢复代码；保留 v2 列、job_id 和人工确认事实。旧代码可能忽略人工核实状态及启动交接协议，恢复前保持暂停投递并核对未完成任务，不降级后重发未知任务。
