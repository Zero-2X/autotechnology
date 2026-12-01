# PostgreSQL 多 Worker 隔离验收

本入口建立临时 PostgreSQL 实例和随机测试 schema，只使用合成任务/事件。不会读取 `DATABASE_URL`，不会连接账号、启动业务 Worker 或执行平台动作。发布方式仍为既有浏览器流程。

## 准备与运行

从 [PostgreSQL Windows 下载页](https://www.postgresql.org/download/windows/) 指向的 [EDB 二进制页](https://www.enterprisedb.com/download-postgresql-binaries) 取得便携 ZIP，解压 `pgsql/bin`、`pgsql/lib`、`pgsql/share`。本次实际使用 PostgreSQL 16.15；下载元数据及本机 SHA256 存于 `.local/tools/g01-postgres/download.json`，该哈希是本机记录，不是厂商签名校验。

驱动使用 [Psycopg 官方安装方式](https://www.psycopg.org/psycopg3/docs/basic/install.html)，作为可选依赖单独安装，不改变项目默认运行环境：

```powershell
python -m pip install --target .local/vendor/g01 -r requirements-postgres.txt
python scripts/run_postgres_acceptance.py --binary-dir .local/tools/g01-postgres/pgsql/bin --driver-dir .local/vendor/g01
```

入口要求已存在的二进制，不下载或安装系统服务。每次在 `.local/quality-pilot/g01-acceptance-*` 创建独立数据目录，生成一次性密码，通过 SCRAM 连接，仅监听 `127.0.0.1` 的临时端口。结束时停止本次实例并删除明文密码/连接配置；保留数据、日志及报告供审阅。`initdb` 不支持以 root 身份运行的系统需使用普通用户。

每次运行输出 `pytest.log`、`results.xml`、`summary.json`、`server.log` 和 `control.log`。缺驱动、连接失败、失败用例、跳过用例或零测试均不能作为成功。不要把连接配置放入 Git、业务配置或报告。Windows 启动使用文件日志而非 PIPE，避免服务继承句柄令父进程等待不退出。

已有专用回环测试实例也可直接验收：

```powershell
python -m pytest tests/postgres --postgres-config <仅供测试的连接JSON绝对路径> -q
```

JSON 字段为 `host`、`port`、`dbname`、`user`、`password`；host 必须为回环地址。这里的用户需要在该专用数据库中创建 schema，连接中断用例需要终止该用户自己的测试 backend。不要授予应用线上连接额外权限来满足测试。

## 覆盖与部署边界

- Foundation：真实全量 bootstrap/重复执行，已有短版本列扩容，并发幂等入队、四个独立 Worker 进程执行、租户隔离、续租/过期接管/旧 token 拒绝、锁冲突与断线回滚、未知结果转人工，以及四连接 Outbox 竞争。
- Orchestration：四连接启动幂等、图状态跨实例刷新、取得 lease 后再次核验、相同恢复命令回放、人工任务竞争、checkpoint 追加冲突、硬退出后租约阻断及显式恢复。
- Heartbeat：实际行锁下重现“续租尚未提交、扫描读到旧租约”的交错，扫描不得将有效续租任务送入死信。
- 数据约束：版本化 experiment 可以有多条版本，样本仍由 tenant guard 和 append-only trigger 约束，错误租户不能插入。

初始化必须在独占迁移阶段完成，Worker 使用不同且稳定可辨的身份和各自连接。Foundation 长 handler 必须周期调用 `context.checkpoint()`，心跳间隔必须小于租约；本次合成 handler 很短。GraphRunner 的业务/HTTP/UI composition 仍未部署，本机测试不证明长节点跨租约抢占、运行中 pause/cancel、进程网络分区或外部副作用 exactly-once；这类接入必须另行验证，不能直接把测试 runner 接到平台动作。

Outbox 只是内部事件通知；合成接收器没有调用平台接口。它遵循至少一次交付，业务消费者仍需幂等。单机 PostgreSQL 16.15/驱动 3.3.7 的验收不等于多主机、高可用、灾备、长期压力或真实平台送达认证。
