# BROWSER-A11 — 账号健康与紧急停止

状态：done（本机实现、隔离验证，含登录/验证异常显式恢复的回复开关边界）。Owner：team/operations。依赖：BROWSER-A10。证据：docs/evidence/browser-a11.md。操作说明：docs/runbooks/account-health-and-stop.md。

## 实现规格

保留浏览器发布与回复。把已有 JSON 原子文件锁实现归入有明确 Owner 的 infra.foundation.local_json，浏览器元数据与运营策略共用；不引入新平台 API。策略增加非负 revision、账号观察状态和有界安全事件记录。跨进程读改写在同一文件锁内提交，整份替换校验版本，旧配置不得覆盖新暂停或风险状态。文件损坏时停止自动动作，不重置为放行配置。

账号健康表示已有观察而非预测风控概率：unknown、healthy、login_required、verification_required、restricted、paused；来源、时间和原因可查看。restricted/paused 保持到显式恢复，普通登录/刷新不自动解除；停用和异常均阻止新发布、填稿、自动扫描和发送。恢复账号不顺带启用自动回复。记录的全局停止、账号暂停和恢复事实与安全事件原子写入。

API、队列、通用浏览器、小红书复用 Worker 和抖音评论 Worker 在新任务开始及真正点击发布/发送前读取最新规则；选择控件和准备内容之后仍检查。已进入提交的请求可能已在进行中，继续按 A10 回查，不杀进程或重发。小红书回复补上队列等待后的复查，开发直发不能绕过停止或健康状态。平台风险处理只更新目标账号，不能覆盖其他账号或全局停止。

新增账号健康只读列表和暂停/恢复操作，提供原因与当前 revision。operator 可暂停账号和全局操作；全局恢复仍需 owner，账号恢复需有权限的显式操作。网页展示有效状态、观察来源、原因及暂停/恢复入口；失败保留状态并提示刷新。生产权限、CSRF 和浏览器独立账号边界沿用 A09/A04。

allowed_paths：infra/foundation/local_json.py、adapters/platform_browser/state.py、modules/operations/policy.py、modules/operations/account_health.py、modules/support/browser_reply_store.py、modules/iam/domain/console_permissions.py、apps/api/main.py、adapters/xiaohongshu/browser.py、adapters/xiaohongshu/inbox.py、adapters/platform_browser/operator.py、adapters/xiaohongshu/operator.py、adapters/douyin/comment_jobs.py、scripts/open-platform-session.py、scripts/open-xhs-session.py、scripts/douyin-comment-worker.py、apps/web-console/src/index.html、apps/web-console/src/assets/account-health.js、apps/web-console/src/assets/account-health.css、packages/contracts/jsonschema/operations-safety.schema.json、tests/unit/operations/test_policy.py、tests/unit/operations/test_account_health.py、tests/unit/platform_adapter/test_browser_recovery.py、tests/unit/iam/test_console_permissions.py、tests/integration/test_operations_policy_api.py、tests/integration/test_account_health_api.py、tests/integration/test_account_health_ui.py、tests/integration/test_browser_stop_boundaries.py、tests/integration/test_browser_job_binding.py、tests/integration/test_xhs_inbox_navigation.py、tests/integration/test_xhs_inbox_operator.py、tests/integration/test_xhs_browser_preparation.py、tests/integration/test_workflow_runtime.py、docs/runbooks/account-health-and-stop.md、docs/tasks/BROWSER-A11.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/evidence/browser-a11.md、docs/repo-inventory.md。

契约：operations-safety.schema.json，JSON 策略字段增量兼容，无业务数据库迁移。策略 revision 和安全事件由服务端生成；账号恢复有独立接口，普通整份设置保存不得悄悄清除异常记录。新代码上线时服务与 Worker 需统一重启，不能声称未重启的旧进程已采用新规则。

## Given–When–Then

1. API 刚暂停，Worker 持有旧快照 → 写风险状态 → 原暂停与其他账号不丢失，旧整份保存返回冲突。
2. 队列等候、控件选择或填稿时暂停 → 最终点击 → 不发布/不发送，状态明确为提交前拦截。
3. 平台已接受提交后停止 → 回查 → 原任务继续收敛，不新建投递。
4. 账号 restricted/paused → 登录成功/刷新 → 仍阻止新自动动作；显式恢复留原因及操作者，回复开关不自动打开。
5. 停用或需要登录/验证的账号 → 新发布/回复/扫描 → 被拦截；打开官方工作台处理登录仍可用。
6. 策略写失败、文件损坏、旧 revision → 继续操作 → 不覆盖事实、不放行副作用。
7. operator 全局暂停、owner 全局恢复 → HTTP 请求 → 权限正确，viewer/editor 不能改变停止状态。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A11 --strict
python -m pytest tests/unit/operations/test_policy.py tests/unit/operations/test_account_health.py tests/integration/test_account_health_api.py tests/integration/test_browser_stop_boundaries.py tests/integration/test_account_health_ui.py -q

使用临时 JSON、合成身份、假浏览器和隔离页面验证并发更新、版本冲突及点击前停止；不更改真实账号策略、不启停用户服务、不发布或回复。

## 回滚

保持停止状态，停止本工作区服务及 Worker 后恢复代码，保留 revision、健康状态、安全事件与 A10 提交事实。旧代码可能忽略健康字段并覆盖新记录；不能在未核对的情况下恢复自动运营。未知提交继续回查，不重发。
