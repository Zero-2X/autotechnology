# BROWSER-G01 — PostgreSQL 多 Worker 验收记录

状态：done（单机回环 PostgreSQL、合成内容任务的隔离验收）；日期：2026-11-03。现有浏览器发布未改，A02/A03 继续跳过。

## 发现和修复

1. **空库 bootstrap 百分号解析失败。** 历史 SQL 的 `LIKE 'sha256:%'` 经 `exec_driver_sql` 原样送入 psycopg，被识别为非法占位符。改用 SQLAlchemy `text()` 编译；16 条白名单语句及顺序保留。
2. **Alembic 版本列太短。** 真实 PostgreSQL 在超过 32 字符的 revision ID 处报 StringDataRightTruncation。迁移环境在同一独占事务内预建/扩展版本列至 VARCHAR(128)，同时保留线上入口的提交边界；测试涵盖已有空 VARCHAR(32) 版本表及重复 bootstrap 保留数据。
3. **BOOLEAN 与整数 CHECK 不兼容。** knowledge core revision 使用 `needs_review IN (0,1)` 比较 PostgreSQL BOOLEAN。修正为可跨方言的 FALSE/TRUE。
4. **experiment 外键引用非唯一键。** experiment 主键为 `(org_id,id,version_no)`，sample 却引用 `(org_id,id)`，真实 PG 拒绝建表。去掉该无效外键，保留原有同租户存在检查及不可变触发器；真实测试确认多版本可存、跨租户 sample 被拒绝、experiment 不可删除。两个历史 revision 的兼容修正是为解除“尚未运行到后续 migration 就失败”的空库阻断；未重建或转换任何用户已有库。
5. **TaskJobQueue 没有 PostgreSQL 参数方言，也没有处理并发入队的读取/插入窗口。** 新增显式 `dialect='postgresql'`，所有查询和委托的 claim/failure/replay 路径传递同一方言。插入使用唯一键 ON CONFLICT，再查回并核对 hash；仍由调用方决定事务提交。四连接同键入队只能得到一条记录，异 hash 拒绝。
6. **GraphRunner 缓存状态跨 Worker 失效。** Worker A 保留 waiting，Worker B 已完成；A 再恢复会重复尝试插入 attempt 2 并触发主键异常。身份/状态和历史现在从持久层刷新；取得 lease 后再次读状态/checkpoint、核验授权与停止条件。相同完成命令返回原结果，不同命令不能恢复已完成 run。强制交错用例分别检查同 key 和不同 key。
7. **过期扫描覆盖正在提交的心跳。** `_expire_exhausted()` 原先无锁读取旧租约，再等待 heartbeat 的 UPDATE 锁，最后把已续租任务改为 dead_letter。复现用例在真实数据库中持有未提交心跳，通过 pg_stat_activity 确认等待交错；修复为 `FOR UPDATE SKIP LOCKED`，与普通 claim 的锁规则一致。

初始真实专项报告 `.local/quality-pilot/browser-g01-initial.xml` 为 6 failed / 6 passed，暴露 bootstrap 和缓存恢复问题；继续解除初始化阻断后依次发现长版本列、BOOLEAN 和外键错误，报告保留在本地。续租竞争的修复前报告 `.local/quality-pilot/browser-g01-heartbeat-race-before.xml` 明确记录断言失败：实际 dead_letter，预期 leased。失败证据未覆盖为成功结果。

## 最终验证

最终两个报告去重合计 **107 个不同用例全部通过**，没有 skip/error/failure：

|报告|结果|
|---|---|
|`.local/quality-pilot/g01-acceptance-eaxogixb/results.xml`|19 passed，145.79 秒，真实 PostgreSQL|
|`.local/quality-pilot/browser-g01-regression-final.xml`|88 passed，45.79 秒，SQLite、fake PG、编排/Worker/队列/Outbox/迁移回归|

中间阶段 14 / 18 项真实 PG 和 74 / 14 项相邻测试结果均不重复累加到最终数量。依赖产生 1 条 AnyIO BlockingPortal 弃用警告，无测试失败。

真实验收包括：全量 125 revisions 的 bootstrap 和重复运行、四连接并发入队、四个独立 Worker 进程处理 20 条任务、租户任务不被跨界领取、四连接竞争 GraphRun lease/启动及 HumanTask、checkpoint 唯一追加、Outbox 四连接竞争 20 条事件和旧持有人拒绝、心跳/旧 token/过期接管、行锁超时后连接可继续使用、终止测试 backend 后未提交锁释放、未知 handler 结果转人工且不泄露异常正文，以及 Graph 子进程硬退出后的有效租约阻断和显式 recover/resume。

额外检查：12 个 Python 文件 AST、作用域 `git diff --check` 和新增文件空白检查通过；125 revisions 单 head、零迁移图错误；G01 任务卡 precision、browser registry 及原 registry 引用核对通过。本轮没有前端变更，未更新视觉基线。

汇总：`.local/quality-pilot/browser-g01-verification.json`；静态检查：`.local/quality-pilot/browser-g01-static.json`。

## 环境与清理

实际运行 PostgreSQL **16.15**、Psycopg **3.3.7**、Python 3.12 Windows。二进制从 PostgreSQL 官方下载页指向的 EDB 获取，使用来源及本机 SHA256 记录在 `.local/tools/g01-postgres/download.json`。仅解压本地工具和安装可选驱动至 `.local/vendor/g01`；没有安装系统服务、修改系统 PATH 或使用线上数据库 URL。

新增 `scripts/run_postgres_acceptance.py` 负责独立 initdb、回环端口、SCRAM 临时凭证、测试和 finally 关闭。默认测试目录没有配置时可 skip；显式入口要求真实连接成功，零测试/skip/失败不能算通过。重复运行方式见 `docs/runbooks/postgres-worker-acceptance.md`。

两次本轮创建的测试实例均已停止，没有 postmaster.pid；临时密码/连接 JSON 已移除，数据和日志仅在 `.local` 留作证据。所有随机测试 schema 在测试结束清理。当前 `.local/operations-policy.json` SHA256 始终为：

`9a173600d8b6defdc3daad504463ed8328395a178299160874b61b7922c3ee34`

没有真实平台访问、发稿、回复、账号操作或业务服务重启。

## 范围

G01 的 done 表示上述单机真实数据库场景已验收，不是全站零 bug 或生产部署承诺。多主机/高可用/长时间负载和网络分区仍需部署环境验证。Foundation 长 handler 仍须周期 checkpoint；GraphRunner 尚未接入生产业务，其长节点跨租约抢占、运行中 pause/cancel 及外部副作用 exactly-once 没有在本任务验收。不能据此把当前图 runner 直接接到平台动作。已有 SQLite schema 未被此次兼容修正自动转换。

本轮完成后 registry 为 50 done / 2 skipped / 9 planned；接着开发 G02 平台和账号分层调度。整个用户目标保持 active。
