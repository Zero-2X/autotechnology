# AI 跨境技术内容自动化工作流

## 当前状态

内容质量后续增量：新稿加入一次有界自动修订，保留来源摘录及问题清单；草稿可重新检查当前正文。内容工作室增加按账号与作品隔离的效果记录，已保存 Jev 旧视频的官方页面基线（326 播放、9.54% 完播、58.12% 的 2 秒跳出）。图片改为预览选择，避免跨主题导入错误素材；备份导入上限调整为 128 MB，并以实际约 51 MB 数据完成导入验证。详见 [Jev 内容质量试点](docs/jev-content-quality-pilot.md)。

2026-10-15 内容质量增量：后台新增普通读者、开发者、企业客户受众，场景故事、选择对比、误解拆解、技术速读形式，以及四种配图风格。图文分页和视频分镜可查看、导出，并用已生成图片组装字幕 MP4 预览。Jev 三类试点草稿已保存，新增三张内置 ImageGen 配图；一条 43 秒字幕图片序列已通过页面导入系统合成旁白、重新编码并保存为草稿素材，带 AAC 音轨。旁白支持自录或已获授权的 WAV / MP3；更换会撤销审批，过长时提示调整时长。客服增加账号口吻、套话改写和承诺检查，保留原来的评论去重与回查。详见 [Jev 内容质量试点](docs/jev-content-quality-pilot.md)。这些是制作与本机功能验收，尚不能证明实际浏览量改善。

历史目录基线分类为 `planning-and-contract-baseline`；当前已存在领域实现和迁移。
截至 2026-09-21，V2.4 注册表有 137 项 done、20 项 planned；V3 编排注册表有 34 项
done、4 项 blocked。当前总计 171 done、20 planned、4 blocked；blocked 项均依赖
EXT-ACCOUNT-001 的真实主体、授权和平台 Sandbox 证据。
已实现内容链、无账号交付、Media、Analytics、核心 Feedback 和 Fake/manual Support。
Account/OAuth、MFA、平台 Fake 与 Live Feedback 有本地准备性实现，尚未通过真实验收。
V3 的 account-free 编排、状态、LangChain 端口和内容图已完成本地验收，真实 LangGraph
组合入口为 `orchestration/langgraph_adapter.py`；后续只推进外部账号门禁及部署环境验证。

当前本机运行（2026-10-14）：抖音 Jev 视频已经通过官方作品管理页核实发布，并记录视频 ID `7696312218916310308`。该作品的两条真实评论已完成发送与刷新回查；后续调度扫描未重复发送。客服收件箱提供按账号、按作品的自动回复设置与持久化回执，默认每 30 分钟检查、每批一条、每日最多 10 条、同账号至少间隔 120 秒。当前允许回复时段为 Asia/Shanghai 的 09:00–21:00。知识不足、投诉、退款、隐私与无法理解的图片表情转人工。后台需持续运行；本机启动脚本设置 `COMMENT_AUTOMATION_ENABLED=1`。

小红书按用户要求保持暂停自动发布和回复。YouTube、TikTok 已有隔离浏览器与上传适配，真实发布仍待对应账号首次登录和平台回查；X、LinkedIn 当前运营规则限制为人工操作。现有内容生成、素材导出、官方 API 适配器与账号矩阵继续保留。文字由配置的服务器端模型 API 生成；AI 图片强制通过 Codex 会话内置 ImageGen 生成并导入，网页只准备图片提示词，不调用图片生成 API。

开发启动脚本设置 `WORKFLOW_DEV_DIRECT_PUBLISH=1`。发布和回复均在最终点击前检查最新运营规则；同一内容/平台/账号或同一评论的占位、未知结果与回查证据持久化保存，页面或进程中断后不会盲目重发。详细操作见 [抖音评论自动回复](docs/douyin-comment-automation.md)。本机浏览器实测不等于所有平台已获官方接口授权；完整多平台媒体上传与真实 PostgreSQL 双 Worker 并发等生产环境验收仍需独立证据，不能把 SQLite 测试描述为生产并发验证。

最新业务运行说明见 `docs/网页管理后台测试说明.md` 和 `docs/真实账号自动化运营操作手册.md`；历史 Foundation 审计见
`docs/audits/foundation-overall-audit-2026-09-16.md`。机器状态分别以两份任务注册表为准。

## 机器真源

- `docs/task-registry.yaml`：V2.4 任务唯一机器注册表。
- `docs/task-registry-langgraph-v3.yaml`：V3 编排增量任务机器注册表。
- `packages/contracts/`：JSON Schema、事件和 OpenAPI 契约。
- `packages/db/migrations/versions/`：已实现的版本化迁移；`planned/` 仅为计划引用。
- `docs/repo-inventory.md`：FOUND-000 文件清点与兼容/禁止覆盖边界。
- `docs/governance/branch-protection-baseline-v1.yaml`：分支保护基线。

## 目录原则

`apps/` 是运行入口，`modules/` 是逻辑边界，`adapters/` 只实现 Port，`packages/`
提供有明确归属的共享契约或工具。领域规则不得依赖 FastAPI、ORM、供应商 SDK 或
其他模块的基础设施；前端不得直接连接数据库。

## 本地验证

```text
python scripts/repo_inventory.py --check
python scripts/check_plan_consistency.py --strict-contracts
python scripts/check_task_card_registry_refs.py
python scripts/check_openapi_contract.py
python scripts/check_foundation_contracts.py
```

## 本地运营后台

```powershell
.\scripts\start-workflow.ps1
```

默认打开 `http://127.0.0.1:8766/`，同时启动 API。文字模型的凭据目标必须通过 `MODEL_PROVIDER` 显式选择；本机启动脚本在检测到 `OPENAI_API_KEY` 时设置 `zpproxy`，并为多平台生成保留 240 秒服务端等待时间。一次选择超过两个平台时，内容工作室会按每批两个平台顺序请求模型，并对可重试的瞬态错误再试一次，再按平台顺序合并；如果代理仍拒绝某个批量响应，会把该批次拆成单平台请求后再合并，仍失败就保留表单而不落保存。未配置模型时内容工作室可生成明确标记的本地模板；已配置模型但调用失败或缺少所选平台文案时会报错并保留表单，不会悄悄保存通用模板。客服收件箱默认生成回复草稿并由人工复制发送；小红书导入稳定消息 ID、人工标为低风险并打开运营规则后，操作者可以主动触发受控浏览器回复，仍需回查结果。平台浏览器登录会话使用按平台/账号隔离的本机目录保存；发布任务先填入官方页面，再按开发开关决定自动点击或停在确认前。连接与设置中的运营规则卡片提供每日/每周限额、紧急停止和浏览器直发策略；生产/非开发自动提交默认关闭，开发启动脚本会显式启用直发测试，但仍保留紧急停止、每日/每周限额、真实配图/视频和结果回查。跨平台策略和客服路径见 `docs/客服回复策略方案.md`、`docs/运营规则与跨平台低风险操作.md`。

内容工作室支持一次输入生成小红书、抖音、YouTube、TikTok、X 和 LinkedIn 变体。可以粘贴海外技术资料，或点击“读取公开摘要”获取受限的公开页面快照；填写来源链接时必须提供摘录，避免仅凭 URL 猜测内容。系统记录来源哈希、使用依据、具体待复核项和编辑质量信号；质量分数只用于发现短稿、套话、证据不足和缺少视频素材的草稿，不是 AIGC 检测结论。待审批草稿可以逐个平台修改标题、正文和话题。审批前须人工勾选事实、各平台文案、来源权利和素材检查；外部资料还须填写使用依据。审批记录与当前草稿一同保存，修改文案或更换素材会使审批失效，旧版缺少审批记录的“可发布”草稿会退回待审批。API 发布预览和执行也会检查目标平台的审批记录。

**图片必须使用 Codex 会话内置 ImageGen 生成。** 后台只生成每个平台的图片提示词和临时 SVG 占位图，不调用 OpenAI、代理或其他图片 API。复制草稿中的 ImageGen 提示词，在 Codex 会话生成图片，再按平台分别导入草稿；如果生成文件已复制到工作区 `assets` 并登记在 `imagegen-manifest.json`，内容卡片会显示“导入已生成”按钮，直接完成压缩、来源标记和草稿保存。导入时确认来源；自有素材也可导入，但不会被标记为 Codex 生成。多平台草稿不会把一张图自动当成所有平台的成品。优先使用 GPT Image 2.5；若内置工具没有模型选择参数，就记录实际模型未确认，不把它标为 2.5。此规则也写入仓库 `AGENTS.md` 和个人 `akagent-content-workflow` skill。文字模型仍通过服务端 API 调用，浏览器不会接触 Token。

小红书草稿 `CNT-001` 的竖版样张已按此流程生成并导入；项目资产位于 `apps/web-console/src/assets/rag-knowledge-evaluation-cover-web.jpg`，提示词、原图哈希与模型确认状态见 `docs/asset-provenance/rag-knowledge-evaluation-cover.json`。开发直发验收可直接提交；生产/非开发仍需人工审核后才可发布。

当前还保留了一张通过 Codex 内置 ImageGen 生成的横版 RAG 评估图，位于 `apps/web-console/src/assets/rag-evaluation-field-note-landscape.png`，可从内容工作室导入 YouTube、X 或 LinkedIn 变体；来源记录见 `docs/asset-provenance/rag-evaluation-field-note-landscape.json`。

视频平台的测试素材也可以在内容工作室的“视频素材”入口点击“用已导入 ImageGen 素材组装测试视频”。后台只做本地图片拼接和 MP4 编码，不调用图片或视频生成 API；生成文件写入 `.local/generated-media/`，并保存输入图片哈希、尺寸、时长和来源记录。当前验收样例包括竖版 `1080x1920` 和横版 `1280x720`，可直接填入抖音、TikTok 或 YouTube 的浏览器发布任务。

连接与设置中的“平台 API / 浏览器会话”只显示配置状态、平台类型和所需环境变量，不保存 Token。X 使用 `PLATFORM_X_ACCESS_TOKEN` 调用官方发帖接口；有配图时按官方 v2 分片流程 `initialize → append → finalize` 上传 JPEG/PNG，拿到媒体 ID 后再创建帖子，上传失败会停止发帖。LinkedIn 使用 `PLATFORM_LINKEDIN_ACCESS_TOKEN`、`PLATFORM_LINKEDIN_AUTHOR_URN` 和经平台支持的 `PLATFORM_LINKEDIN_VERSION`（YYYYMM）；单图帖子先通过官方 Images API 上传并确认图片可用，再用图片 URN 创建帖子。多图草稿仍需在官方工作台发布。YouTube 官方适配器使用 `PLATFORM_YOUTUBE_ACCESS_TOKEN`，发布包需要 `video_path`；TikTok Direct Post 使用 `PLATFORM_TIKTOK_ACCESS_TOKEN`，发布包可使用 `video_path` 或 HTTPS `video_url`。抖音官方适配器使用 `PLATFORM_DOUYIN_ACCESS_TOKEN`，先通过 `/video/upload/` 上传服务端本地视频，再调用 `/video/create/`。这些平台均需要相应权限、用户授权和平台审核；没有可用 Token 时，账号矩阵可为抖音、YouTube、TikTok、X、LinkedIn 打开隔离的官方浏览器会话，后台填入对应文本或视频，状态写入可回查的 browser job；开发直发才允许自动点击发布。开发直发启动后先由服务端原子占用“内容 × 平台 × 账号”发布键，再持久化为 `dispatching`；页面刷新会继续回查 job，重复点击会复用原 job。点击发布后若浏览器异常中断，状态会进入“结果需核实”，不会把它当作可安全重试的失败；浏览器会话还会保留最近一次提交的任务 ID 和 `publish_submitted/submitted_unknown` 标记，避免登录状态轮询覆盖发布证据。内容工作室的 `video_url` 与 `video_path` 只能选一个；没有可用视频时发布预览会提示补齐素材。多平台草稿在发布中心逐平台选择预览，并匹配已登记的该平台账号和对应变体。执行 API 或浏览器发布仍需引用服务器端已审批的 `content_id`，并通过运营限额与紧急停止检查。

多平台草稿生成后，可在内容卡片的“视频素材”入口逐个平台补充或更换视频。修改会撤销旧审批；发布预览由服务端检查本地文件是否存在且非空，TikTok 的 HTTPS 视频链接只确认格式，不声称已验证远端可访问。

没有 API 配置时，平台发布预览会直接出现“打开独立官方会话”入口；发布中心的未登记平台还提供“直接登录”，会先建立待补资料的本地账号，再打开对应官方会话。同一条已保存的变体和素材会交给对应的持久化浏览器任务处理，避免在账号矩阵、预览和发布页之间反复切换。首次登录窗口检测到登录完成后会自动关闭并释放配置锁，后续发布任务可以直接复用该会话。

TikTok 和 YouTube 的官方视频提交记录由本地 API 服务每 30 秒自动回查，后台页面打开时也会回查，可在发布中心手动触发。每轮每个账号最多查询一条记录；未配置官方账号 Token 时不发起平台请求。TikTok 使用 `publish_id` 查询最终结果；YouTube 使用视频 ID 查询上传与处理状态。提交成功只显示“待平台回执”；平台确认完成后才标记该平台已核实，并保留可见范围信息。多平台内容仅在所有目标平台都核实后标记“已发布”。本机启动脚本启用后台回查；使用其他启动方式时需设置 `PUBLISH_RECONCILIATION_ENABLED=1`。自定义 bridge 无法自动回查；小红书仍需在官方页面核实结果。

API 发布会先在 `.local/publish-receipts.sqlite3` 占用当前内容、平台、账号与审批版本的发布键，再调用平台。平台返回编号后服务端先保存回执，再答复网页；网页在保存草稿前中断时，刷新页面可恢复回执，重复请求只返回原回执，不再次发帖。若网络中断导致平台结果不明，页面会显示“需核实”及已知的部分对象编号，禁止自动重发；这类情况要先到平台核对。回执库不存账号 Token。

多个后台标签页共用一份服务端草稿。保存时提交读取到的修订号；若别的窗口已更新，服务端拒绝旧版本覆盖，并提示先备份当前窗口数据再刷新。

“试点与排期”页面支持建立本地单账号/多账号试点，设置负责人、替补、发布上限和停发条件，并逐条登记内容计划、开始/停止/完成状态和复盘记录。试点数据只写入 `.local/pilot-runs.json`，不包含密码、Cookie、Token，也不会自动触发平台动作。

后台数据会同步写入本机 `.local/workflow-state.json`。发布中心在人工确认平台发布后可以登记对象 ID 或链接；客服收件箱支持导入复制的真实评论/私信、生成草稿、复制回复并登记已发送。设置页提供本机自检，它只读取本地 API、运营规则、浏览器依赖和 ImageGen 素材，不把“自检通过”当成外部平台已验收。

## 任务流程

一次只实现一个精确 TASK-ID。开始前读取任务卡、注册表、ADR、契约和当前清点；
完成后更新证据、迁移清单、契约清单和测试结果。无真实账号阶段仅允许 synthetic、
manual_export 和 simulation，不读取、生成或保存真实 Token。

## 贡献边界

提交前阅读 `CONTRIBUTING.md` 和 `CODEOWNERS`。目录移动、模块重命名、跨模块依赖
或技术栈扩展必须先更新 ADR/任务卡，并保持已有契约和迁移历史可追溯。
