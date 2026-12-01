# BROWSER-C11 — 版本差异与审批失效

状态：done。Owner：team/content-studio、team/web-console。依赖：BROWSER-C05、BROWSER-C07、BROWSER-C08、BROWSER-C10。开工审计：`state.contents` 草稿目前只保留可编辑的当前状态；编辑器保存时把 `version` 保持为已有值（通常 `v1`），没有不可变的逐稿历史或差异视图。`authorize_snapshot()` 已在服务端对任何编辑面变化清除 `approval`，并把 `ready` 退回 `review`；浏览器编辑器也做同样失效处理。CanonicalContent 的不可变版本只代表有证据的技术底稿，`VariantStore` 还要求绑定 C05 来源和区域配置，不适用于现存任意平台草稿。因此 C11 为工作台草稿单独记录修订，不混淆底稿/发布版本，也不改平台发送链路。

## 目标与边界

- 草稿首次写入形成 v1；标题、正文、标签、栏目、各平台变体、素材引用、来源/事实审阅和贡献关联等编辑面变化，服务端追加下一修订。审批、状态、更新时间、投递结果和发布编号变化不增加内容修订。
- 每条修订保留规范化快照、字段路径差异、版本号、时间、服务端记录的本地操作者 ID、快照 SHA-256 和前一修订 hash。修订只追加，数据库拒绝 UPDATE/DELETE；不保存图片 data URI 原文，只保存该素材的 SHA-256 与字节数。
- API 只返回指定 draft ID 的修订史；历史既可查看快照，也可查看新增、删除和修改字段。内容正文留在本机工作流数据目录，不发送模型或外部服务。
- 服务端为每个 `state.contents` 行生成只读 `editorialRevision` 指针；客户端传入的修订号/hash 不作为事实。新审批由服务端附加当前 `contentRevisionNo` 与 `contentRevisionHash`。若内容修订变化，当前审批必须清除并把 ready 退回 review；老稿首次接入历史时由当前服务端快照建立初版。
- 现有服务端 `authorize_snapshot()` 是审批失效的权威检查；修订记录由同一 `/internal/console/state` 保存路径在 revision 锁内与当前状态协调写入。并发旧快照仍返回 409，不产生历史记录。
- 不把 `state.contents` 宣称为 CanonicalContent，也不声称版本等于事实正确、翻译通过、版权成立或平台已经发布。历史不支持恢复/回滚；需要重编辑后重新审批。
- 不接平台 API、不新增或修改平台发布/发送动作，不触发模型、翻译、客服、视频或外站请求。

## 实现规格

- 新增 `modules/content_studio/draft_revisions.py`：本机 SQLite append-only 草稿修订表；明确当前控制台使用单一本地工作区，没有组织租户字段，操作者用已认证 Console User ID 或 `local-development` 标记。存储只放在 `CONSOLE_STATE_PATH` 同目录，不跨工作区复用。
- 使用当前 console-state 写锁、expected revision/CAS 和 SQLite `BEGIN IMMEDIATE`；一次状态保存写入历史或当前 JSON 任一失败时回滚另一侧。只对服务器当前快照与提议快照计算差异，不接受客户端提供的历史、hash、修订号或审批绑定。
- 快照保留整条草稿的非生命周期字段，但对 `data_uri` 做摘要化；拒绝畸大/非 JSON 的快照。`status`、`approval`、`updated`、投递与平台发布字段不计入内容快照。删除草稿不物理删除历史。
- 增加 `GET /internal/content/drafts/{draft_id}/revisions` 只读 API，要求 `resource:read`；不存在的修订返回明确 404。响应字段严格包含修订号、时间、操作者、hash、快照和差异。
- 在内容卡片加入“版本历史”，按新到旧展示修订号、时间、操作者、变更字段和正文/变体差异；素材仅展示摘要，不把 data URI 放入页面。390px 视图可读且不横向溢出。
- 审批保存时由服务端记录所审批的修订号/hash。现有编辑面变化和审批失效规则保留并补强；审核字段变化不制造内容新版本。旧审批数据通过首次服务端修订重建绑定，不信任浏览器传值。

## Given–When–Then

1. 新草稿进入服务端保存 → 获取历史 → 有服务端生成的 v1 快照与 hash，客户端提交伪造版本号/hash 不会改变它。
2. 编辑正文、栏目、标签或平台变体并保存 → 查看历史 → 新版本只记录发生变化的字段和前后值；重复保存无变化不增加版本。
3. 替换图片/素材 → 查看历史 → 可确认素材指纹变化，历史响应和数据库不包含原始 data URI。
4. 处于 ready 且已审批的草稿发生任何编辑面改变 → 保存 → 审批移除、状态退回 review、新版本写入；随后新审批引用当前版本号和 hash。
5. 只改审批、状态或发布结果字段 → 保存 → 不创建内容修订；历史审批仍绑定原内容 hash。
6. 客户端伪造历史、哈希、修订号或审批绑定 → 保存 → 服务端丢弃/重建服务端控制字段，原历史不可变。
7. 使用旧 expected revision 并发保存，或历史事务/当前文件写入失败 → 请求 → 状态与历史不留下半边提交。
8. 无修订、越权/未知字段、缺失 ID、超大快照、404 和 390px UI 场景 → 得到明确错误或空态；不触发模型/外部平台请求。

## 验证

- 单元：初版、字段路径 diff、重复无变化、图片摘要、只追加触发器、hash 链、历史恢复/错误/体积限制和事务失败回滚。
- API/IAM：读权限、未知草稿、状态 CAS 冲突不落历史、client 伪造字段、editor 编辑审批失效、reviewer 审批绑定、publication metadata 不新增内容修订。
- 浏览器：修订时间线、文本差异、历史空态、服务不可用提示、审批与编辑关联、390px 无横向溢出。
- 运行任务卡精度/registry 引用、schema 与 Python/JS 语法检查、C11 集成/UI 回归及必要的 C07/C08/C10 邻接 UI 回归。不得访问真实平台或调用真实模型。

## 实施与验收结果

新增本地 `DraftRevisionStore` 和 `draft-revisions.sqlite3`，通过 console state 保存写锁、CAS 和 SQLite 事务追加修订；任一侧写入失败会回滚另一侧。每条修订保存服务端快照、递归字段差异、操作者、UTC 时间、快照指纹和前一修订 hash，数据库触发器禁止修改/删除。图片 `data_uri` 只保留 SHA-256 与字节数。客户端伪造修订号、hash 或审批绑定会被服务端生成值覆盖。

`/internal/content/drafts/{draft_id}/revisions` 只读 API 返回指定草稿历史并使用 `resource:read`；内容卡提供桌面/移动端修订时间线和前后字段值。审批保存时写入服务端确认的 `contentRevisionNo`/`contentRevisionHash`；编辑面变化沿用既有服务端政策，清除审批、将 `ready` 退回 `review` 并追加新版本。审批、投递、状态或更新时间变化本身不制造内容版本。未增加恢复/回滚功能。

当前 console state 是单一本地工作区 JSON，Console User 也没有 tenant ID；本实现与该真实边界一致，使用本地操作者 ID，不宣称跨租户修订隔离。CanonicalContent/VariantStore 不被改写。平台浏览器窗口、账号操作、平台发送链路和模型/外部服务调用均未因 C11 改动。

C11 单元、权限、API、UI，加上草稿 API 与 C07/C08/C10 相邻服务/UI 回归：**102 passed, 1 warning**。唯一警告为 Starlette/AnyIO `BlockingPortal` 弃用提示。C11 390px Playwright 检查无页面或对话框横向溢出；测试请求仅到本地 fixture。Python 编译、`node --check` 修订脚本、任务卡精度 `scoped=1 precise=1 gaps=0`、任务卡 registry 引用 `checked=157 errors=0` 和 `git diff --check` 通过。

全仓 `check_json_schemas.py` 仍报告未由 C11 修改的 `topic-pool.schema.json` 有 2 项校验错误（顶层对象未闭合、缺少显式 required 列表）；C11 没有新增 JSON schema。详细记录见 `docs/evidence/browser-c11.md`。

## allowed_paths

`modules/content_studio/draft_revisions.py`、`apps/api/main.py`、`modules/iam/domain/console_permissions.py`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/studio-revisions.js`、`apps/web-console/src/assets/studio-revisions.css`、`tests/unit/content_studio/test_draft_revisions.py`、`tests/unit/iam/test_console_permissions.py`、`tests/integration/test_draft_revisions_api.py`、`tests/integration/test_draft_revisions_ui.py`、`tests/integration/test_local_draft_api.py`、`tests/integration/test_cross_locale_fact_review_ui.py`、`docs/tasks/BROWSER-C11.md`、`docs/evidence/browser-c11.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。
