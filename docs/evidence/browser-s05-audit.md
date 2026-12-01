# BROWSER-S05 审计记录：人工接管与重复回复防护

状态：done。本机代码、服务/API、隔离页面验收完成；日期 2026-11-03。S03/S04 的既有边界继续保留，没有新增平台消息 API、扫描范围或发布路径，没有操作真实账号或实际发送。

## 结果与依据

人工接管和发送回查现在由后台在已有工作区版本锁内验证，不能只靠前端改 status。接管需处理人和 5–500 字说明，后台记录实际提交者及接收时间。escalated/human_owned 不可生成或自动发送；普通风险下拉框、整份状态保存、删除/复制旧消息均不能把同一消息直接重开。

待核实与已完结正文只读。sent/not_sent 回查须填写操作人、说明并匹配原消息；sent 只能将原发送正文追加一次，变为 verified；not_sent 变为 human_owned，保留原正文与原核实记录，不释放 S04 claim。后续单独人工发送必须确认，保存为 done 和独立 manualSendConfirmation；不会把原自动 not_sent 覆盖成自动成功。

新消息默认继续原人工队列。操作员在导入窗口明确复核并填写复核人/原因，且有新稳定消息 ID、同账号/平台/渠道/会话键时，才可重新进入草稿流程。新轮次清除旧自动授权和发送/核实字段；归档保存原消息、回复、接管、核实、人工确认、任务 ID、未知结果与复核理由，最多 50 轮，可在页面展开查看。

## 发现与修复

|问题|处理|
|---|---|
|整份状态 PUT 不验证人工状态转换，改 status 或复制消息可绕过 UI|新增 normalize_support_transition，在现有 revision/write lock 内验证后才写盘；拒绝受保护记录删除、同消息复制、历史改写和无新消息/复核的重开|
|待核实回复可编辑，回查时可能确认后来改写的正文|待核实及完结正文只读；保存/复制处理保持原文；后台同时检查正文、消息、历史和发送元数据|
|人工接管字段只由客户端填写，可伪造提交时间和提交身份|保留人工自报 owner/verified_by，另以服务器实际 actor 写入 recorded_by，接收时间由后台生成；两者不冒充平台身份核验|
|缺字段/未知结果、旧表单、双击和保存失败缺乏明确闭环|必填校验、线程/账号/消息表单绑定、单线程在途保护；成功提示等后台确认；取消不改状态；失败保留恢复数据并显示未确认|
|人工接管后手工确认被记作 verified，覆盖 not_sent 来源|普通/接管后的手工确认统一 done，记录独立 manualSendConfirmation；原 sendVerification.not_sent 和原尝试正文仍保存|
|新消息携带上一轮 sendOutcomeUnknown/sendJobId，或人工队列不能明确开启新轮次|统一归档和字段清理；默认仍人工处理，显式复核和新的稳定消息才开启新轮次|
|旧 reply_submitted 没有回查表单；历史 human_owned 缺接手记录时无法补全|两种待核实状态使用同一表单；提供补全旧接管字段，仍不开放自动动作|
|后台接管完成时更新整页会清空另一个账号的表单|仅刷新目标会话行、状态和计数，保留当前其他会话未保存的接手人、说明与草稿|
|周期会话观察可在异步等待后回写旧对象，并全量重建人工表单|批量缓冲观察结果，重新核对 state/账号引用；加载、冲突、导入期间不回写；人工页仅刷新账号区域|

## 实现文件

- `modules/support/handoff.py`：转换与历史验证、后台 actor/time、归档和旧记录兼容；完全不调用 AutomaticReplyStore.release_pre_click。
- `apps/api/main.py`：在现有整份工作区保存的权限与版本检查后调用转换服务；无效转换返回 400 并保持原文件/发送 claim。
- `apps/web-console/src/index.html`：表单绑定、持久化确认、只读正文、独立人工确认、复核后新轮次、完整历史及目标行刷新；改进的是既有状态观察，不是发布路径。
- `apps/web-console/src/assets/inbox-workspace.js`：受保护状态禁用普通风险编辑。
- `scripts/check_workspace_visuals.py` 与 `test_workspace_state_ui.py`：隔离独立周期观察对静态视觉/只读导出计数的干扰，保留真实初始请求和原断言。

## 最终验证

报告位于 `.local/quality-pilot/`，全部最终通过。

|报告|执行结果|
|---|---|
|browser-s05-service-api-final.xml|44 passed：22 项转换服务、13 项当时的接管 API，以及权限/业务备份邻接|
|browser-s05-support-regression.xml|95 passed：转换与接管 API、S03 服务端线程、S04 授权和实际临时数据 Worker|
|browser-s05-ui-final.xml|9 passed：接管、回查必填/取消/双击、原文冻结、明确复核、新消息、跨账号表单、保存失败和模型转人工|
|browser-s05-ui-additional.xml|3 passed：not_sent 后另行人工发送、补全历史接管记录、正常周期观察保留表单并在冲突时停止|
|browser-s05-inbox-regression.xml|40 passed：S03/S04 页面回归|
|browser-s05-final-supplement.xml|17 passed：最终 14 项接管 API、3 项视觉门禁与编辑滚动检查，包含真实布局偏移的失败注入|
|browser-s05-workspace-final.xml|32 passed：导航、无障碍、工作区状态/导出/恢复、S02 知识 UI|

共 240 次执行，按 testcase class/name 去重为 **192 个不同用例，最终全部通过**。去重汇总：`browser-s05-verification.json`。API 检查实际写入临时状态并核对 SQLite claim；回查、重放、人工确认及新轮次后旧 claim 保持 outcome_unknown，未释放。无效写入和旧 revision 被拒绝，历史不会重复追加。

### 视觉与静态检查

- `browser-s05-visuals-settled/report.json`：24 个场景零像素变化，没有更新基线，没有遮挡业务区域。初次差异分别来自尚未同步的账号观察和恰逢周期 health 检测的瞬态状态，不是样式改动。
- 视觉夹具在制造指定业务冲突前等待既有保存完成，并暂停周期 interval，使截图代表已稳定的合成状态；初始检查和真实 timeout 继续执行。周期观察功能未在生产代码中关闭，另由 UI 专项用例验证；真实 40px 布局偏移仍令视觉门禁失败。
- `browser-s05-ui/reviewed-round-desktop.png`、`reviewed-round-mobile.png` 已目视检查：新轮次默认待判定、旧处理人/说明/问题/回复/复核来源可查看；390px 无横向溢出。截图为合成服务，不是平台送达回执。
- 61 个 JavaScript 脚本 Node 语法、7 个 Python 文件 AST、网页 final 构建通过；S05 precision、browser registry JSON/引用、原 registry refs、git diff 和新文件行尾空白检查通过。

### 调试与回归说明

- 初次页面用例的“无任何 PUT”断言误计入了无关偏好保存，已改为验证不发生非法接管/核实转换，合法状态保存仍实际校验。
- 新的目标行格式化函数曾放在局部作用域，后台更新触发 ReferenceError；已移到正确共享作用域，跨账号表单及 S03/S04 40 项页面复验通过。
- 工作区导出回归曾在下载期间碰上独立周期会话观察，PUT 数量增长；该单一计数阶段现在停止独立周期回调并排空既有网络/保存，再测量导出。保存失败/重试、编辑保留、零导出写入和敏感字段脱敏断言均保留，32 项最终通过。

## 边界与剩余工作

记录的是人工自报检查结果；recorded_by 证明谁向本系统提交，不证明自报姓名、平台账号身份或消息已送达。没有连接真实平台。普通状态保存/备份不能删除受保护的未结/已结记录来绕过回复边界，应保留这些记录后再合并恢复数据；本轮未增加危险的清空入口。

本轮未修改本机运营规则文件；其 SHA-256 始终为 `9a173600d8b6defdc3daad504463ed8328395a178299160874b61b7922c3ee34`。原浏览器发布、S04 一次性 claim、抖音读取范围和平台开关保持。

S05 的本机 done 不等于整个目标完成。A02/A03 继续跳过；G01–G10 仍待开发/验收，目标保持 active。
