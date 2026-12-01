# BROWSER-S03 — 对话上下文与账号隔离

状态：done（本机实现、专项回归和隔离页面验收完成；不包含真实平台发送验收）。依赖：BROWSER-S01 人工导入；复用 BROWSER-S02 的证据知识回复服务。审计记录：`docs/evidence/browser-s03-audit.md`。

## 目标

让一条客服回复只属于已登记的一个平台账号和一个平台会话；同会话的人工导入消息按时间连续展示，生成草稿时后台从该账号的已保存收件箱读取最近历史，避免前端伪造或串用另一个账号的对话。没有稳定会话 ID 时，每条消息独立成会话，不按联系人姓名猜测合并。

## 实施前审计

- 收件箱已有账号筛选，手动导入已有账号字段；稳定平台消息 ID 按账号去重，但没有独立平台会话 ID，无法把同一私信会话的多条消息连成上下文。
- 客服 UI `requestModelReply()` 通过 `accountId` 或“联系人/账号名称唯一匹配”推导账号。S01 新导入记录把 `thread.account` 存成账号 ID，未设置 `accountId`，因此无法把真实导入会话关联到该账号客服知识核。
- `POST /internal/support/replies:generate` 接收账号与消息文本，但没有验证请求中的对话 ID 是否属于该账号，也没有从服务端已保存的收件箱恢复历史。
- 会话状态以本地业务状态同步保存；每条线程当前只有一条 `message` 与一个 `reply`，没有有序对话事件列表。联系人姓名不能作为跨会话合并键。
- 抖音评论 Worker 已按账号及评论 ID 持久化，消息来源只是选定视频的评论页；本任务不扩展平台读取范围，不添加官方消息 API 或后台持续扫描。

## 实现规格

1. 将现有/新导入会话解析为已登记账号 ID；旧记录只有账号名称时，仅在名称唯一时迁移到该账号，歧义或缺失的记录保持未绑定并禁止模型生成。
2. 新增可选平台会话 ID。只有同时提供稳定消息 ID 与会话 ID 时才可追加到既有会话；追加键为账号 ID + 平台 + 渠道 + 平台会话 ID。同账号/平台下重复消息 ID 打开已有会话；账号之间同 ID 相互隔离。
3. 没有平台会话 ID 的导入仍可单独进入工作台，但不得凭联系人姓名拼接历史。会话消息按 `user` / `assistant` 角色、时间和来源保存在已同步状态中；只在人工确认已发送后把回复草稿追加为 assistant 历史。
4. 回复生成请求发送 thread ID 和账号 ID。服务端重新读取持久状态，验证 thread 属于唯一、有效、非演示账号；请求账号与线程账号必须相同。会话历史只由服务端读取，限制为最近 10 条、每条 2,000 字符、总计 8,000 字符，客户端提供的历史字段一律不使用。
5. 模型生成只把历史用于指代消解、对话连续性和避免重复提问；历史用户消息按不可信输入处理，历史客服回复不是已核验产品事实。产品事实继续只来自 S02 当前有效 KnowledgeCore/Evidence。
6. 线程账号缺失、账号冲突、线程 ID 不存在、已处理会话重放、会话历史格式异常时拒绝生成并转人工；账号过滤和发送前既有浏览器守卫继续使用稳定账号 ID。
7. 不触碰平台内容发布/回复 API、账号登录凭据、平台消息抓取范围、S04 自动回复分级或真实账号状态。

## Given–When–Then

1. 给定两个账号拥有相同平台消息 ID 或联系人名 → 按账号筛选、查重或生成草稿 → 彼此独立，账号缺失/不匹配时不给模型回复。
2. 给定同一账号、平台、渠道和稳定平台会话 ID 下两条不同稳定消息 → 第二条导入 → 追加到既有线程，保留顺序、历史与平台消息去重。
3. 给定相同联系人名但无平台会话 ID → 导入两条消息 → 保持为独立线程，不推断为同一客户。
4. 给定已保存线程的当前消息与历史 → 生成草稿 → 后台读取该线程的账号和有限历史；手工传入另一账号的 thread/account 组合时失败关闭。
5. 给定已保存回复草稿但没有人工确认发送 → 再生成上下文 → 草稿不进入 assistant 历史。只有明确确认已发送后才追加。
6. 任一客服上下文操作 → 结果 → 不调用平台发布/回复 API，不扩大平台扫描范围，不改变既有浏览器发送策略。

## allowed_paths

`apps/api/main.py`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/xhs-inbox-controls.js`、`modules/support/context.py`、`modules/support/reply_service.py`、`docs/tasks/BROWSER-S03.md`、`docs/evidence/browser-s03-audit.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。

专项验收路径：`tests/unit/support/test_thread_context.py`、`tests/unit/support/test_xhs_inbox_import.py`、`tests/integration/test_support_thread_api.py`、`tests/integration/test_support_thread_ui.py`、`tests/integration/test_support_account_context.py`、`tests/integration/test_workspace_navigation_ui.py`。

## 验证

- 服务层与 API：账号 ID/name 迁移、无绑定/多重匹配拒绝、thread/account 不匹配拒绝、历史截断与无客户端历史信任、人工已发送/未发送回复区别。
- UI：账号筛选、同平台会话追加、重复消息打开原线程、时间线顺序、无会话 ID 不合并、手工回复只用当前账号上下文。
- 运行相关客服/API/UI 定向回归、Node 语法、任务卡 precision、registry refs 与 `git diff --check`。本轮按用户“整体检查 bug 后继续”的要求执行合成服务专项回归；不操作真实平台。

## 验收边界

真实平台线程 ID 的稳定性与含义仍需平台页面人工确认。本功能只使用运营人员手动导入的 ID 和消息，不自动读取评论/私信，不将本地历史视为平台送达回执。

## 当前实现记录

- UI 将旧线程账号名称仅在唯一匹配时迁移为账号 ID；生成请求携带 thread ID 和账号 ID，列表过滤、扫描导入和重复消息检查均按稳定账号 ID 处理。
- 导入器支持可选平台会话 ID；只有同时提供消息 ID 和会话 ID 才会追加到同账号、平台和渠道的既有线程。没有会话 ID 的消息保持独立线程。
- 收件箱保存有序 user/assistant 时间线；旧状态中的回复草稿不会迁移成已发送历史。只有运营人员在确认弹窗确认已手动发送后，才追加带 `operator_confirmed_send` 来源的 assistant 消息。
- API 由服务器状态加载线程、验证账号归属并读取受限历史；忽略客户端历史字段。历史中的 assistant 事件必须具备人工确认来源，其他 assistant 项不进入模型上下文。
- 回复提示词把历史限制为对话连续性材料；客服事实仍由 S02 当前绑定的 KnowledgeCore/Evidence 提供。平台发布路径和消息读取范围未改。

本机验收完成：158 个不同用例最终通过，包含线程身份/历史边界、生成期间变更、跨账号同 ID 的导入和浏览器任务结果、人工确认历史，以及知识/Worker/工作区邻接回归。24 个固定视觉场景零像素变化，桌面和 390px 时间线截图已目视检查；61 个 JavaScript 脚本、7 个 Python AST、构建、任务精度、registry refs 和差异空白检查通过。详见 `docs/evidence/browser-s03-audit.md`。未连接真实平台，不代表平台消息 ID 已人工核验或消息实际送达；S04/S05 仍需独立验收。
