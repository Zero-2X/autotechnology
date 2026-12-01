# BROWSER-U05 — 独立内容编辑页

状态：done（预览/卡片编辑、单稿/多平台原子校验、审批/Thread/贡献失效、离开和历史/程序导航守卫、窄屏验收通过）。依赖：U01 设计变量、U02 内容状态导航、U04 内容库入口。范围只改变编辑呈现与离开保护，不改变发布方式。

## 实施前审计

- 内容卡片和预览均以模态弹窗打开编辑表单；多平台变体、栏目、标题、正文和话题字段已可编辑。
- 现有保存处理器负责非空校验、X Thread 重建、贡献记录过期标记、撤销旧审批、`ready` 回退 `review`，并经当前状态保存/修订链持久化。
- 已提交/已发布内容会被禁止修改；内容编辑没有独立页面、明确的返回路径或未保存更改提醒。
- 新页面应复用现有表单生成与保存处理器，避免复制状态转换规则；不引入平台写入或发布 API。

## 实现规格

1. 从内容库的编辑入口或预览页的“编辑文案”进入独立内容编辑工作区；保留全局导航和内容库当前筛选/排序状态。
2. 页面显示内容标题、当前状态、目标账号/平台和保存说明；表单继续编辑栏目及每个平台变体的标题、正文、话题。
3. 保存复用原有校验与状态转换：内容变更清除旧审批，原 `ready` 回到 `review`，X 文本按既有规则更新 Thread；贡献记录仍标记为旧版本。
4. 页面不提供发布、审批或账号连接操作。已提交或已发布记录保持只读。
5. 追踪表单脏状态；返回、应用内导航或关闭页面时，对未保存更改请求确认。无修改时可直接返回；保存校验失败时留在编辑页。
6. 为新增导航和表单入口提供可访问名称、焦点落点、状态提示和窄屏布局。

## Given–When–Then

1. 给定可编辑的多平台内容 → 从内容卡或预览点击编辑 → 打开独立工作区并展示全部原有字段。
2. 给定已有字段修改 → 保存 → 继续由旧保存处理器校验并应用审批失效、`ready` 回退和 X Thread 更新规则；内容库刷新并保留筛选条件。
3. 给定必填字段为空 → 保存 → 显示既有校验提示并留在编辑页，数据不被部分覆盖。
4. 给定已批准 Claim 关联的内容 → 修改并保存 → 对应贡献记录仍按原规则标记为旧版本。
5. 给定未保存编辑 → 返回或切换应用页面 → 选择取消时留在编辑页；确认离开时丢弃未保存表单；保存成功后返回不再提示。
6. 给定状态为 `submitted` 或 `published` 的内容 → 请求编辑 → 保持禁止编辑的现有规则。

## allowed_paths

`apps/web-console/src/index.html`、`apps/web-console/src/assets/workspace-design.js`、`apps/web-console/src/assets/workspace-design.css`、`apps/web-console/src/assets/content-editor-page.js`、`docs/tasks/BROWSER-U05.md`、`docs/evidence/browser-u05-audit.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。

补充验收路径：`docs/evidence/browser-u03-u06-acceptance.md`、`tests/integration/test_workspace_ui_acceptance.py`、`tests/integration/test_workspace_navigation_ui.py`。

历史离开保护更正路径：`apps/web-console/src/assets/workspace-navigation.js`。导航提交前显式询问编辑页，替代依赖 hashchange 注册先后的事后拦截；取消时保持当前页面和 URL，允许时再离开。

## 验证

- 静态检查：新编辑器 JS 语法、20 段以上内联脚本解析、任务卡 precision、registry JSON 与相关 diff/文档 whitespace。
- 页面验收清单：卡片/预览入口、字段回填、保存校验、审批及贡献记录失效规则、未保存离开保护、桌面/窄屏布局。
- 本轮按用户“整体检查 bug 后继续”的要求运行合成服务专项回归，不访问或操作真实平台账号。

## 验收边界

本项仅迁移内容编辑 UI 并保护离开行为。发布仍按现有本机浏览器/人工流程；不增加平台 API 发布、自动审批、账号连接或内容自动投递。
