# BROWSER-G02 — 平台和账号分层调度验收

状态：done（单工作区本机实现与隔离验收）。日期：2026-11-03。保留既有浏览器发布，A02/A03 继续跳过。

## 最终行为

- 新增 `modules/operations/browser_scheduler.py`：SQLite 短事务竞争总容量、平台容量和 Worker 槽池容量，同一平台/账号只处理一项发布操作。默认各层 2，账号固定 1，可配置整数 1–20；旧任务不因降容量被终止。
- 规则复用已有 `OperationsPolicyStore` 的 revision/权限/原子保存。启动时校验并固定 `WORKFLOW_BROWSER_WORKER_ID`，运行计划和 runtime schema 加入 Worker 标签；启动器已有逐字段比较可拒绝旧服务身份不匹配。本机标签不是远程 Worker 路由。
- 持续队列和现有两类手动浏览器入口共用资源池。自动分配跳过忙碌账号，指定账号/矩阵账号保持绑定；按最近派发平台轮转，同平台可运行项按入队顺序，相同时间戳保留插入顺序。每 tick 仍至多启动一项。账号选择只读取一次队列投影，避免每个候选账号重新读取整份历史。
- 新任务先取得容量、再领取内容占位，`on_prepared` 绑定资源和原 job 后才执行原启动器。未绑定准备 90 秒过期后拒绝迟到绑定；已绑定任务不凭时间、缺文件、PID 不明或未知结果释放。
- `handoff_complete` 和准备进程身份保护启动窗口：正在交接不能人工释放；准备进程已确认停止后可人工核对。只有明确未启动、实际关闭 context 或复用小红书 Worker 已完成发布操作的标记才自动回收。关闭失败不发关闭标记，验证/填稿/失败状态不发“操作完成”标记。
- 原发布占位与资源释放分开：手动关闭确认核对原 job、记录服务端操作者/时间/说明；拒绝仍运行的 Worker，不解除内容防重或未知投递回查。旧版无 job_id 的 dispatching 显示实际内容编号，使用 NULL job_id，既不猜测空闲，也不编造任务编号；已释放的旧占用不会因刷新重新收录。未知旧 Worker 保守计入当前 Worker 用量。
- 发布页新增折叠容量区，支持配置、占用、平台覆盖和释放说明。默认平台上限不会被保存操作转换为所有平台的隐式覆盖。权限、版本冲突、轮询保留编辑、保存失败重试及 320/390px 布局已验证。内部运行状态显示中文。
- 离线备份新增资源库两个表及 Worker 完成标记；恢复保留活跃占用、释放记录、审计和强制停止，不会授权重发。

## 验证结果

最终成功报告去重为 **350 个不同测试全部通过**；五份报告共 417 次执行，重叠不重复计数：

|报告（位于 `.local/quality-pilot`）|通过|
|---|---:|
|`browser-g02-regression.xml`|248|
|`browser-g02-final.xml`|82|
|`browser-g02-final-handoff-order.xml`|69|
|`browser-g02-ui-worker-pass.xml`|11|
|`browser-g02-xhs-api.xml`|7|

覆盖真实四个独立进程竞争同一 SQLite 资源池（总容量 2，只能两人领取）、四连接竞争，各层容量、降容量不杀任务、已绑定未知占用跨实例保留、旧交接与迟到绑定、原内容 claim 不释放、自动/指定账号、平台轮转、手动入口/持续队列共池、上下文关闭失败、复用 XHS Worker 完成信号、owner/operator/低权限身份、实际操作者不可伪造、配置 revision 冲突、离线恢复，以及既有发布/恢复/健康/会话/回复/权限回归。

专项 UI 为 4 项，Worker 完成信号为 7 项。截图已检查：

- `.local/quality-pilot/browser-g02-ui-worker-pass/test_capacity_config_conflict_0/scheduling-desktop.png`
- `.local/quality-pilot/browser-g02-ui-worker-pass/test_capacity_config_conflict_0/scheduling-mobile.png`
- `.local/quality-pilot/browser-g02-ui-worker-pass/test_window_confirmation_survi0/scheduling-released.png`

既有 24 个静态视觉场景全部 **changed_pixels=0**；报告 `.local/quality-pilot/browser-g02-visuals/report.json`。不更新基线；新功能在具备调度数据时由独立 UI 场景验收，不以旧夹具没有调度数据来代替功能检查。

15 个 Python AST、62 个 JS/内嵌脚本语法、schema、前端隔离构建、任务卡 precision、registry 引用与作用域空白检查通过。构建输出 `.local/quality-pilot/browser-g02-build-final`。仅有既有 AnyIO BlockingPortal 弃用警告；没有最终失败/跳过项。

汇总证据：`.local/quality-pilot/browser-g02-verification.json`；静态记录：`.local/quality-pilot/browser-g02-static.json`。

## 检查中修正的边界

旧记录补录测试发现 dispatching 不在通用 ACTIVE 集合中，最初会遗漏没有 job_id 的旧占位；现已显式覆盖。进一步回归发现若手动入口先创建内容占位、后领取资源，本次请求会被补录为旧未知占位而自锁。最终改为先容量、再内容占位，并在数据库内避免对同账号已有准备重复计数；69 项最终回归覆盖新任务、旧记录、交接阻断和同任务回放。

测试夹具的错误也已修正：使用有效 publishing 路由、真实存在的 operator 角色、服务端身份 UUID，以及通过既有账号/job 身份校验的合成任务文件。没有放宽身份、权限、失败保留、FIFO 或回查断言来消除失败。修复前报告保留，不作为最终通过数量。

## 业务状态和边界

当前 `.local/operations-policy.json` SHA256 始终为 `9a173600d8b6defdc3daad504463ed8328395a178299160874b61b7922c3ee34`；真实工作区没有创建资源数据库。测试使用临时数据库、临时 policy、合成进程和完全拦截的页面请求。未打开账号、发稿、回复、调用发布 API、访问真实平台或重启用户服务。

上线需要统一部署 API、前端和两个浏览器脚本。容量衡量发布操作，不统计所有首页/客服窗口；首页、扫描与回复保留原流程。本轮不证明直接手工 CLI 恢复命令、混用旧版本、多主机文件共享、长期负载或真实平台页面已验收。G01 的 Foundation PostgreSQL 验收不等于浏览器资源池已迁移 PostgreSQL；本轮延续当前本机 SQLite 浏览器基础设施。

运行/回滚说明：`docs/runbooks/browser-scheduling.md`。完成 G02 后为 51 done / 2 skipped / 8 planned；接着开发 G03，整体目标保持 active。
