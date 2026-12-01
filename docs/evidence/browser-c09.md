# BROWSER-C09 验收证据：隔离的可复现实验工作区

日期：2026-11-03

## 审计结论

- 原 `modules/qa/sandbox.py` 的默认执行器是宿主 `subprocess`。代码只以参数数组和 `shell=False` 启动进程；`network="none"` 及 CPU/内存值写入记录，但没有 OS/容器级网络、CPU 或内存隔离。因此它没有接入本任务的代码运行链路。
- FEEDBACK-EXP-001 是人工/模拟内容效果事实记录，不包含代码工作区或受限代码运行能力。
- 当前机器没有 Docker 或 Podman，实验 runner profile 和 digest 固定镜像也未配置。WSL 中有 Ubuntu 发行版，但没有把共享用户态 WSL shell 当作隔离 runner。

## 实现结果

- 内容工作台可按草稿和 C05 已批准底稿创建实验工作区，关联 Claim，保存假设、步骤、固定 seed、结构化命令、依赖锁文件、文件 SHA-256、镜像 digest、资源限制和稳定 manifest hash。
- SQLite workspace 版本和运行记录为租户范围、追加式、幂等；历史版本保留。列表不返回源码，只有已授权租户请求指定版本详情时才返回自己的代码快照。
- 每次保存和执行前由服务端读取 approved TopicBrief 并复验 C05 grounding/rights；伪造 Claim、rights 过期、危险路径/secret、已知网络模块、shell 拼接和超限输入被拒绝。
- Docker runner 仅在显式 `AKAGENT_EXPERIMENT_RUNNER_PROFILE=dedicated-docker` 和 `AKAGENT_EXPERIMENT_IMAGE_REF=<name>@sha256:<digest>` 配置后创建，不拉取镜像；每条 argv 在 `--network=none`、只读 rootfs、非 root、capabilities 清空、`no-new-privileges`、内存/CPU/PID 限制和超时内运行。没有配置时 API 持久化 `blocked / ISOLATED_RUNNER_UNAVAILABLE`，不回退到宿主 Python、PowerShell 或 WSL。
- 代码输出不回显到 API/UI；运行记录保存退出状态、hash、大小和私有引用。通过仅表示隔离命令退出码为 0，不自动证明技术 Claim，也不改 C05 或内容审批/发布状态。
- `resource:write` 管建档，`operation:run` 管执行；实验控件在 runner 缺失时禁用。

## 验证

- C09 专项单元/API/浏览器回归：`64 passed, 1 warning in 11.48s`。唯一警告为 Starlette/AnyIO `BlockingPortal` 弃用提示。
- C05/C07/C08、旧 QA sandbox 与 C09 交叉回归：`132 passed, 1 warning in 41.88s`。
- Python `py_compile`、`node --check apps/web-console/src/assets/studio-experiments.js`、目标 schema `Draft202012Validator.check_schema`、`python scripts/check_task_card_precision.py --strict --task BROWSER-C09 --registry docs/task-registry-browser.yaml` 均通过（`scoped=1 precise=1 gaps=0`）。
- `python scripts/check_task_card_registry_refs.py` 检查 `157` 个引用，`errors=0`。
- 390px 浏览器工作台无横向溢出，runner 未配置提示清楚，执行按钮为禁用状态；截图：`.local/quality-pilot/browser-c09/experiment-workspace-mobile.png`。
- 当前没有真实 Docker 镜像或专用 runner 主机，因此没有执行真实容器代码。需要在专用 runner 环境设置 `AKAGENT_EXPERIMENT_RUNNER_PROFILE=dedicated-docker` 和 digest 固定镜像后，另做容器端到端验收。

## 安全边界

Docker 容器仍共享宿主内核。本地实现要求明确的专用 runner profile，但不能从应用代码证明配置机器没有承载其它敏感服务；生产环境不得在共享敏感主机上运行不可信第三方项目。需要更强隔离时应接独立 VM 或 gVisor/Kata 后端。
