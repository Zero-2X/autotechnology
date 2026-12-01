# BROWSER-C10 验收证据

日期：2026-11-03。范围：本地实现、合成 SQLite/API 与隔离浏览器验证；没有调用真实模型、翻译、外部来源、平台发布或客服。

## 实现结果

- 开工审计确认 C03 TopicPool 系列绑定的是跨语言来源候选与来源快照；C04 EditorialCalendar 排的是 TopicOpportunity。C10 新增的栏目目录和成稿系列保留在 Content Studio，不复用或迁移上述实体。
- `EditorialSeriesService` 在 CanonicalContent SQLite 数据库中维护租户范围栏目、系列、目标语言、集号槽位和版本。名称唯一性按组织内 Unicode casefold 处理；栏目/系列软归档；期望版本检查防止并发覆盖；写命令幂等，命令和集稿事件数据库触发器禁止修改/删除。
- 每个系列配置 1–100 集和 `zh-CN`、`en-US` 目标语言；同一集按 locale 并列展示，提供已填槽位、计划槽位和覆盖率。一个草稿 ID 在同租户同 locale 只能占一个活动槽位；覆盖已有关联需要最新 revision；移除保留关系事件。
- 关联请求仅接受草稿 ID、限长标题快照、集号和 locale。服务端不接受正文、组织/操作者身份或审批/发布事实；数据库不保存草稿正文，关联不会改变审批/发布状态。
- 新增租户范围目录和栏目/系列/集稿 API，读取使用 `resource:read`，变更使用 `resource:write`。API 由认证 tenant/actor/trace context 确定组织身份，并要求 `Idempotency-Key`。
- 内容工作台新增栏目/系列面板、目标语言槽位、草稿卡“加入系列”、编辑和归档。新生成表单只显示后台 active 栏目；目录为空或不可用时禁用生成并引导先建栏目。继续已存在生成任务可临时显示其历史栏目值以恢复原任务参数。

## 验证

- C10 单元、IAM、API 和 Playwright UI：**56 passed, 1 warning**。唯一警告为 Starlette/AnyIO `BlockingPortal` 弃用提示。
- 相邻 C03 TopicPool、C08 contribution、C09 experiment 浏览器回归：**3 passed**。
- `node --check apps/web-console/src/assets/studio-series.js`、Python 编译和 C10 schema Draft 2020-12 检查通过。
- 任务卡精度检查：`scoped=1 precise=1 gaps=0`；任务卡引用检查：`checked=157 errors=0`。
- `git diff --check` 没有空白错误；Git 仅对既有工作区文件提示 CRLF 转换警告。
- 390px Playwright 页面检查 `document.documentElement.scrollWidth <= innerWidth`，栏目面板自身也无横向溢出。截图：[移动端](../../.local/quality-pilot/browser-c10/editorial-mobile.png)、[桌面端](../../.local/quality-pilot/browser-c10/editorial-desktop.png)。UI 使用本地 fixture，网络请求只到 fixture/local host。

## 适用边界

- 当前关系是工作台内的编辑指针：UI 从本地状态挑选草稿，API 校验 draft ID 格式和租户范围，但不会查询并证明该 ID 对应的服务端草稿/CanonicalContent，也不会验证标题快照与正文、locale 与实际文本一致。locale 代表操作者选定的目标稿位，不是翻译或语言识别结论。
- 内容标题或正文改动后，已保存的标题快照可能过期；C10 不在每次编辑时自动同步。C11 版本差异/审批失效可在明确纳入服务端稿件身份后继续解决。
- 目标语言完成度只统计槽位是否关联，不代表翻译准确、Claim/来源权利通过、原创性已验证、审批完成或发布成功。

## 证据路径

- 任务规格：`docs/tasks/BROWSER-C10.md`
- 后端：`modules/content_studio/series.py`
- API/IAM：`apps/api/main.py`、`modules/iam/domain/console_permissions.py`
- UI：`apps/web-console/src/assets/studio-series.js`、`apps/web-console/src/assets/studio-series.css`
