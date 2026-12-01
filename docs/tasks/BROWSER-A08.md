# BROWSER-A08 — 生产启动配置

状态：done（本机配置与隔离验证，未执行真实生产部署）。Owner：team/operations。依赖：BROWSER-A07。

## 实现规格

增加 WORKFLOW_MODE=development|production；缺省保持开发兼容，非法模式拒绝启动。生产模式始终禁用开发直发，即使继承 WORKFLOW_DEV_DIRECT_PUBLISH=1；接口、浏览器启动器及提交前复查使用同一规则。保留已审批的小红书自动提交和原有浏览器路径，不增加平台 API 发布。后台任务开关独立且可观察。

现有启动脚本增加明确模式和只检查配置入口。生产启动默认关闭评论自动任务和历史回执轮询，只接受显式参数开启；开发入口保留原默认值。端口复用核对本项目身份、运行模式与有效开关；不再按模型状态强杀端口进程。不输出凭据。为启动后的网页固定目标 API 地址，避免自定义生产端口失败时回落到 8000 开发服务。仍绑定回环地址；本项不是公网部署或身份权限验收。

allowed_paths：modules/operations/runtime.py、modules/operations/approvals.py、apps/api/main.py、adapters/platform_browser/operator.py、adapters/xiaohongshu/operator.py、scripts/open-platform-session.py、scripts/open-xhs-session.py、scripts/start-workflow.ps1、scripts/start-workflow-production.ps1、apps/web-console/src/index.html、apps/web-console/src/assets/runtime-config.js、packages/contracts/jsonschema/workflow-runtime.schema.json、tests/unit/operations/test_runtime.py、tests/integration/test_workflow_runtime.py、tests/integration/test_workflow_launcher.py、tests/integration/test_browser_job_binding.py、tests/integration/test_console_api_recovery.py、docs/runbooks/workflow-production.md、docs/tasks/BROWSER-A08.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/evidence/browser-a08.md、docs/repo-inventory.md。

契约：新增 workflow-runtime.schema.json 和只读 /internal/operations/runtime；仅含服务身份、工作区指纹、模式、有效开关。浏览器任务新增可选 runtime_mode，缺省使用当前进程模式，生产任务在复用的开发 worker 中也不能获得直发豁免。无数据库迁移；原有任务数据及发布回执保留。模式只在进程启动时选择，切换前需停止本工作区原服务和浏览器 worker，不做运行中热切换。

## Given–When–Then

1. 生产模式继承开发直发变量 → API/启动器/执行器检查 → 不跳过审批，不接受旧任务的直发许可。
2. 已审批小红书任务且运营策略允许 → 生产提交前复查 → 保留现有自动提交能力；审批失效则停止。
3. 启动生产入口 → 缺省配置 → 开发直发及评论、轮询默认关闭；显式开关独立启用后台任务。
4. API 端口为旧版本、其他工作区或不同模式 → 启动 → 拒绝复用，不停止外部进程。
5. 指定 API 端口不可用 → 网页连接 → 不回落到旧开发服务。
6. 配置检查 → 返回脱敏计划 → 不创建目录、构建网页、启动进程或修改调用者环境。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A08 --strict
python -m pytest tests/unit/operations/test_runtime.py tests/integration/test_workflow_runtime.py tests/integration/test_workflow_launcher.py tests/integration/test_browser_job_binding.py tests/integration/test_console_api_recovery.py -q

使用隔离临时文件、假浏览器、假启动命令和配置预览；不启停用户现有服务，不访问真实平台，不运行评论发送。

执行结果：186 项回归通过；网页与能力清单 26 项补充测试、最终运行模式 21 项测试通过。证据见 docs/evidence/browser-a08.md；启动说明见 docs/runbooks/workflow-production.md。

## 回滚

先停止本工作区服务和 worker，恢复原启动方式并重建网页。恢复前核对运营开关；旧版可能恢复开发直发默认。无数据迁移，保留任务、提交事实和回执，未知结果不得重发。
