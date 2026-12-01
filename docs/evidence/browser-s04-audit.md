# BROWSER-S04 审计记录：自动回复分级放权

状态：done。本机实现及隔离验收完成，日期 2026-11-03。整个开发清单仍未完成；S05 人工接管/回查和后续 G 项独立推进。没有对真实账号发送消息，没有新增平台发布 API。

## 最终行为

客服保持默认人工草稿和手工复制。小红书浏览器发送需要全局与账号 opt-in、本机环境开关、未停用/受限的账号、低风险且未处理的保存会话，以及未编辑、仍受当前有效 KnowledgeCore/Evidence 支持的回复授权。服务端核验账号、线程、稳定消息 ID、原文、回复、对话上下文哈希与证据；客户端风险值不作为事实。

API 按账号/消息原子占用，实施账号日限额、同会话冷却和策略时段。占用在交接前绑定唯一任务 ID；旧任务无法释放或消费新任务占用。Worker 在最后一次异步页面诊断之后重新读取保存会话、知识、授权期限、规则、健康和环境开关；通过后先持久化 outcome_unknown，再尝试唯一一次点击。后续异常和重放不释放占用。只有可以证明没有开始点击的失败才释放，且须匹配原任务。

页面控件只在目标稳定消息行内查找，并对全部候选选择器取可见元素并集后校验唯一性；不再回退到全页中可能属于其他会话的输入框或按钮。支持 textarea/contenteditable 回读、禁用按钮阻止、点击前官方页面身份复核。无法建立唯一归属时停止，保留人工复制。

前端发送有线程级在途保护；同步保存和规则请求返回后再比较会话、草稿与授权。启动响应丢失、服务器错误、记录丢失、浏览器关闭及点击后错误进入“发送结果不明，待核实”，不冒称已经点击。browser_running 继续等候结果，不作为发送完成。正常 reply_submitted 同样需要人工回查，不写入 assistant 已发送历史。

## 本轮发现与修复

|问题|修复|
|---|---|
|发送入口不核对生成后的对话哈希；空格线程 ID 解析与查询不一致|API/Worker 共用 browser_reply_guard，使用规范化线程 ID、服务器原文、当前回复及生成时上下文；历史变化也拒绝旧授权|
|排队期间风险、接管、知识、证据或授权期限改变，点击前未复核|最后异步页面诊断之后重读持久数据，并复核环境、政策和账号健康|
|占用没有任务归属，旧 Worker 可释放新占用|交接前 attach_job；release_pre_click/begin_send 核对唯一任务 ID，防止旧任务重放|
|点击完成后才记录不可重试，异常路径可当成未点击释放|点击前原子关闭重试边界；ValueError、传输错误及未知结果保留 outcome_unknown|
|启动器交接后异常或无任务 ID 被无条件释放|只释放无交接或 launch_not_started 的明确失败；其他情况返回可人工核实的结果并保持占用|
|选择器逐个取首个唯一项，无法识别不同选择器下的两个控件；全页回退可能指向其他会话|目标行内可见候选并集必须只有一个；取消无归属的全页回退，保留人工处理|
|contenteditable 按 input_value 回读；页面跳到登录页后仍可能进入发送|按 DOM value/innerText 回读，发送前复核官方 URL 和按钮可用性|
|前端发送期间重复点击、保存响应或规则请求迟到，可能使用旧编辑|线程级 pending，保存确认和启动请求前再次比较会话/草稿/授权；改动则停止|
|网络/启动/任务结果不明时页面仍显示可发送或称已点击|进入 sent_unverified，区分 sendOutcomeUnknown，禁止再次自动发送；保留人工回查入口|
|授权 SQLite 不可用使模型草稿也报错|草稿继续返回，不提供自动发送授权|

## 最终测试证据

报告均位于 `.local/quality-pilot/`。以下报告全部通过；有重叠，不能把重跑简单相加成独立覆盖。

|报告|结果与范围|
|---|---|
|browser-s04-store.xml|9 passed：12 个授权并发竞争同消息、账号隔离、限额/冷却/本地日期、排队过期、旧任务与不可释放边界|
|browser-s04-adapter.xml|27 passed：原 XHS 导航、排队/启动、准备发布和回复适配器|
|browser-s04-dom.xml|14 passed：含 9 个真实 Chromium 合成 DOM 场景，验证并集去重、多输入/按钮、无归属控件、contenteditable、禁用、无授权及跳登录|
|browser-s04-worker-final.xml|16 passed：实际临时状态、Core/Evidence 和 SQLite；异步诊断后变更消息/回复/风险/接管/知识/证据/规则/健康/环境/文件，点击后两类异常和重放|
|browser-s04-support-regression.xml|90 passed：S02/S03 服务与 API、抖音 Worker、运营策略/健康、既有评论回执存储|
|browser-s04-api-complete.xml|43 passed：29 项 XHS 发送授权及 14 项原平台浏览器发布 API；前者包含双请求并发和交接不明，所有浏览器启动均替换为记录器|
|browser-s04-adjacent-api-final.xml|41 passed：原草稿和运营规则接口邻接回归|
|browser-s04-ui-final.xml|15 passed：账号 opt-in 保留抖音作品范围；手工复制、单击一次、保存/规则等待期间编辑、启动失败/网络不明|
|browser-s04-ui-poll-final.xml|4 passed：运行中继续轮询、丢失记录、关闭窗口、点击错误|
|browser-s04-ui-uncertain-final.xml|4 passed：按实际 ApiError 的 detail.details 包装复验启动结果不明|
|browser-s04-ui-preclick-final.xml|1 passed：点击前授权过期时显示真实阻止原因|
|browser-s04-workspace-regression.xml|52 passed：S03 的 20 项线程 UI、导航、无障碍、状态同步/备份、S02 知识 UI|

以上 316 次执行，按 class/name 去重后为 **307 个不同用例，最终全部通过**。汇总：`.local/quality-pilot/browser-s04-verification.json`。测试中的浏览器网页、账号、消息、证据均为合成数据；没有点击真实平台。

测试期间发现并修正：共享启动回调替换误伤原发布函数，发布邻接回归曾返回 500，已恢复原回调并复验全部 14 项；API 错误补充字段实际位于 detail.details，已修正前端读取和对应合成响应；DOM 测试页面补充 UTF-8；等待条件改为布尔值；证据撤销测试改为真实 KnowledgeService 撤销并验证异步诊断确实完成，避免测试自身异常被当成业务阻止。失败不算通过，最终报告取相应用例的成功复验。

## 视觉、构建与静态检查

- `browser-s04-visuals-final/report.json`：24 个固定视觉场景通过，changed_pixels 全部为 0，未更新基线。该比较覆盖既有固定输入，不替代发送异常状态的专项断言。
- `browser-s04-ui/pending-verification-desktop.png`、`pending-verification-mobile.png`：1440px/390px 待核实页面已目视检查；移动页无横向溢出。截图是合成服务，不是平台回执。
- 61 个 JavaScript 脚本 Node 语法、11 个 Python AST、网页 final 构建通过。
- S04 precision、浏览器 registry JSON/引用、原 registry refs 和相关 git diff/new-file 行尾空白检查通过。

## 测试规则文件误写及恢复说明

最早的两次新增 API 试验里，夹具沿用了 create_app 的默认 OperationsPolicyStore，误把测试回复配置写入工作目录规则文件。浏览器启动始终为测试记录器，且原规则的平台人工限制仍在，没有执行真实发送。发现后改为显式临时规则存储；后续成功验收均使用隔离规则和数据。

已依据 `.local/workflow-state.json` 中已有 settings.operationsPolicy 业务快照恢复规则，确认未涉及的规则字段一致；恢复记录为 `.local/quality-pilot/browser-s04-policy-restore.json`。没有误写前逐字节备份，因此不声称与误写前文件逐字节一致；恢复依据是已有业务快照。恢复后的 SHA-256 为 `9a173600d8b6defdc3daad504463ed8328395a178299160874b61b7922c3ee34`，后续测试和最终检查保持不变。

## 验收边界

本机 done 不代表真实平台页面的控件、消息 ID、账号实际身份或送达已验收。全局/账号/环境门和单账号低频试点边界保持；不扩大扫描范围，不引入平台发布 API。S05 仍需独立验证接管记录、人工 sent/not_sent 和结果归档；整个目标保持 active。
