# BROWSER-C09 — 隔离的可复现实验工作区

状态：done（本地实现；真实 Docker 主机待验收）。Owner：team/content-studio、team/qa、team/web-console。依赖：BROWSER-C01、BROWSER-C05、BROWSER-C08、QA-003。

## 现状与目标

C05 已提供经审批的技术 Claim/Evidence 底稿，C08 为具体内容版本保存作者声明的实验贡献。QA-003 有结构化命令、哈希、配额和输出引用契约，但当前 `SandboxService` 默认使用本机 `subprocess`；`network=none`、CPU/内存值未由操作系统强制，不能作为隔离运行时直接接入内容工作台。C09 在工作台中保存可复现的实验规格与不可变输入快照，并只允许通过显式配置且经服务端确认的隔离容器 runner 执行。

## 范围与边界

- 实验工作区绑定本地草稿、同租户已批准的 C05 TopicBrief 和其中明确存在的 Claim key；保存假设、实验步骤、固定随机种子、镜像 digest、依赖锁、结构化命令及输入文件快照。
- 工作区与运行记录租户隔离、追加式、幂等；任何修改形成新版本，旧版本和对应运行仍可回看。文件、命令、镜像及运行限制共同组成稳定 manifest hash。
- 输入只允许受限数量/大小的 UTF-8 文本文件和固定 allowlist 命令；拒绝越界路径、secret/token/PEM、已知网络模块和 shell 拼接。运行前由服务端核验 TopicBrief 当前 grounding/rights。
- 运行仅允许配置的、digest 固定的隔离容器：`--pull=never`、`--network=none`、只读 rootfs、去除 capabilities、`no-new-privileges`、非 root 用户、CPU/内存/PID/时间限制、无 secret mount。工作区仅挂载为临时目录；输出仅保留 hash 与私有引用。
- Docker 仍共享宿主内核；服务端只在显式 `AKAGENT_EXPERIMENT_RUNNER_PROFILE=dedicated-docker` 与 digest 固定镜像配置同时存在时创建 runner。生产环境必须给它配置专用运行主机；不得在承载敏感 API/密钥的共享主机运行不可信第三方代码。更强对抗环境应使用独立 VM 或 gVisor/Kata 等隔离后端。
- 本机未配置容器 runner 或镜像 digest、运行时不可用、runner 返回的隔离属性不匹配时，记录 `blocked` 和明确原因；绝不回退到普通 `subprocess`、WSL shell 或宿主 Python。
- 本功能不自动写回 C05 Claim/Evidence、不批准内容、不产生原创认证，也不发布、采集外站或调用真实平台。运行通过仅表示该隔离运行任务退出码为 0，不代表 Claim 正确。
- 当前开发环境没有 Docker/Podman；只验收 fail-closed 行为和 fake runner 合约，真实容器执行保持待部署专用 runner 主机验证。

## 实现规格

- 新增 `modules/content_studio/experiments.py`，复用 CanonicalContent SQLite 连接和事务锁，建立租户范围的 workspace version、run、idempotency 表及 UPDATE/DELETE 阻断触发器。
- 新增 `modules/qa/container_runner.py`。命令使用参数数组和 `shell=False` 调用固定 Docker CLI；需显式设置 `AKAGENT_EXPERIMENT_RUNNER_PROFILE=dedicated-docker` 和 `AKAGENT_EXPERIMENT_IMAGE_REF=<name>@sha256:<digest>`，`AKAGENT_DOCKER_EXECUTABLE` 可选覆盖 CLI 路径。镜像必须已在 runner 主机本地存在；不会拉取镜像。容器使用上述网络、文件系统、身份、资源和超时限制。缺少配置、docker executable 或隔离前置校验时返回可审计的 blocked 结果。
- 新增 `experiment-workspace.schema.json`，严格限制输入、manifest 和运行结果字段；列表和运行响应不输出代码文件正文或 stdout/stderr 原文，只提供每个文件 SHA-256、大小、manifest hash、状态、私有输出引用和服务器审计字段。仅授权租户通过显式版本详情读取自己的工作区代码快照。
- API：`POST /internal/content/studio:experiments` 创建不可变版本；`GET /internal/content/studio/experiments?draft_id=...` 列出租户内版本/运行；`GET /internal/content/studio/experiments/{workspace_id}/versions/{version}` 读取明确选中的文件快照；`POST /internal/content/studio/experiments/{workspace_id}:run` 运行指定版本。建档/读取要求 `resource:write`/`resource:read`，执行要求 `operation:run`。
- 每次写入/运行由服务端读取并复验 TopicBrief、Claim、grounding 和 rights；不接受客户端提供 tenant、actor、trace、审核状态、输出状态或隔离断言。`Idempotency-Key` 重用载荷不一致时冲突。
- 内容工作台增加实验工作区入口、规格/代码文件编辑、Claim 关联、固定环境信息展示和版本/运行历史。未配置 runner 时显示“运行环境未配置，未执行”，运行动作保持禁用或返回 blocked；状态不改变内容审批/发布。
- 本地镜像摘要只用于追踪；不得因配置或启动 runner 自动拉取镜像。输出超过大小上限时截断并标记，原文不进入 API/UI 报告。

## Given–When–Then

1. 同租户存在当前有效的 approved TopicBrief → 创建工作区并绑定其中 Claim → 返回版本 1、服务端 manifest/input hash 和文件清单；代码正文不回显到列表/历史接口。
2. 同幂等键同载荷重试 → 创建/运行 → 返回相同记录；同键异载荷 → 请求 → 冲突且不新增版本或运行。
3. 编辑工作区 → 保存 → 新版本追加，旧版本及其运行保持不变；跨租户读取、修改或运行 → 请求 → 返回 not found/tenant error。
4. 提交不存在的 Claim、过期/撤销 rights、未批准 brief、secret 文件、网络模块、越界路径、shell 字符串、超限输入或伪造隔离字段 → 保存/运行 → 拒绝且不调用 runner。
5. 容器 runner 未配置或容器策略属性不符合契约 → 请求运行 → 保存 blocked 证据，不启动宿主 Python/WSL/shell；不得展示为通过。
6. 测试 fake runner 返回网络 none、secret mounts 空、固定镜像 digest 和满足配额的合法结果 → 运行 → 服务端校验后保存不可变 run 记录，stdout/stderr 仅哈希/私有引用；错误、超时或超限不能被记为通过。
7. 390px 内容工作台 → 创建/查看工作区和运行历史 → 无横向溢出，人工审核、内容状态和平台发布能力不受影响。

## 验证

- 单元：manifest/文件 hash 稳定性、严格字段、大小/路径/secret/网络检查、租户、版本/幂等、追加式表、runner 属性与状态校验、未配置 runner fail-closed。
- API 集成：C05 current-rights happy path 与失效拒绝、权限、租户、客户端身份/结果伪造、历史版本、无 runner 阻断及 fake runner 成功/失败/超时。
- 浏览器：创建/查看/版本/运行状态、未配置提示、390px 无溢出；无外站、发布、客服请求。
- 运行 Python 编译、前端 `node --check`、目标 JSON Schema 校验、任务卡精度检查和相关单元/API/UI 回归。使用合成 TopicBrief/SQLite/fake runner；因当前机器无 Docker/Podman，不执行真实容器代码。

## 实施与验收结果

已新增追加式 `ExperimentWorkspaceService`、manifest/run schema、容器 runner、租户/API 权限和内容工作台实验面板。每次写入和运行前重验 C05 grounding/rights；工作区保存源码快照并按 manifest hash 固定实验版本。runner 只有在专用 Docker profile 和 digest 固定镜像同时配置后才可用；未配置时执行被记录为 blocked，不启动宿主代码。内容审批、C05 事实和发布状态不受实验结果影响。

C09 专项回归 **64 passed, 1 warning**；C05/C07/C08、旧 QA sandbox 与 C09 交叉回归 **132 passed, 1 warning**。Python 编译、前端语法、schema、任务卡精度及注册表引用检查（157 checked, 0 errors）和 390px 浏览器验收通过。没有真实 Docker/Podman 或专用 runner 主机，本地未执行容器代码。截图与详细审计见 `docs/evidence/browser-c09.md`。Docker 共享宿主内核，生产环境专用 runner 主机或更强 VM 隔离仍是运行不可信代码的必要部署边界。

## allowed_paths

`modules/content_studio/experiments.py`、`modules/content_studio/__init__.py`、`modules/qa/container_runner.py`、`apps/api/main.py`、`modules/iam/domain/console_permissions.py`、`packages/contracts/jsonschema/experiment-workspace.schema.json`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/studio-experiments.js`、`tests/unit/content_studio/test_experiments.py`、`tests/unit/qa/test_container_runner.py`、`tests/integration/test_studio_experiments.py`、`tests/integration/test_studio_experiments_ui.py`、`tests/unit/iam/test_console_permissions.py`、`docs/tasks/BROWSER-C09.md`、`docs/evidence/browser-c09.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。
