# BROWSER-U05 审计与实现记录：独立内容编辑页

状态：done。开工审计只读检查本地工作区与现有保存路径，未触发平台操作。

## 实施前审计

- 卡片/预览入口使用现有编辑弹窗，表单支持栏目、单一稿和平台变体标题/正文/话题。
- `openEditor` 拒绝编辑 `submitted`/`published`；保存处理器验证必填字段、重建 X Thread、修改后撤销审批、将 `ready` 回退 `review` 并标记贡献记录旧版。
- 保存沿用现有 `save()` 与 `/internal/console/state` 状态同步；C11 修订查看器读取本地草稿修订接口。独立页应重用现有保存路径。
- 目前没有单独编辑页、脏状态提醒或统一返回入口。

## 实现记录

- 新增 `content-editor-page.js` 独立工作区；卡片和预览“编辑文案”入口进入页面，展示状态、账号/平台和保存规则。
- 页面复用旧 `openEditor` 生成的多平台表单，并把保存提交给现有 `#confirmModal` 处理器；没有复制状态变更逻辑。保存仍走 `save()` 与当前草稿修订链。
- 内容卡片编辑按钮直接指向新页面；`workspace-design.js` 也为兼容渲染卡片转换原编辑入口。账号编辑路径保持不变。
- 增加字段标签关联、标题焦点、窄屏单列布局、未保存状态提示；返回、应用内导航、浏览器历史离开和关闭页面均有脏状态保护。
- 保存规则、`submitted`/`published` 禁止编辑、审批失效、`ready` 回退、X Thread 更新和贡献记录旧版标记仍由现有逻辑执行；新页面不提供发布或审批动作。

## 静态验证（首次实现阶段）

- `node --check apps/web-console/src/assets/content-editor-page.js` 与 `workspace-design.js`：通过。
- `index.html` 的 20 段内联脚本逐段解析：通过；registry JSON 含 61 项且声明计数一致。
- `python scripts/check_task_card_precision.py --task BROWSER-U05 --registry docs/task-registry-browser.yaml --strict`：`scoped=1 precise=1 gaps=0`。
- 相关代码 `git diff --check` 与新增/更新 JS、任务卡、证据及清单 whitespace：通过。
- 未添加或运行测试；未访问或操作真实平台账号。

## 首次实现时的待验收项（本轮已完成）

卡片/预览入口、保存校验和状态转换、离开确认、焦点恢复、桌面/窄屏实际页面行为尚未进行隔离验收，因此任务状态保持 `in_progress`。

## 本轮完整验收

预览/卡片编辑、单稿/多平台原子校验、审批/Thread/贡献失效、离开和历史/程序导航守卫、窄屏验收通过。专项9项、邻接35项及最终导航/视觉比较器7项，去重47个不同用例最终通过；既有24个视觉场景默认比较通过，未更新基线。逐项证据与本轮修复见 `docs/evidence/browser-u03-u06-acceptance.md`。本任务标为 done，不改变现有浏览器发布链或真实平台策略。
