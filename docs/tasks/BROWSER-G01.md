# BROWSER-G01 — PostgreSQL 多 Worker 验收

状态：done（单机回环真实 PostgreSQL 隔离验收，不代表生产部署）。依赖：W02/W03 持久化适配器及 Foundation 队列/Worker/Outbox。现有浏览器发布路径保持不变。记录：`docs/evidence/browser-g01-audit.md`。

## 实施前审计

W02/W03 的 PostgreSQL 覆盖使用 fake DB-API，Foundation 的主要集成测试使用 SQLite。本机没有可用数据库或容器 CLI。使用 PostgreSQL 官网链接的 EDB Windows 便携二进制，在工作区 `.local` 中建立独立回环测试实例；驱动也安装到 `.local/vendor/g01`。不读取部署数据库 URL，不触碰账号、当前规则文件或用户业务库。

## 实现规格

1. 增加显式选择的真实 PostgreSQL 集成套件；默认测试可跳过，显式运行必须连接成功，不能把 fake 或 skip 当作通过。每项测试创建随机隔离 schema，连接设置锁和语句超时，结束关闭连接并清理本次 schema。
2. 用实际 Foundation bootstrap 建库，覆盖重复初始化、队列幂等、多个独立连接/进程同时领取、租约心跳及过期后的旧 token 拒绝、租户隔离、Worker 成功/失败路径与 Outbox 竞争。事件消费只使用合成接收器。
3. 用真实 PostgreSQL 验证 GraphRunner/Checkpoint/HumanTask 的重启恢复、幂等、并发领取及人工接管。遇到真实失败先保留复现，再最小修复 SQL 方言、事务或竞态；不扩大到平台发布改造。
4. 覆盖锁超时和数据库连接中断，检查失败后回滚/重建连接及显式恢复。未知外部动作不得自动重放。初始化在独占迁移阶段完成，Worker 复用已迁移 schema。
5. 记录数据库/驱动版本、并发数量、真实执行结果和局限；单机回环验收不等于多主机生产部署、长期负载或真实平台送达验收。

## Given–When–Then

1. 给定真实 PostgreSQL 空 schema → 执行 Foundation bootstrap 两次 → 版本一致、已有数据保留、队列与租约表可用。
2. 给定同租户待执行任务 → 多 Worker 同时竞争 → 每个任务仅一人取得有效 lease；过期接管后旧 token 不能续租或提交。
3. 给定已有图/人工任务 → 新连接重建服务并竞争恢复/领取 → 历史和租户隔离保留，同一动作不重复执行。
4. 给定被锁定行或中断连接 → 发起操作 → 明确失败、事务不悬挂；新连接能读取已提交数据，恢复遵循既有显式步骤。
5. 给定合成 Outbox 事件及多个 Worker → 并发认领与完成 → 无同时重复认领，租户限定生效，旧持有人不能覆盖新持有人。

## 验证

新增真实 PG 专项测试；运行相邻 SQLite/fake-PG/Worker 回归。检查 AST、任务卡精度、registry 引用及作用域差异空白。测试期间记录现有 operations policy 哈希；结束关闭本轮便携实例。真实测试证据、启动/重跑方法及剩余部署边界写入 `docs/evidence/browser-g01-audit.md`。

## 实现与最终结果

修复 bootstrap 百分号、长 revision 列、BOOLEAN CHECK、无效 experiment 外键、队列 PostgreSQL 方言/并发幂等、GraphRunner 跨实例旧状态，以及过期扫描覆盖未提交心跳。新增可选驱动依赖、独立数据库验收入口及 `tests/postgres` 套件。

19 项真实 PG + 88 项相邻回归最终去重为 107 项，全通过；四个独立 Worker 进程执行 20 个任务，独立连接竞争图、人工任务与 Outbox；硬退出、锁超时和连接中断均使用真实数据库。12 个 AST、任务卡/registry/迁移图及差异检查通过；实例停止、临时明文配置已清除、业务 policy 哈希不变。详细报告与局限见审计/运行手册，不宣称多主机、长节点抢占或真实平台送达已验收。
