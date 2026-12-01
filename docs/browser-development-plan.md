# 浏览器运营增量开发清单

更新：2026-11-03。完整承接本轮分析清单，不以本轮完成的子集替代目标。

用户约束：保留并完善现有浏览器自动发布和账号管理；不新增/迁移到平台 API 发布；A02、A03 跳过。模型调用和本机前后端接口继续使用。既有平台暂停/人工策略继续有效。

A04/A05/A07 已改为浏览器会话绑定、失效恢复、可见范围检查。G02 按浏览器平台/账号/Worker 资源调度，不引入发布应用 API 配额系统。A06 不申请平台发布 API。

机器状态：`docs/task-registry-browser.yaml`（JSON 是 YAML 兼容格式）。未开始的任务在开工前逐项建立任务卡，不为未知实现编造完成证据。后续合作工作区 G09 不重新引入本次跳过的 A03 档案建设。

|任务|内容|状态|
|---|---|---|
|A01|平台能力与证据清单|done|
|A02|首批平台、账号、栏目与负责人|skipped|
|A03|账号来源与授权档案|skipped|
|A04|浏览器账号与会话绑定|done（本地验证）|
|A05|浏览器会话失效与恢复|done（本地验证）|
|A06|现有平台操作能力与限制|done（本地验证）|
|A07|浏览器发布可见范围检查|done（现有能力、本地验证）|
|A08|生产启动配置|done（本机配置、隔离验证）|
|A09|后台身份及角色权限|done（本机身份、隔离验证）|
|A10|发布异常恢复|done（本机协议、隔离验证）|
|A11|账号健康与紧急停止|done（本机状态、隔离验证）|
|A12|备份恢复和敏感数据边界|done（本机业务、隔离恢复演练）|
|C01|来源库与采集依据|done（本机材料、授权及隔离网页/恢复验收）|
|C02|增量采集与去重|done（本机实现、隔离验证）|
|C03|双向选题池|done（本地实现与隔离验收）|
|C04|选题评估与人工调整|done（C03 候选桥接、人工评分与当前授权复核已验收）|
|C05|事实底稿与证据定位|done（34 项单元/集成/UI/离线恢复验收）|
|C06|术语和翻译记忆接入|done（72 项专项测试通过）|
|C07|跨语言事实一致性|done（73 项 QA/API/UI/C05/C06 专项回归通过）|
|C08|原创贡献记录|done（109 项 C05/C07/C08 与 CanonicalContent 专项回归通过）|
|C09|隔离的可复现实验工作区|done（本地实现、fail-closed；专用 runner 主机待验收）|
|C10|栏目与系列管理|done（栏目/系列 API、双语集稿、受控生成栏目；56 项专项与 C03/C08/C09 浏览器回归通过）|
|C11|版本差异与审批失效|done（本机追加修订、审批绑定与 102 项专项回归通过）|
|C12|更正撤稿影响追踪|done（显式来源关联、追加式影响扫描与人工处置、浏览器回执只读关联、C11/C12 离线恢复和 78 项邻接回归通过）|
|W01|Agent 输入输出契约|done（schema 快照/hash、格式校验、Runner 统一验证；39 项 Agent 单元/集成通过）|
|W02|生产持久化检查点|done（SQLite 跨实例恢复、版本化初始化、tenant 幂等与过期 lease 接管；26 项 orchestration 回归通过；真实 PostgreSQL 部署验收待提供环境）|
|W03|补证据和人工接管分支|done（HumanTask 持久化/条件领取、Evidence/Review GraphInterrupt、授权恢复和 QA fail-closed；33 项专项回归通过；真实 PostgreSQL/API/UI 接入待验收）|
|W04|任务成本及重试预算|done（AgentRunner 限额校验、默认关闭/最多 3 次瞬态重试、单次计量与 94 项邻接回归；生产 Provider 和跨进程总账待接入）|
|W05|外部内容指令隔离|done（ToolGateway JSON framing 接入来源摘录、公开评论、生成/复写和客服回复；67 项专项回归通过；真实模型红队待验收）|
|V01|技术解释镜头库|done（7 类角色、兼容校验、编辑器绑定、45 秒静音 Canvas 导出验证）|
|V02|双语字幕和画幅适配|done（中英双语字段/locale 校验、两种画幅覆盖、Canvas 安全排版与 API/FFmpeg 验收）|
|V03|局部重渲染和版本保留|done（Canvas 镜头内容哈希缓存、受影响镜头重渲、版本历史预览/切换与审批回退验收）|
|V04|内置 ImageGen 任务和导入校验|done（请求生命周期、栅格导入校验、完整 provenance 和 manifest fail-closed 回归）|
|V05|媒体技术质检|done（图片序列与 Canvas 导出真实 ffprobe、provenance 与工作台失败门禁）|
|S01|现有浏览器消息能力及接入|done（本机合成扫描/人工导入去重与 UI 复核）|
|S02|基于知识证据的回复|done（证据期限/范围/引用、固定版本、构建权限、共库与点击前重验及完整UI；130项去重回归通过）|
|S03|对话上下文与账号隔离|done（稳定身份、服务端历史、导入/异步结果隔离；158项最终通过、24视觉零差异；限本机隔离验收）|
|S04|自动回复分级放权|done（账号/证据/任务绑定、点击前复核与防重放；307项最终通过、24视觉零差异；限本机隔离验收）|
|S05|人工接管与重复回复防护|done（后台状态校验、独立人工确认、回查与新轮次归档；192项最终通过，限本机隔离验收）|
|U01|统一设计变量|done（本地视觉、隔离页面验收）|
|U02|整理导航与任务入口|done（本地导航、隔离页面验收）|
|U03|待办异常优先的首页|done（异常优先顺序/准确计数、已处理排除、七入口只导航、空态创建/预览、加载及桌面/390px验收通过）|
|U04|内容库列表及画廊|done（全字段搜索、组合筛选、计数/排序、图文/视频、列表/画廊、空态清除和只读边界验收通过）|
|U05|独立内容编辑页|done（预览/卡片编辑、单稿/多平台原子校验、审批/Thread/贡献失效、离开和历史/程序导航守卫、窄屏验收通过）|
|U06|发布队列及状态详情|done（互斥状态分类、四条件过滤、逐平台回执/账号/未知范围、原按钮保留与窄屏只读验收通过）|
|U07|账号表格和批量操作|done（表格/卡片、组合过滤、排序、选择和批量资料编辑；隔离交互及桌面/390px 验收通过）|
|U08|客服三栏工作区|done（三栏与只读处理信息、原风险控件复用、空态/切换/焦点及1440/1100/390px验收）|
|U09|组件统一及旧 DOM 修补迁移|done（卡片/扩展/质量/操作组提取、显式渲染与弹窗挂载、旧观察器迁移及隔离验收）|
|U10|响应式和可访问性|done（五种视口、命名/触屏/键盘/弹窗/身份锁及动效等 24 项去重回归通过）|
|U11|加载空白错误和冲突状态|done（有界同步/持续状态、队列守卫、脱敏恢复导出、显式版本核对与刷新保留；48 项去重隔离回归通过）|
|U12|视觉回归基线|done（24 张基线，两轮零像素变化；默认只读、环境拒绝/差异定位及布局失败注入通过）|
|G01|PostgreSQL 多 Worker 验收|done|
|G02|平台和账号分层调度|done|
|G03|媒体对象存储生命周期|done|
|G04|真实效果数据接入|in_progress|
|G05|内容成本核算|done（本机隔离验收）|
|G06|栏目效果比较|done（本机隔离验收）|
|G07|可控内容实验|done（本机隔离验收）|
|G08|自有双语内容站及订阅|done（本机隔离验收）|
|G09|合作创作者及客户工作区|done|
|G10|分阶段扩张评审|done（本机验收）|

## 实施次序

A01 → A04–A12 → U01/U02 → 内容链 C → 编排 W → 视频 V → 客服 S → UI 剩余项 → 规模与反馈 G。每项先核对现有模块；已实现部分补验证，不重复开发。真实平台权限、真实数据或生产环境未满足时保持该项待验收，继续其他独立工作。

## 当前轮次

BROWSER-A01 已完成，证据见 `docs/evidence/browser-a01.md`。65 项相关测试通过，补入证据后 12 项新增测试再次通过；只读面板隔离页面验收通过。未调用平台、未发布或回复，未修改账号策略。

BROWSER-A04 已完成本地绑定改造：目录碰撞、状态身份错配、任务身份及小红书进程前缀匹配已修复。91 项相关回归通过；后续回执校验 32 项、最终身份/任务测试 28 项通过。证据见 `docs/evidence/browser-a04.md`。未执行真实平台投递，平台作者身份仍需真实证据。

BROWSER-A05 已完成本地会话恢复改造：原子状态写入、PID/创建时间核对、提交前落盘、未知提交保护及重新登录保留回执。158 项相关测试通过；证据见 `docs/evidence/browser-a05.md`。未执行真实平台投递。

BROWSER-A06 已完成：六平台内容格式、当前全局策略与功能开关限制、人工替代方式进入只读能力清单。49 项相关测试及最终 19 项专项测试通过；桌面和窄屏隔离组件预览通过。证据见 `docs/evidence/browser-a06.md`，未改变发布方式或平台运营策略。

BROWSER-A07 已完成现有能力范围内的检查：YouTube 严格选项校验、编辑器回读和最终按钮核对；其余平台保留页面默认、明确未核实，并拒绝无法执行的范围请求。156 项相关测试通过，网页增量 8 项及最终专项 1 项通过。证据见 `docs/evidence/browser-a07.md`。真实发布后可见性未验收。

BROWSER-A08 已完成本机生产启动配置：生产模式屏蔽开发直发，显式后台开关，端口复用身份核对，网页固定 API 地址，生产任务提交前不借用开发豁免。186 项相关回归、26 项网页/能力补充检查及 21 项最终运行模式测试通过。证据见 `docs/evidence/browser-a08.md`；未启动真实生产服务或执行平台投递。

BROWSER-A09 已完成本机身份与角色权限：生产强制登录，持久化身份和可撤销会话，服务端编辑/审核/运营/发布权限，以及整份状态保存的字段授权。151 项相关回归、49 项补充权限/网页测试和最终身份关联专项 1 项通过。证据见 `docs/evidence/browser-a09.md`；未创建真实用户或执行真实平台操作。

BROWSER-A10 已完成：启动前绑定原任务、v2 占位和尝试校验、迟到回执查询、人工核实持久化及发布恢复面板。186 项阶段回归、56 项补充测试、最终恢复模块 10 项及兼容回执专项 1 项通过。证据见 `docs/evidence/browser-a10.md`；未执行真实平台投递。

BROWSER-A11 已完成：原子策略与版本冲突、账号观察和显式恢复、任务开始及点击前停止检查、权限控制和账号状态面板。177 项阶段回归、补充显式恢复关闭旧回复配置后最终 61 项专项测试通过。证据见 `docs/evidence/browser-a11.md`；未启停用户服务或执行真实平台投递，新代码需统一重启生效。

BROWSER-A12 已完成：后台业务导出、校验后合并草稿、固定业务清单离线备份、SQLite/WAL 恢复和强制停止的新目录演练。78 项阶段回归、最终 27 项专项测试通过。证据见 `docs/evidence/browser-a12.md`；不含外部媒体文件、身份及浏览器登录，未对真实工作区执行备份或切换。

BROWSER-U01 已完成：收拢重复调色、统一语义色/字号/控件尺寸/留白，公共登录与安全面板接入同一套变量。6 项完整页面及组件测试通过，桌面和 390px 截图已检查。证据见 `docs/evidence/browser-u01.md`，设计说明见 `docs/design-system.md`；更深层旧样式迁移仍由 U09 继续。

BROWSER-U02 已完成：六个主入口、统一任务工具、审核/恢复/账号健康等上下文直达、固定 hash 与历史导航，以及原编辑弹窗保留。9 项完整页面和相关组件测试通过，桌面与手机工具截图已检查。证据见 `docs/evidence/browser-u02.md`，路径说明见 `docs/workspace-navigation.md`；未执行真实平台动作。

BROWSER-C01 已完成：持久化实际来源材料、采集依据和不可变快照，复用用途授权核验，接入创作/生成恢复及离线备份。135 项相关回归、收尾 47 项与契约专项 2 项通过，数量有重叠；桌面/窄屏来源库和选择器已检查。证据见 `docs/evidence/browser-c01.md`，操作说明见 `docs/source-library.md`。未实际采集外站、调用真实模型、发布或重启用户服务。

BROWSER-C02 已完成：显式审核 RSS/Atom 与单页订阅、单次批量采集、实际材料快照、跨订阅同 URL 精确去重、跨来源近似标记、恢复检查点、角色权限、备份迁移和来源工作台。108 项隔离回归通过，桌面与 390px 截图已检查。证据见 `docs/evidence/browser-c02.md`，操作说明见 `docs/source-collection.md`。未读取真实订阅、调用模型、创建计划任务、发布或回复。

BROWSER-C03 已完成：在 C01 来源库 v3 中加入双向主题系列、固定快照候选、幂等命令与追加写审计；复用 C01 当前来源/权利状态投影，工作台支持建改系列、按方向筛选、明确选择地区/目标语言、加入和归档候选。104 项隔离测试通过，桌面与 390px UI、固定快照打开和本地构建通过。证据见 `docs/evidence/browser-c03.md`，操作说明见 `docs/bidirectional-topic-pool.md`。未自动翻译、评分、生成或发布，未访问外部来源或平台。

BROWSER-C04 已完成：C03 活动候选进入现有 TopicSignal/TopicOpportunity 确定性评分器，编辑手填七项分数，审核者手工入围；保存快照和审计状态，生产模式落入可备份 SQLite。shortlist 时在 C01 写锁下复核当前候选、快照、用途和权利。84 项隔离回归通过，桌面与 390px 评分/状态操作、构建和编译通过。证据见 `docs/evidence/browser-c04.md`，操作说明见 `docs/topic-evaluation.md`。未自动评分、翻译、生成或发布，也未访问真实来源或平台。

BROWSER-C05 已完成：C01 实际来源快照、逐字 quote/locator、Knowledge Claim/Evidence 与当前 derivative text 权利复核形成持久关联；固定 `topic-brief-policy/v1` 默认审核门和不同人审批生效。34 项单元、API、UI 和离线备份恢复专项通过，`node --check` 通过；桌面与 390px 无横向溢出，截图已检查。证据见 `docs/evidence/browser-c05.md`。使用合成来源与本地 SQLite；未访问外站、调用模型/翻译或操作发布。

BROWSER-C06 已完成：审核权限控制的本机术语版本和已批准 TM API、按 locale 固定的生成提示、来源全文 hash 精确建议、数字/代码/URL/产品名/术语检查、草稿 finding 显示与精确 allowlist 离线恢复。72 项专项回归通过，前端/后端语法、任务卡精度和 registry 校验通过；桌面与 390px 无横向溢出，截图已检查。证据见 `docs/evidence/browser-c06.md`，操作说明见 `docs/runbooks/terminology-workflow.md`。扩展回归中两项小红书浏览器测试因测试替身未接收 `on_prepared` 参数失败；未调用真实翻译服务或操作平台。

BROWSER-C07 已完成：内容工作室可选择已批准 C05 TopicBrief，按平台 locale 对每项 Claim 的生成文本运行受约束 AI 辅助比对；API 当前重验 grounding、Evidence、来源与 derivative text 权利，拒绝跨租户、伪造 locale 和 rights 失效输入。所有结果固定 `review_only`、`needs_human_review=true`，不给批准/发布门禁，手工改动后结果 stale。修复 C05 多 locale Rights Guard 检查的微秒时间戳唯一约束冲突。73 项 QA/API/UI/C05/C06 回归通过，1 个 AnyIO 弃用警告；语法、编译、任务卡精度通过。手机截图见 `.local/quality-pilot/browser-c07/`，详细证据见 `docs/evidence/browser-c07.md`。

BROWSER-C08 已完成：内容工作室以服务端重验的 approved TopicBrief/C05 grounding 为边界，按平台变体保存作者声明的贡献类别、AI 参与方式、Claim 关联、来源快照 ID 和变体 hash；记录追加式、租户隔离、幂等，不保存变体正文。自述固定标记为未经独立核验。内容卡支持查历史，编辑后标记旧版本，不改变审批/发布状态。C05/C07/C08 和 CanonicalContent 回归 109 项通过，1 个 AnyIO 弃用警告；390px UI、后端编译、前端语法和 C08 schema 单独检查通过。全库 schema 脚本仍报告未跟踪的 `topic-pool.schema.json` 错误，未更改该文件。证据见 `docs/evidence/browser-c08.md`，任务卡见 `docs/tasks/BROWSER-C08.md`。

BROWSER-C09 已完成本地实现：内容工作台可保存绑定 C05 Claim 的实验工作区快照、依赖锁、seed、命令、文件 hash 和 manifest hash；版本/运行记录追加式、租户隔离。新增 digest 固定 Docker runner，需专用 runner profile、禁止拉镜像、network none、资源和文件系统限制；未配置时持久化 blocked 并且不运行宿主代码。C05/C07/C08、旧 QA sandbox 与 C09 交叉回归 132 项通过，1 个 AnyIO 弃用警告；C09 专项 64 项通过，390px UI、语法、编译、schema 和任务精度检查通过。当前机器无 Docker/Podman 和 runner 镜像，真实容器运行未验收；Docker 共享宿主内核，生产运行不可信代码需专用主机或更强隔离。截图和审计见 `docs/evidence/browser-c09.md`，任务卡见 `docs/tasks/BROWSER-C09.md`。

BROWSER-W04 已完成本地实现：五个领域 Agent 共用 AgentRunner 的请求预算/超时/tenant 校验；重试默认关闭、最多 3 次且仅覆盖 timeout/provider unavailable，逐次计量脱敏并按剩余预算分配。Agent、模型网关、编排及 W02/W03 恢复闭环 94 项回归通过；compileall、schema、任务卡精度和 registry refs 检查通过。AgentRunLedger 与 BudgetService 仍为进程内，真实 Provider、组织级跨进程预算和硬超时未验收。证据见 `docs/evidence/browser-w04.md`；任务卡见 `docs/tasks/BROWSER-W04.md`。

BROWSER-W05 已完成本地实现：ToolGateway 将来源摘录/评论标为不可信数据，并以 JSON user payload 接入内容生成、改稿、客服回复及本地 draft 路由；动态来源 URL 不进入 system 或模型 payload 的 path/query/凭据。合成 prompt injection、伪造 role 和私密 URL 测试通过；内容/客服/来源库 67 项回归、compileall、schema、任务卡精度及 registry refs 检查通过。真实 Provider 红队仍未做，JSON framing 不是模型免疫保证。证据见 `docs/evidence/browser-w05.md`；任务卡见 `docs/tasks/BROWSER-W05.md`。

BROWSER-V01 已完成本地实现：新增 7 类版本化技术镜头角色、旧稿确定性推导、布局/标签/顺序/时长校验、角色到 Canvas 运动映射；编辑器默认动态图形/45 秒/无配音，并可将角色修改回写 storyboard。9 项镜头库/编辑器回归和 45 秒 Chromium/FFmpeg 合成渲染通过；ffprobe 确认 1080×1920、30 fps、无音轨。没有对模型内容做事实或美学自动背书，真实内容仍须人工审片。证据见 `docs/evidence/browser-v01.md`；任务卡见 `docs/tasks/BROWSER-V01.md`。

BROWSER-V02 已完成：动态字幕可选中英双语，服务端校验每镜双语字段、locale 配对和长度；编辑器提供 YouTube 横版/短视频竖版默认值与方向覆写，动态 Canvas 与图片序列组装都保存实际方向和版本元数据。Canvas v4 为中英字幕保留安全区并按词换行。15 项单元/编辑器/Chromium 测试、API 字段透传、45 秒双语 MP4/ffprobe、schema/任务卡精度/registry refs 校验通过；`.local/quality-pilot/browser-v02/` 已检查横竖版画面。证据见 `docs/evidence/browser-v02.md`。使用 synthetic 文本；C07 不审 storyboard 字幕的事实/翻译正确性，仍需人工复核；未操作真实平台或发布。

BROWSER-V03 已完成：Canvas 以模板/镜头/过渡依赖输入生成分段 cache key；单镜变化只重渲该镜和实际依赖的下一镜，其余镜头段复用，缓存不可用或分段/拼接异常时全片回退。动态与图片序列均追加不可变版本、provenance 和 parent ID；工作台支持历史预览/切换，切换后审批失效，后台同步失败会回滚素材指针。16 项单元/API/UI/Chromium 定向回归、缓存局部复用/损坏段修复/缓存不可用回退 1 项集成、45 秒 FFmpeg/ffprobe 成片 1 项通过；语法、schema、任务卡精度、registry refs 通过。证据见 `docs/evidence/browser-v03.md`。仍需人工审片；未删除成片、执行平台操作或发布。

BROWSER-V04 已完成：新增 ImageGen 请求 ID/状态、PNG/JPEG/WebP 签名/MIME/12 MB/40 MP 校验、哈希与来源声明 provenance、8 项工作区图片清单完整性和视频组装 fail-closed。26 项定向 unit/API/Chromium 回归通过，覆盖错误格式和超限拒绝、同步失败回滚、manifest 导入与损坏清单阻断；schema、语法、清单、任务精度和 registry 引用门禁通过。未操作平台写接口。证据见 `docs/evidence/browser-v04.md`，任务卡见 `docs/tasks/BROWSER-V04.md`。所有 raster 图仍通过 Codex 内置 ImageGen 生成。

BROWSER-V05 已完成本地成片技术质检：图片序列与 Canvas 动态图形统一通过 ffprobe 检查 MP4 容器、视频流、H.264/yuv420p、画幅、帧率、时长、音轨、文件大小和 SHA-256，报告写入各版本 provenance。工作台显示通过/待人工复核状态，并阻止技术质检失败的视频成为当前草稿素材。31 项定向单元/API/UI/真实 FFmpeg 与 ffprobe 回归通过；45 秒 Canvas 样本还修正了 JPEG 输入导致的 yuvj420p，并升缓存版本使旧编码缓存失效。schema、manifest、Python/JavaScript 语法及任务卡精度门禁通过。未触碰平台发布接口、未操作真实账号。证据见 `docs/evidence/browser-v05.md`，任务卡见 `docs/tasks/BROWSER-V05.md`。

BROWSER-S01 已完成：梳理小红书一次性扫描、跨平台人工导入、抖音单视频评论流程及 FakeInbox 服务边界；扫描导入过滤无稳定 ID 的行并按账号去重，跨平台手动导入按账号/平台 ID 幂等，UI 明示消息列表尚未真实验收且默认风险待判定。17 项定向回归通过，1 项既有 Starlette/AnyIO 弃用警告；Node 语法、task precision 与 diff check 通过。小红书能力继续标为 `manual_import`，未操作真实账号/平台，也未改平台 API 或发送策略。证据见 `docs/evidence/browser-s01.md`，任务卡见 `docs/tasks/BROWSER-S01.md`。后续进入 S02「基于知识证据的回复」。

BROWSER-S02 续做：原设置页只有已验证 KnowledgeCore 下拉框，没有从工作台组装 Core 的入口；现增加仅含当前有效证据的 Claim 候选列表、服务端重新核验并创建/验证 Core 的复合 API、按账号选择和保存绑定的设置页交互。Claim/Evidence 到达复核期限后也从客服可用知识中排除。当前只做静态检查，客服/KnowledgeCore/C05/Worker 专项回归与隔离 UI 验收仍待执行，因此 S02 继续保持 in_progress；没有触发真实平台操作。

BROWSER-S03 实现续做：新增平台会话 ID 和有序对话历史；生成时 API 从后台状态验证 thread/account 并提供有限历史，旧未核实回复不迁移成已发送历史。XHS 导入、账号过滤、消息 ID 去重和人工确认发送统一使用稳定账号 ID。当前只做静态检查，专项回归和隔离 UI 验收待执行；平台发布路径和消息读取范围未改。

BROWSER-S03 静态检查已通过：4 个 Python 文件 py_compile、20 个 inline JavaScript 脚本及 XHS 导入模块 Node 语法、任务卡精度、registry JSON 解析。首次差异空白检查发现并清理了两处空白行尾，最终复查结果写入审计记录；专项服务/API/UI 回归和隔离页面验收仍未执行，所以 S03 保持 in_progress。

BROWSER-S04 实现续做：XHS 发送 API 改为核对服务端 thread/account/message/risk/reply，并只接受由当前有效 KnowledgeCore/Evidence 回复生成的短期授权；新增 SQLite 一次性 claim、账号日限额、会话冷却和可选时段。设置页新增账号级 opt-in，UI 编辑回复会撤销自动发送授权。全局/账号/环境门、唯一页面控件、点击后待回查边界保留。Python/JavaScript 语法、任务精度、registry 与空白静态检查通过；客服专项回归和真实页面验收未运行，因此 S04 保持 in_progress。审计见 `docs/evidence/browser-s04-audit.md`，任务卡见 `docs/tasks/BROWSER-S04.md`。

BROWSER-S05 已实现：`escalated`/`human_owned` 在服务端和 UI 禁止再次生成及自动发送；接管信息记录责任人、说明和时间；`sent_unverified` 可登记 `sent/not_sent`，未发送会转人工且不释放 S04 一次性 claim；完结会话收到新消息时会归档旧处理记录并清除旧授权。20 个页面内联脚本、XHS 导入模块、Python 语法、任务卡精度、registry JSON 和差异空白静态检查通过；专项回归和隔离页面验收未运行，因此 S05 保持 `in_progress`。审计见 `docs/evidence/browser-s05-audit.md`，任务卡见 `docs/tasks/BROWSER-S05.md`。

BROWSER-U03 开工审计：现有简约首页仍以草稿推荐为主，发布指标只看内容级 ready/submitted，漏掉失败/待回查平台结果；客服指标把 verified 误计为待办，也未显示全局停止、账号未就绪、审核和任务状态。新增精确任务卡，首页只读汇总以实际 state 为准的高优先级异常，并让入口只做页面导航。审计见 `docs/evidence/browser-u03-audit.md`，任务卡见 `docs/tasks/BROWSER-U03.md`。

BROWSER-U03 已实现异常优先工作队列：按顺序呈现紧急停止、发布结果回查、账号连接、客服处理、内容审批、待发布和运营任务；完成/已核实状态不计入待办，加载与空状态有专门显示。队列入口只导航，保留当前浏览器/人工发布方式。workspace-design.js Node 语法、precision、registry JSON 和相关差异空白检查通过；没有添加或运行测试，桌面/窄屏隔离页面验收未运行，U03 保持 in_progress。审计见 `docs/evidence/browser-u03-audit.md`。

BROWSER-U04 开工审计：内容库已有双列卡片、状态筛选与有限关键词搜索，但缺少列表视图、账号/媒体类型筛选、标题排序；检索未覆盖正文、平台变体与内容 ID。新增精确任务卡，扩展只读过滤和布局，保留现有内容操作与发布链。审计见 `docs/evidence/browser-u04-audit.md`，任务卡见 `docs/tasks/BROWSER-U04.md`。

BROWSER-U04 实现记录：正式与早期兼容内容渲染器都扩展了搜索字段；工作区新增账号/内容类型筛选、标题排序、画廊/列表布局、当前/全库计数和无结果清除入口。静态语法、任务卡 precision、registry JSON 和 whitespace 检查通过；由于隔离桌面/窄屏页面验收尚未运行，状态保持 `in_progress`。未添加或运行测试，未执行平台动作。证据见 `docs/evidence/browser-u04-audit.md`。

BROWSER-U05 开工审计：当前卡片和预览都通过模态框编辑；保存处理器已承担多平台字段校验、贡献记录旧版标记、撤销审批、ready 回退 review 及 X Thread 更新。新增独立页面将搬移现有表单并调用同一保存处理器，同时增加未保存离开确认；不改变发布和审批入口。审计见 `docs/evidence/browser-u05-audit.md`，任务卡见 `docs/tasks/BROWSER-U05.md`。

BROWSER-U05 实现记录：卡片和预览编辑入口现在打开独立工作区页面，沿用旧编辑表单与保存处理器，避免复制状态更新规则；新增脏状态、返回/路由/浏览器历史/关闭确认、字段标签和窄屏布局。JS 语法、20 段内联脚本、precision、61 项 registry JSON 和 whitespace 静态检查通过。页面交互验收未运行，保持 `in_progress`；未添加或运行测试，未执行平台动作。证据见 `docs/evidence/browser-u05-audit.md`。

BROWSER-U06 开工审计：队列已有多平台状态卡、浏览器任务回查、恢复操作和持续队列，但缺少组合筛选/计数，平台回执细节分散在小字摘要。新增精确任务卡，将改动限定为本地状态筛选与逐平台只读详情，不改发布、取消、回查和后台队列执行代码。审计见 `docs/evidence/browser-u06-audit.md`，任务卡见 `docs/tasks/BROWSER-U06.md`。

BROWSER-U06 实现记录：新增本地队列筛选与逐平台状态详情组件，支持关键词/进度/平台/账号组合筛选、计数、无结果清除，以及 job/作品 ID、提交与核实时间、失败原因等只读信息。新组件无网络请求或发布/取消/回查动作，原执行链未改。Node/内联脚本语法、precision、registry 和 whitespace 静态检查通过；隔离页面验收未运行，保持 `in_progress`。证据见 `docs/evidence/browser-u06-audit.md`。

BROWSER-U07 开工审计：账号页已有卡片平台/关键词筛选和矩阵分发，但缺少便于约 130 个账号扫描的表格及资料批量编辑。新增任务将表格选择后的批量修改限制为负责人、语言、栏目；不会改账号身份/连接/健康/运行状态，也不扩展发布、会话或客服动作。审计见 `docs/evidence/browser-u07-audit.md`，任务卡见 `docs/tasks/BROWSER-U07.md`。

BROWSER-U09 首批迁移：建立内容/发布渲染完成通知，内容库、系列入口、素材库及队列详情按命名阶段更新；移除旧发布筛选器、对应子树观察器和封面/导出重复兜底。质量/媒体投影提取到独立文件，直接读取结构化分数、状态与图片 provenance。13 项相关页面回归及 9 项组件/启动检查通过，最终内容专项继续记录。基础内容卡/扩展组件、语义样式和模态/浏览器等旧修补仍待迁移，保持 in_progress。详见 `docs/evidence/browser-u09-audit.md`。

BROWSER-U09 已完成：本轮进一步提取基础卡片、studio 扩展、语义样式与同步操作组；账号、生成弹窗、异步预览、连接面板和平台会话板均使用明确刷新入口，主控制台不再用 MutationObserver 修补。37 个不同用例最终通过、0 个未解决失败；59 段 JS、资源/registry/precision/refs、构建和空白检查通过，桌面/390px 截图已复核。下一项 U10 继续完整响应式与可访问性验收。

BROWSER-U10 已完成：补齐标签关联、跳过导航、唯一 main、Toast 实时状态、可见焦点与触屏尺寸；浮层通过可见性监听管理焦点和背景隔离，保留身份锁。45 个页面/视口组合、生成/编辑表单、嵌套/动态/原生浮层、失效入口、粗指针、表格滚动及指定语义色等检查覆盖 24 个不同用例，最终全部通过。静态、任务记录和前端构建通过；下一项 U11 补加载、空白、错误和冲突状态。详见 `docs/evidence/browser-u10-audit.md`。


BROWSER-U11 已完成：加载/保存错误可见、有界状态请求、版本冲突和权限队列守卫、本地恢复副本、核对后显式载入及标签页刷新保留；48 个不同用例最终通过。证据见 `docs/evidence/browser-u11-audit.md`。未执行真实平台动作，业务快照不包含完整外部媒体恢复。

BROWSER-U12 已完成：24 张桌面/手机固定环境视口基线、默认只读比较和显式更新；连续两轮零像素变化、基线哈希不变，真实布局偏移可定位并返回失败。修复手机编辑页继承列表滚动位置。证据见 `docs/evidence/browser-u12-audit.md`；U11/U12 共51个不同用例最终通过。Windows 基线尚未自动挂入 Ubuntu CI，U03–U06 后续已补齐验收；S02–S05 的完整业务验收仍按各任务卡保留。

BROWSER-U03–U06 已逐项补齐完整页面验收：专项9项、邻接35项与最终7项去重47个不同用例最终通过，既有24个视觉场景比较通过。修复首页顺序/加载占位、编辑历史导航守卫、队列分类重叠及未知账号/范围展示；保留浏览器发布。证据见 `docs/evidence/browser-u03-u06-acceptance.md`。

客服S02–S05首批基础回归28项通过，见 `.local/quality-pilot/browser-support-initial-audit.xml`；该结果不替代证据/线程隔离/一次性授权/人工核实的完整验收。S02继续按 `docs/evidence/browser-s02-audit.md` 补齐剩余项。

BROWSER-S02 已完成：修复 Evidence 生效/失效时间遗漏、幂等构建旧成功回执、保存时静默换版本/解除绑定、未保存试答与迟到结果、Worker 准备后知识变动窗口。130个不同用例最终通过，24个视觉场景零像素变化。证据见 `docs/evidence/browser-s02-audit.md`。不代表真实平台发送或逐句模型事实已验证，S03线程隔离/S04放权/S05人工核实继续独立验收。

BROWSER-S03 已完成本机实现与隔离验收：修复显式账号 ID 回退名称、冲突别名/平台误绑定、无效 thread ID 退回预览、生成期间服务端上下文变更、导入尚未同步及旧对象写回、迟到草稿覆盖编辑、跨账号同消息 ID 的浏览器结果误写、重复导入歧义/内部 ID 碰撞、历史发送标签误改。158个不同用例最终通过，24个固定视觉场景零像素变化；没有新增平台发布 API 或操作真实账号。详见 `docs/evidence/browser-s03-audit.md`；下一项 S04 的放权/防重放仍独立待验收。

BROWSER-S04 已完成本机实现与隔离验收：修复排队后上下文/证据未重读、旧任务释放新占用、点击开始后异常释放、启动交接不明、唯一控件与全页回退、异步发送覆盖编辑，以及网络/丢失记录仍显示可重发的问题。307个不同用例最终通过，24固定视觉零差异；原浏览器发布路径复验通过，没有新增平台发布 API。测试准备曾误改本地规则，已依据保存业务快照恢复且后续哈希不变，细节见 `docs/evidence/browser-s04-audit.md`。S05 人工接管/回查继续独立验收。

BROWSER-S05 已完成本机实现及隔离验收：后台版本锁内核验人工状态转换，冻结待核实/已完结正文，接管/回查记录实际提交者与时间；人工确认与自动 not_sent 回查分开保存，不释放旧 claim。复核人、原因及新稳定消息明确后才可开启新轮次，完整归档旧交接/核实与发送元数据。192个不同用例最终通过，24静态视觉零差异；未更改基线，无真实平台动作，规则文件哈希不变。详见 `docs/evidence/browser-s05-audit.md`。后续继续 G01–G10；A02/A03 保持跳过，整个目标仍未完成。

BROWSER-G01 已完成单机回环真实 PostgreSQL 验收：修复全量初始化兼容、队列 PostgreSQL 方言与并发幂等、GraphRunner 跨实例旧状态，以及扫描覆盖未提交续租的竞态。四个独立 Worker 进程执行 20 个合成任务；真实锁超时、连接中断及硬退出显式恢复通过。19 项真实 PG + 88 项相邻回归共 107 个不同用例全部通过，测试实例关闭、临时连接配置已删除、业务 policy 哈希不变。见 `docs/evidence/browser-g01-audit.md` 和 `docs/runbooks/postgres-worker-acceptance.md`。不代表多主机、长节点抢占或真实平台验收。当前 50 done / 2 skipped / 9 planned；后续继续 G02–G10，整体目标保持 active。

BROWSER-G02 已完成本机平台/账号/Worker 分层调度：持续队列和两类手动浏览器发布入口共享持久化容量，自动分配跳过忙碌账号，平台轮转与稳定入队顺序；先容量后内容占位、迟到绑定围栏、交接保护、旧无 job 记录、Worker 完成信号及有审计的窗口关闭确认保留原发布 claim。规则版本、启动身份、发布页容量区与离线恢复已接入。350 个不同测试最终通过，24 静态视觉零差异；业务规则哈希不变，无真实资源库或平台动作。见 `docs/evidence/browser-g02-audit.md` 和 `docs/runbooks/browser-scheduling.md`。仅单工作区本机验收，未承诺多主机、手工 CLI 调度或长期平台稳定性。当前 51 done / 2 skipped / 8 planned；后续继续 G03–G10，整体目标保持 active。

BROWSER-G03 保持 in_progress：本地私有持久存储、可选 S3 条件访问及只读引用扫描基础阶段已实现，93 项定向回归通过。整体检查修复 null 版本误用和主按钮尺寸，补齐 38 张本地表归属；当前仍有 23 处架构直接依赖待整改，未进入媒体清理/删除功能。阶段证据见 `docs/evidence/browser-g03-foundation.md`，整体检查与整改顺序见 `docs/audits/workspace-overall-2026-11-03.md`。当前 51 done / 2 skipped / 1 in_progress / 7 planned；浏览器发布路径及原有媒体继续保留。

G03 前置架构整改已完成：23 处直接依赖通过公开契约、可注入本地能力和应用装配降至 0；原严格检查器和规则未放宽。较大范围回归加最终复验去重后 2,223 项通过，业务状态/规则哈希一致。证据见 `docs/evidence/workspace-architecture-decoupling.md`，构造方式及同版本部署要求见 `docs/runbooks/workspace-service-composition.md`。继续 G03 媒体登记、引用协调、可恢复隔离、权限工作台和媒体字节备份；整体任务保持进行中，未完成 G03/G04–G10。

G03 媒体登记阶段已完成：私有副本、来源声明、历史/派生引用、保留和经身份校验的下载接入设置页与原生成流程。隔离回归与最终定向复验去重 911 项通过，24 个视觉场景复验通过。完整生命周期仍在进行中；写入协调、隔离恢复、清除及媒体备份尚未完成。详见 `docs/evidence/browser-g03-catalog.md`。

BROWSER-G03 已通过本机单工作区验收。私有媒体、引用保护、隔离和恢复、宽限期清除、短时下载及配对备份已接入。图文任务恢复保留核验后的图片引用和只读回执。353 项最终回归通过，详见 `docs/evidence/browser-g03-audit.md`。当前 52 项已完成、2 项跳过、7 项待开发。下一项为 G04 真实效果数据接入。

BROWSER-G04 正在开发。已接入标准 CSV 导入和后台浏览器核实回执，工作台摘要未同步时也可按已核实账号和作品录入效果。回执接入后 146 项回归通过。实际平台导出映射、采集边界及真实作品仍待验收，见 `docs/tasks/BROWSER-G04.md`。

BROWSER-G04 已增加平台 CSV 按列导入，保留报表范围、原列对应关系及导入证据。150 项回归通过。已核对抖音历史实际数据与现有后台回执，新增效果仍须匹配完成核实的回执。实际文件验收继续进行，见 `docs/evidence/browser-g04-import.md`。

BROWSER-G04 已接入抖音创作者中心原始 XLSX，使用真实报表完成隔离导入验收，152 项回归通过。原工作区运营确认和正式导入待完成，见 `docs/evidence/browser-g04-import.md`。

BROWSER-G05 已完成本机隔离验收。按稿件查看费用、工时和生成尝试，分别核算币种，保留撤销与模型用量证据。118 项回归通过，见 `docs/evidence/browser-g05-costs.md`。

BROWSER-G06 已完成本机隔离验收。内容库可按栏目比较同账号、同来源和同报表口径的已核实作品，并显示样本量及缺口。100 项回归通过，真实抖音单作品样本回放通过，见 `docs/evidence/browser-g06-columns.md`。

BROWSER-G07 已完成本机隔离验收。内容工作台可预登记单变量配对实验，核对已核实作品和固定范围 CSV，并保存带观测引用的描述性结果。103 项回归通过，见 `docs/evidence/browser-g07-experiments.md`。

BROWSER-G08 已完成本机隔离验收。工作台可收录或撤下已审核的中英文文章，并导出完整的自有静态站点和分语言 RSS/Atom。106 项回归通过，正式稿件与域名部署属于运营验收，见 `docs/evidence/browser-g08-owned-site.md`。

BROWSER-G09 已完成本机隔离验收。管理员按项目授权合作身份并共享文本版本，创作者和客户分别提交修改建议或客户确认。56 项回归通过，覆盖会话隔离、撤权、备份和浏览器流程。真实合作方接入及公网部署待验收，见 `docs/evidence/browser-g09-collaboration.md`。

BROWSER-G10 已完成本机验收。试点页可冻结四周门槛、核对周报和浏览器回执，并保存带证据快照的扩张决定。102 项回归通过。现有真实试点仍缺少已核实的作品与完整周报，G04 保持待运营确认。见 `docs/evidence/browser-g10-expansion.md`。
