# BROWSER-C11 验收证据

日期：2026-11-03。范围：本地 SQLite/API 与隔离 Playwright fixture；没有调用真实模型、外部来源、平台发布、客服或翻译。

## 实现结果

- 开工审计确认工作台草稿当前是 `workflow-state.json` 中的本地 `state.contents`，`version` 通常一直为 `v1`，没有可查修订历史。CanonicalContent 记录有 C05 证据基础的技术底稿；Production `VariantStore` 还要求源版本和区域版本，不能替代自由平台草稿历史。
- 新增 `modules/content_studio/draft_revisions.py`。版本快照/差异存入 `draft-revisions.sqlite3`，每个草稿按版本号顺序追加。SQLite 触发器拒绝修订 UPDATE/DELETE；记录包括 UTC 时间、操作者、编辑面快照、字段路径变化、快照 SHA-256 与前一版本 hash。
- 服务与 `/internal/console/state` 现有 worker write lock、expected revision/CAS 和同一工作流保存事务配合：先在 SQLite 事务中暂存修订，只有当前 JSON 文件替换成功后才提交；数据库提交失败时恢复原状态文件。集成测试覆盖该回滚。
- 历史快照忽略 approval/status/updated、投递和平台发布事实；这些变动不会形成内容版本。标题、正文、栏目、标签、平台变体、素材、来源/事实复核、贡献等编辑面字段纳入快照。图片 `data_uri` 转为其 UTF-8 字节长度和 SHA-256，原始图像内容不进入修订库/API 响应。
- 服务端生成 `editorialRevision` 当前指针和审批 `contentRevisionNo`、`contentRevisionHash`。浏览器传入的编号和 hash 不被信任。编辑面改变沿用已有 `authorize_snapshot()` 规则，清除审批并将 `ready` 退回 `review`；下次人工审批绑定新版本。
- `GET /internal/content/drafts/{draft_id}/revisions` 返回修订时间线；认证路由使用 `resource:read`。内容卡片增加可访问的版本历史弹窗，按版本展示操作者、时间、字段路径以及修改前/修改后值。没有添加版本回滚。
- console state 与本地身份模型目前没有组织租户边界，因此这里按单本地工作区保存，以认证 Console User ID 标记操作者；没有把记录描述成跨租户隔离。浏览器发布/发送路径保持不变。

## 验证

- 新增的修订存储、IAM、API、Playwright UI，加上本地草稿 API、C07 事实复核、C08 贡献记录、C10 栏目/系列回归：**102 passed, 1 warning**。警告是既有 Starlette/AnyIO `BlockingPortal` 弃用提示。
- 覆盖新稿 v1、内容编辑 v2、生命周期字段不产生内容版本、正文/平台变体 diff、客户端伪造修订值、素材摘要、审批绑定与失效、hash 链、SQLite append-only 触发器、未知草稿 404、事务失败回滚。
- 390px 浏览器检查页面与版本历史对话框无横向溢出；文本差异与版本时间线正确显示。所有测试网络请求仅到 fixture/local host。
- Python 编译、`node --check apps/web-console/src/assets/studio-revisions.js`、任务卡精度 `scoped=1 precise=1 gaps=0`、任务卡 registry 引用 `checked=157 errors=0` 和 `git diff --check` 通过。
- 全仓 `python scripts/check_json_schemas.py` 报告两个与 C11 无关的既有工作区问题：`topic-pool.schema.json` 顶层对象未闭合、缺少显式 required 列表。C11 没有新增 JSON schema，也没有修改该文件。

## 文件

- 任务卡：`docs/tasks/BROWSER-C11.md`
- 修订服务：`modules/content_studio/draft_revisions.py`
- API/审批持久化：`apps/api/main.py`、`modules/iam/domain/console_permissions.py`
- 历史 UI：`apps/web-console/src/assets/studio-revisions.js`、`apps/web-console/src/assets/studio-revisions.css`
- 测试：`tests/unit/content_studio/test_draft_revisions.py`、`tests/integration/test_draft_revisions_api.py`、`tests/integration/test_draft_revisions_ui.py`
