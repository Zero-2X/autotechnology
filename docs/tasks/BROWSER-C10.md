# BROWSER-C10 — 栏目与成稿系列管理

状态：done。Owner：team/content-studio、team/web-console。依赖：BROWSER-C03、BROWSER-C05、BROWSER-C08。开工审计：C03 TopicPool 的“主题系列”管理跨语言来源候选、固定来源快照和翻译方向；C04 EditorialCalendar 为 TopicOpportunity 设置负责人/优先级/日期；草稿 `pillar` 与账号 `topics` 均为自由文本；没有栏目目录、成稿系列和稿件集数/locale 关系。本任务定义面向已生成草稿的栏目和连载，不修改 C03 来源系列或 C04 选题排期。

## 目标与边界

- 提供租户范围的栏目目录，替代生成草稿时随手填写的栏目文本。栏目含名称、简介、状态、版本和创建/更新时间；同租户名称不区分大小写重复时拒绝。支持改名、改简介和软归档，归档栏目及其历史系列不删除。
- 每个成稿系列归属一个栏目，含系列名、简介、目标受众、计划集数、状态和版本。状态仅为 `planned`、`active`、`paused`、`completed`、`archived`。归档栏目不能新增系列或修改其活动状态；已有草稿关系和历史保留。
- 系列按正整数集数组织。每一集可分别绑定 `zh-CN`、`en-US` 等支持的 locale 草稿；相同集数可分别有中文/英文稿，以明确展示双语覆盖。服务端只保存草稿 ID 与标题快照、集号、locale；不复制正文，不声称已翻译、已审批、已发布或原创。
- 草稿关联只能指向存在于当前页面状态中的草稿，并由 UI 从草稿列表选择；服务端验证稳定 draft ID、标题和 locale 字段，但不把浏览器本地状态伪装为服务端 CanonicalContent，也不授权跨租户读取或改写草稿正文。系列数据库记录仍严格按认证 tenant 隔离。
- 一条草稿在同一租户的同一 locale 只能属于一个集位；一个系列的一个集位/locale 只能关联一条草稿。更换关联需显式确认，并以带预期版本的写操作覆盖引用。不会同步改动草稿内容或状态。
- 工作台提供栏目/系列目录、编辑/软归档、系列集数与语言覆盖视图，并允许草稿卡进入关联流程。新建草稿时必须从 API 载入的栏目目录选择；栏目 API 不可用或没有可用栏目时明确提示并阻止模型生成，避免退回自由文本。历史草稿仍显示其原 `pillar` 值，不自动猜测或迁移。
- 关联功能不调用模型、翻译、视频、发布、客服或外站；C03/C04、内容审批状态和平台操作权限不变。真实平台发布及跨语种内容质量仍需现有人工审核。

## 实现规格

- 新增 `modules/content_studio/series.py`，复用 CanonicalContent SQLite connection 与锁；建立栏目、系列、集稿关联、命令幂等记录。所有读写都带 `org_id` 条件；写入用 `BEGIN IMMEDIATE`、`expected_revision` 和 `Idempotency-Key`，同键同载荷重放返回原结果，同键异载荷返回冲突。输入采用严格白名单、UUID/字符串/长度/locale/正整数约束。栏目与系列用 revision 乐观锁；拒绝重复名称和集位冲突。
- 栏目与系列可软归档；不提供物理删除。系列创建要求同租户且 active 的栏目。增加/替换/移除集稿关系使用可回查的 revision 与命令记录。摘要投影列出集号、locale、draft ID、标题快照以及已填/计划格数，不含正文和账号凭据。
- 新增 `content-editorial-series.schema.json`，`additionalProperties: false`，约束目录投影、栏目、系列、草稿关联及 locale/状态枚举。服务端操作者、时间、trace、tenant 和版本均自行确定，客户端不可提交这些审核/审计字段。
- API：`GET /internal/content/studio/editorial` 查询当前租户目录；`POST /internal/content/studio/editorial/columns` 创建栏目；`POST /internal/content/studio/editorial/columns/{id}` 更新栏目；`POST /internal/content/studio/editorial/series` 创建系列；`POST /internal/content/studio/editorial/series/{id}` 更新系列；`POST /internal/content/studio/editorial/series/{id}/episodes` 创建或替换集稿关联；`POST /internal/content/studio/editorial/series/{id}/episodes/{episode}/{locale}:remove` 移除关联。读取要求 `resource:read`，变更要求 `resource:write`。
- 内容工作台增加栏目/系列面板，按栏目组织系列，展示计划集数与 zh-CN/en-US 覆盖。草稿卡的“加入系列”按栏目组织可选系列槽位，并选择系列、集号和 locale；从 `state.contents` 选择 draft ID 与标题，提交后只将关联结果显示在面板，不回写审批/发布字段。生成弹窗把自由文本栏目改为目录下拉；新建/编辑栏目通过管理面板完成。
- 新增服务单元、API 集成、IAM 权限和 Playwright UI 测试。覆盖租户/版本/idempotency、名称与集位冲突、归档边界、严格字段、双语集号配对、内容正文未落库、生成栏目不可绕过、旧草稿保留、草稿/审批/发布状态不变及 390px 无溢出。

## Given–When–Then

1. 租户有栏目目录 → 内容工作台打开新建草稿 → 仅可选择 active 栏目；目录为空/服务不可用 → 点击生成 → 提示先建栏目，不发送模型生成请求。
2. 同租户栏目下创建 planned 系列和 8 集计划 → 查看系列 → 每集显示 zh-CN/en-US 两个 locale 槽位，未关联槽位明确为空。
3. 把同一集的中文与英文稿分别关联 → 查看覆盖 → 两个 locale 对应不同 draft ID 且集号相同；不会据此宣称翻译完成或内容正确。
4. 同一 locale 草稿已占用或集号/locale 已被关联 → 创建另一关联 → 服务返回明确冲突；客户端需显式替换并提供最新 expected revision；不同组织不可读取或变更该关系。
5. 归档栏目或系列 → 查看旧目录与关系 → 历史栏目、系列和草稿引用仍可查看，不能继续向其增加活动关系；不改审批/发布状态。
6. 请求包含正文、tenant/actor、批准状态、发布状态或未知字段 → 写 API → 严格拒绝；合法关联仅存 draft ID 与限长标题快照，不存正文。
7. 390px 工作台查看栏目、系列、集数和双语槽位 → 页面与面板无横向溢出，且无模型、翻译、外站、客服或发布请求。

## 验证

- 单元：输入白名单/边界、tenant 隔离、revision 冲突、幂等重放/冲突、同名/集位冲突、栏目/系列软归档、locale 覆盖、正文不落库。
- API/IAM：角色读写边界、跨 tenant、缺少 identity context、伪造身份/审批/发布字段、并发 expected revision、目录/schema 响应有效。
- 浏览器：目录加载与空态、栏目/系列创建编辑归档、双语集号、稿件关联及冲突提示、生成栏目强制选择、旧草稿字段保留、审批/发布状态不变、390px 无横向溢出且不访问外部平台。
- 运行 `node --check`、`py_compile`、任务卡精度与 registry 引用检查、C10 单元/API/UI 回归及必要的相邻 C03/C08/C09 内容工作台回归；仅用合成 SQLite 和本地 Playwright，不调用真实模型或平台。

## 实施与验收结果

已新增租户范围的栏目、内容系列和 locale 集稿关联 API 与工作台面板。C03 来源主题系列和 C04 选题排期保持独立。每个系列可规划 1–100 集和中文/英文目标稿位；内容卡可把已有草稿关联到具体集号和语言，覆盖已有关系需确认并携带最新 revision。栏目/系列支持修订、软归档、幂等和并发冲突保护，集稿与命令审计记录采用数据库追加保护。生成弹窗现从受控栏目目录选项加载；无可用栏目或目录不可用时阻止新生成，恢复旧生成任务保留历史栏目参数。服务端只保存 draft ID 与标题快照，不存正文、不改审批或发布状态。

C10 单元、IAM、API 与 UI 回归 **56 passed, 1 warning**；相邻 C03/C08/C09 浏览器回归 **3 passed**。Node 语法、Python 编译、schema、任务卡精度、registry 引用和 `git diff --check` 通过。桌面与 390px 截图已检查，无横向溢出。警告为既有 Starlette/AnyIO 弃用提示。draft ID/title/locale 关联是工作台编辑指针，服务端尚未读取 CanonicalContent 证明 draft 存在或确认实际文本语言；标题快照可能随草稿改写而过期。详见 `docs/evidence/browser-c10.md`。

## allowed_paths

`modules/content_studio/series.py`、`modules/content_studio/__init__.py`、`apps/api/main.py`、`modules/iam/domain/console_permissions.py`、`packages/contracts/jsonschema/content-editorial-series.schema.json`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/studio-series.css`、`apps/web-console/src/assets/studio-series.js`、`tests/unit/content_studio/test_series.py`、`tests/unit/iam/test_console_permissions.py`、`tests/integration/test_studio_series.py`、`tests/integration/test_studio_series_ui.py`、`docs/tasks/BROWSER-C10.md`、`docs/evidence/browser-c10.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。
