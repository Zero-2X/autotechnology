# Foundation 数据库初始化

`alembic upgrade head` 仅执行 Python revision，不会自动执行之前接受的 SQL 基线。全新数据库使用统一入口：

```powershell
python scripts/bootstrap_foundation_db.py --database-url "sqlite:///local-foundation.db"
```

目标必须显式指定；上例会在当前目录创建本地测试数据库，不应在生产环境照搬。运行前确认目标并备份已有数据，使用独占维护窗口，不允许两个初始化进程同时执行。

入口顺序：固定白名单中的 12 个历史 SQL 文件（16 条幂等建表/索引语句），然后在同一连接执行 Alembic `upgrade head`。不插入业务种子，不删除表或数据。环境变量中的 DATABASE_URL 不会替换显式连接。

G01 增加真实 PostgreSQL 隔离验收，运行方式见 `docs/runbooks/postgres-worker-acceptance.md`。PostgreSQL 版本表在迁移事务中预建/扩为 VARCHAR(128)，允许仓库已有长 revision ID；历史 SQL 通过 SQLAlchemy 编译，避免 LIKE 中的百分号被 psycopg 当成占位符。

本次对两个无法在 PostgreSQL 空库运行的历史 Python revision 作最小兼容修正：`20260918_know_002` 的布尔 CHECK 改用 FALSE/TRUE；`20260921_feedback_exp_001` 移除引用非唯一 `(org_id,id)` 的无效外键，继续使用同 revision 已有的 tenant guard 和不可变触发器。不能通过追加后续 migration 修复“当前 revision 尚未执行成功”的空库阻断。既有 SQLite 已执行的 schema 不会被本入口重建；其旧外键结构没有在本次转换。常规已有库结构变更仍应使用审查后的增量迁移。

限制：`IF NOT EXISTS` 不是已有表结构校验器。旧环境若存在同名但结构不同的表，应先比较结构并编写审查过的增量迁移，不可依靠本入口自动修复。初始化不创建真实账号，也不启动 Worker。失败后检查数据库实际状态；SQLite DDL 的回滚行为依驱动而异，不宣称跨方言全程原子回滚。
