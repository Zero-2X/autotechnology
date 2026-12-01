# BROWSER-S02 审计记录：基于知识证据的客服回复

状态：done。此记录保留首次实现阶段和基础回归历史；末节为已完成的逐项证据、API、Worker 与隔离 UI 验收。

## 实施前审计结论

- 客服设置 `supportKnowledge` 是按账号保存的自由文本，最长 6000 字符，带本地版本历史；没有 source snapshot、rights、evidence、claim 或 core version ID。
- 旧代码对精确 FAQ 使用 `source=verified-faq`，对模型提示使用 `verified_knowledge`；没有结构化 evidence refs 或模型引用校验。
- Knowledge 模块已具备 tenant-scoped Claims、Evidence、Rights、SourceSnapshot 和版本化 KnowledgeCore。`KnowledgeCoreService._validate_contents()` 会检查 claim verified/fresh、evidence valid、snapshot usable、rights verified 与 permitted use；`_snapshot_hash()` 可检测 claim/evidence content hash 变化。这些服务尚未接入客服上下文。
- API 的默认 `KnowledgeCoreService` 与 `ContentSourceLibrary` 服务连接可能分离；`get_topic_grounding()` 原先只重绑 `KnowledgeService`。客服 API 暂不能声称已读取 C05 持久化事实。
- 抖音 Worker 直接调用 `generate_reply_draft()` 并在结果 `requires_human=false` 时点击浏览器发送，不经过客服生成 API；完成 Core 绑定后须在 Worker 端共享知识库并执行发送前复核。

## 本阶段改动

- `modules/knowledge/core_service.py`：增加当前 verified Core 快照读取；复核 Core/版本状态、冲突、Claim freshness、Evidence/Source/Rights 当前状态及 snapshot hash。
- `apps/api/main.py`：默认 Claim/Evidence/Core 服务对齐 C05 来源库连接与写锁；加入客服可用知识核目录、有效 Claim 候选和“创建并验证”复合入口及绑定版本的回复解析。
- `modules/knowledge/core_service.py`：增加当前有效 Claim/Evidence 候选查询；构建与查询时检查 Claim/Evidence 复核期限，避免过期事实继续进入客服知识核。
- `modules/iam/domain/console_permissions.py`：KnowledgeCore 创建/验证入口需要 `approval:review` 权限；只读候选列表仍由已有 `resource:read` 门禁保护。
- `modules/support/knowledge_evidence.py`：每账号固定版本绑定、有效 Core 查询和问题相关 Claim 筛选；无匹配事实不调用模型。
- `modules/support/reply_service.py`：Core 事实进入 JSON 模型请求；只接受本轮输入中的 Evidence ID 引用，响应附带 Claim/Evidence/Source snapshot/locator/quote。手填 FAQ 标为 `operator-faq`；未绑定核验知识的模型回复必须人工复核。
- `apps/web-console/src/assets/editorial-support-controls.js`：增加按账号绑定、筛选已核验事实、构建 Core、版本选择和引用显示；手填字段明确尚未关联核验证据。
- `scripts/douyin-comment-worker.py`：使用同一持久化来源库加载绑定 Core，并在浏览器提交前再次核对版本与 Evidence/Rights/Source 状态。
- `modules/operations/business_backup.py`：备份允许列表包含按账号的 Core 绑定。
- `docs/客服回复策略方案.md`：说明自由文本知识不可支持自动回复，待 S02/S04 完成后再评估。

## 静态检查与未验收项（首次实现阶段）

- 本轮 `python -m py_compile` 对 API、知识核、权限、客服模块和 Worker 通过；没有执行 pytest。
- 本轮 `node --check apps/web-console/src/assets/editorial-support-controls.js` 通过。
- 本轮 `python scripts/check_task_card_precision.py --strict --task BROWSER-S02 --registry docs/task-registry-browser.yaml`：`scoped=1 precise=1 gaps=0`。
- 本轮 registry JSON 解析通过；`git diff --check` 通过，Git 报告工作区 LF/CRLF 转换提示。
- 本次续做发现此前只有已验证 Core 下拉框，没有可见的 Core 创建入口，用户无法从控制台完成绑定所需的知识核。本次新增有效 Claim 候选接口、服务端创建/核验复合入口和设置页筛选/创建控件；此入口暂未完成隔离页面目视验收。
- 客服/KnowledgeCore/C05 来源库/API/Worker 测试尚未运行。相邻测试断言已按新信任语义调整，新增 `tests/integration/test_support_knowledge_evidence.py` 覆盖绑定、引用和 Evidence 撤销拒绝；本次 Claim/Evidence 复核期限与 Core 构建入口仍需补充定向回归。
- 没有触发平台浏览器、发送客服消息、发布内容或调用平台 API。

## 第一批基础回归（后续完整结果见下）

`.local/quality-pilot/browser-support-initial-audit.xml`：28 passed，0 failures。覆盖已有客服单元、KnowledgeCore 服务/API、FAQ 与账号配置隔离、证据引用回复、自由文本人工复核及抖音本地生成路径；模型与平台边界采用测试注入，没有操作真实平台。

这份基础报告当时不足以完成 S02–S05。S02 后续完整验收见下；S03 的线程历史隔离、S04 的一次性授权并发/额度、S05 的人工接管与发送核实继续保持待验收，不能把本报告视为这些要求已通过。

## 完整验收中修复的问题

1. Evidence 原先只检查复核期限，漏掉自身 `valid_from` / `valid_to`。现统一校验 Claim、Evidence 与 Rights 的时间边界，过期或尚未生效均不得进入可用知识核与模型事实输入。
2. Core 构建的幂等重试原先直接返回旧的成功操作记录，证据撤销后仍会返回 verified。现返回前重读当前快照、核对版本；失效返回 409 / requires_review / usable=false，初次失败的 Core 保持 draft，旧 Core 如实返回当前聚合状态。
3. 设置页原先用 core ID 作为选项值，可能在保存其他字段时升级版本，或在候选列表缺失时解除绑定。现以 core/version/hash 三元组区分；不可用的原版本保留并明确提示，只有手动选择新版本或解除后再保存才改变绑定。读取失败可刷新版本列表，迟到响应不覆盖新列表；旧知识历史缺少 core 字段时也不清空现有绑定。
4. 旧试答没有立即标出未保存编辑失效。现知识/口吻/绑定编辑及请求期间的编辑都会把旧结果标为需重新核对；显示固定版本与证据/Claim/来源定位。未确认的账号、版本或引用响应不展示成可用事实草稿；切换账号不串用结果。未保存账号草稿有离开提醒。
5. 设置页通过明确的 loadSettings 完成阶段刷新账号，移除 2.5 秒猜测刷新。Core 构建捕获原目标账号，核验结束只预选该账号的未保存配置；原账号删除时不绑定到另一个账号。构建失败读取标准化错误的 details 元数据，保留现有绑定。
6. Worker 原重验与点击之间还有 claim 和异步诊断窗口。现两阶段复核，在诊断/运营规则之后、调用点击之前再次读取账号平台、绑定及当前证据；变化或读取失败停止发送，仅对已证明尚未点击的占位执行释放。保留一次扫描/单轮最多一条、页面守卫及点击后未知结果不可重发的原链。
7. 补充局部语义样式：版本操作与状态分行、事实列表可滚动、复选框 16px 且整行标签至少 44px，长引用在手机上换行。没有修改整体主题或默认折叠方式。

## 规格与实际证据

|要求|证据|
|---|---|
|自由文本与已核实知识分开|现有 FAQ/模型草稿标 operator_supplied_unverified、requires_human；prompt 不混入手填文本作为已核验事实；Worker 无绑定场景不点击|
|服务共用持久来源库|默认 API 的 Knowledge 与 Core 和 ContentSourceLibrary 为同一连接；Worker 直接从同一 SQLite 路径读取相同 version/ref，证据撤销后双方均拒绝；不借用 HTTP 登录身份|
|当前有效性|8 组 Claim/Evidence/Rights 生效/失效/复核期限；绑定格式、draft、新版本、stale Claim、blocked 来源、撤销 Rights、快照 hash 变化、跨租户和冲突 Core 均拒绝|
|适用范围|语言、地区、产品版本不符及缺失上下文都不调用事实模型，返回 no_relevant_verified_claim|
|引用输出|有效输入返回 core/version/hash 及 Claim/Evidence/Source/locator/quote；空/错类型/非输入引用 ID 全部拒绝，原有错误引用和撤销 Evidence 路径继续通过|
|Core 构建与权限|创建/立即核验、同 key 幂等、非法数量、撤销后新建 draft/重试失败；真实生产认证下 reviewer 可构建，operator/editor/viewer 不能借伪造 X-Role 越权；拒绝时无 Core 写入|
|点击前重验|真实 SQLite 知识与 claim 存储，浏览器/页面/登录/运营规则采用隔离替身；准备后注入 Evidence 撤销、Core 刷新、绑定变化、平台变化或存储失败时点击 0 次；正常场景点击 1 次且回查为 verified|
|完整 UI|筛选/选择事实、创建/核验但不自动保存、显式绑定、版本与引用显示；新版/空/失败候选列表均保留原 pin，可恢复刷新后显式升级；旧历史、失败构建、坏响应、迟到结果及账号变动均保留对应边界|
|桌面/手机与行为边界|默认桌面交互、390px 复选框/标签/宽度，桌面和手机截图及独立试答截图目视通过；请求全部合成拦截，只有显式内部构建/试答/状态保存，无真实平台动作|

## 最终结果

- 服务/API/Worker 专项 **42 passed**：`.local/quality-pilot/browser-s02-service-final.xml`。
- UI 专项 **7 passed**：`browser-s02-ui.xml`；最终桌面/手机工作流复核 1 passed（`browser-s02-ui-final.xml`，重复用例不累加）。
- 知识、客服、权限、来源库、底稿和跨语言邻接 **46 passed**：`browser-s02-backend-regression.xml`。
- 工作区组件/导航/无障碍最终 **18 passed**：`browser-s02-workspace-final.xml`；状态持久化最终 **17 passed**：`browser-s02-state-final.xml`。
- 按唯一测试名称去重，以最新结果覆盖早期失败：**130 个不同用例最终通过，0 个未解决失败**。此前基础28项已被本轮范围覆盖，不另行累加。
- 既有 **24 个视觉场景零像素变化**，默认只读基线比较通过：`browser-s02-visuals-final/report.json`。没有更新基线。
- 全部61段前端 JS、相关 Python 语法、资源引用、61项 registry、S02 precision（1/1、零缺口）、原 registry refs（157、零错误）、差异空白及前端隔离构建通过。
- 新截图：`.local/quality-pilot/browser-s02/knowledge-desktop.png`、`knowledge-mobile.png`、`preview-mobile.png`，已检查引用/版本/未保存提醒及复选框布局。

迭代中，邻接的离线导出断言曾把同期已排队保存计入导出。现测量前等待已有队列并清除先前防抖任务，保留原无写请求及脱敏断言，完整17项重新通过。另两处测试夹具需使用合法的 source block reason 和首个 owner 初始化；均按真实服务规则修正，没有绕过权限或删除失效断言。

S02 完成范围为当前本机协议与隔离验收。证据引用能定位输入来源，不等同模型输出逐句语义事实已被证明；真实模型质量和真实平台发送留待既定试点评估。S03/S04/S05 仍按各自任务卡验收，本项不自动开启回复授权、不扩大评论采集，也不改为平台 API 发布或回复。
