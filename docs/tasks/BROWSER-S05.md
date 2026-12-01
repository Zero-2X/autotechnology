# BROWSER-S05 — 人工接管与重复回复防护

状态：done（本机实现、服务/API 与隔离页面验收完成；不包含真实平台送达或身份核验）。依赖：S03 thread/account 上下文；S04 一次性自动回复授权与发送回执。审计记录：`docs/evidence/browser-s05-audit.md`。

## 目标

遇到高风险、知识不足、身份不明或发送结果不清时，将会话明确交给人工并记录谁接手、何时接手及原因。已转人工的会话必须停止继续生成自动草稿。对已点击但未回查的回复，运营人员核实平台结果后登记为已发送或确认未发送；确认未发送也只转人工后续，不自动重试。

## 实施前审计

- 前端在高风险或 `requires_human` 时会把线程设为 `escalated`，但不稳定保存交接原因/责任人/时间，也没有“接手”工作流。
- `renderConversation()` 没有把 `escalated` 纳入生成按钮禁用条件；API `resolve_support_thread_context()` 也未拒绝 `escalated`，低风险线程在模型要求人工后仍可再次生成。
- XHS 自动回复点击后变为 `sent_unverified` 并禁用发送按钮，但 UI 没有人工登记“平台已核实发送/已核实未发送”的入口，线程无法闭环。
- 手工确认发送会被记为 `done` 并追加 assistant 历史；该路径已有确认弹窗，需保留。S04 的自动发送一次性消息 claim 不能由人工“未发送”核实自动释放，否则会把人工回查变成自动重试。
- 抖音评论 Worker 已把 `outcome_unknown` 保留为不可重试并提供人工回查原因；不扩大读取或评论范围。

## 实现规格

1. `escalated` 与新增 `human_owned` 状态在 API 服务端拒绝再次生成回复/自动发送。只有运营人员通过明确的人工复核操作、记录理由并重新导入一条新消息，才开始新的客服轮次。
2. 人工接管记录 `owner`、`note`、`accepted_at`、`accepted_by`，保留触发接管的 `human_review_reason`。状态面板显示原因和接手记录，后台补记实际提交账号与接收时间；不能由普通风险下拉框或整份状态保存隐式解除交接。
3. `sent_unverified` 线程显示平台回查表单，要求操作人、回查说明和结果：`sent` 或 `not_sent`。`sent` 转成 `verified`，追加带人工核实来源的 assistant 消息；`not_sent` 转成 `human_owned`，保留草稿用于人工处理并撤销 UI 自动资格。
4. 两种回查结果均保留 S04 的 SQLite 自动发送 claim，不释放为可重试；不确定时可取消表单并维持 `sent_unverified`。普通会话手工发送仍走确认弹窗并追加 assistant 历史。
5. 明确区分 `escalated`（等待人接手）、`human_owned`（人工处理中）、`sent_unverified`（平台结果待核）、`verified`（人工核实已发送）和 `done`（人工确认已发送），列表、时间线和按钮状态与后端门禁一致。人工接管后另行手工发送同样记为 done，保留原自动发送 not_sent 核实记录，并独立保存 manualSendConfirmation。
6. 不增加平台消息扫描、客服发布 API、账号登录方式或内容发布路径；不触发真实平台动作。

## Given–When–Then

1. 给定 `escalated` 或 `human_owned` 会话 → 调 UI 或 API 生成回复 → 前端禁用且后端失败关闭，直到新消息建立新轮次。
2. 给定 `escalated` 会话 → 操作员填写接手人和复核说明 → 保存 `human_owned` 及审计字段，视图显示接管记录，自动发送授权不可用。
3. 给定 `sent_unverified` 会话 → 人工回查确认已发送并填写操作人/说明 → 状态为 `verified`，时间线追加人工核实的 assistant 回复，不能重复发送。
4. 给定 `sent_unverified` 会话 → 人工回查确认未发送并填写操作人/说明 → 状态为 `human_owned`，自动发送仍不可重试，回复由人工复制/发送并单独确认。
5. 给定回查结果未知或未填写必需字段 → 保存回查 → 拒绝更改状态，维持 `sent_unverified`。
6. 给定新的平台消息 ID 进入已完结会话 → 新消息进入同账号会话 → 旧交接/核实记录保留在历史，新回复轮次不会复用旧自动授权。

## allowed_paths

`apps/api/main.py`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/inbox-workspace.js`、`modules/support/context.py`、`modules/support/handoff.py`、`modules/support/automatic_reply_store.py`、`modules/support/reply_service.py`、`scripts/open-xhs-session.py`、`adapters/xiaohongshu/operator.py`、`apps/web-console/src/assets/douyin-comment-controls.js`、`scripts/check_workspace_visuals.py`、`docs/tasks/BROWSER-S05.md`、`docs/evidence/browser-s05-audit.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。

专项验收路径：`tests/unit/support/test_handoff.py`、`tests/integration/test_support_handoff_api.py`、`tests/integration/test_support_handoff_ui.py`、`tests/integration/test_workspace_state_ui.py`；沿用 S03/S04 和工作区/备份邻接测试。

## 验证

- 服务/API：转人工状态重复生成阻断；交接字段验证和持久化；sent/not_sent 状态迁移；未填写/未知结果拒绝；历史追加一次；S04 claim 不被释放。
- UI：责任人/说明提示、状态与按钮禁用、手工确认发送、待回查两种核实、列表状态、时间线证据展示。
- 按用户“整体检查 bug 后继续”的授权运行服务/API、合成浏览器和隔离 UI 定向回归，同时做静态语法、precision、registry、构建和差异空白检查；不打开真实账号、不发送真实消息。

## 验收边界

工作台记录的是人工自报回查结果，不代表平台 API 回执。192 个不同用例最终通过，24 个静态视觉场景零像素变化；视觉夹具保留初始请求/真实超时但暂停周期轮询，周期行为由独立 UI 用例验证，不更新基线或遮挡业务区域。61 个 JS、7 个 Python AST、构建、precision/registry/空白检查通过。审计与去重报告见 `docs/evidence/browser-s05-audit.md`。本机 done 不代表真实平台页面、账号身份或实际送达已验收。

## 最终实现记录

- `modules/support/handoff.py` 在已有工作区版本锁内校验状态转换，拒绝改写待核实正文/历史、直接重开、删除或复制受保护消息；后台规范化提交人和时间。
- 接管与回查提交等待后台确认；取消/缺字段/未知结果保持原状态；保存失败保留恢复数据并明确提示未确认。
- 待核实与已完结正文只读；普通风险下拉框不能解除交接。手动发送与自动回查分别记录，原 S04 claim 始终保留。
- 新消息默认继续人工队列；只有复核人、原因、新稳定消息 ID 和原会话键一致时才可明确开启新轮次。历史保留原问题、回复、交接/核实、手工确认、任务 ID 和未知结果，最多 50 轮，并清除当前轮旧字段。
- 后台确认与会话观察只更新必要节点，保留其他账号未保存表单；周期观察在加载/冲突/导入期间不回写，在人工页不全量重建表单。
