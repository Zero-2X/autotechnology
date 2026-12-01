# BROWSER-S01 验收证据：现有浏览器消息能力及接入

状态：done（本机合成账号、模拟 HTTP 路由和隔离 UI）。

## 实施前能力盘点

- 小红书适配器提供可见浏览器的一次性消息页读取和回复准备。扫描器使用通用选择器，稳定消息 ID 来自页面行 `data-id`。仓库没有证据证明这些选择器在当前真实创作者中心页面可用。
- `/internal/xhs/accounts/{account}/capabilities` 将收件箱模式标为 `manual_import`；没有后台持续扫描能力。页面的浏览器入口可以尝试一次扫描，但结果不能被当作已验证的实时消息接入。
- 工作台实际运行的导入入口是跨平台人工导入，可记录账号、评论/私信、风险、原文、可选来源链接和消息 ID；风险初判已默认为 `unknown`。原提交处理器缺少同账号消息 ID 去重。
- 抖音已存在按运营人员选择作品的评论处理：从官方页面观察的评论数据中读取、唯一绑定作者/原文 DOM 行、每个任务最多发送一次并刷新核实。该流程不覆盖私信或通用跨平台 Inbox。
- `SupportInboxService` 仍是独立 Fake/人工输入服务，发送恒为 `SEND_DISABLED`，没有接入本机网页收件箱的持久化服务端路径。知识证据、跨会话上下文、授权分级和人工接管仍属 S02–S05。

## 实施结果

- `apps/web-console/src/assets/xhs-inbox-controls.js` 校验扫描消息正文非空、消息 ID 符合 `[A-Za-z0-9._:-]{1,200}`；按账号 + ID 对已存在会话与当前批次去重，给出导入/重复/跳过计数，不合成平台消息 ID。
- XHS 扫描导入只保存可稳定回查的行。无 ID、格式错误 ID、空正文的行不进入回复列表，UI 提示运营人员从官方页面人工核对/导入。
- 跨平台手动导入按账号 + ID 去重。同账号已存在的消息会打开原会话；另一个账号相同 ID 仍可单独导入。没有 ID 的人工记录保留为人工处理数据。
- 收件箱页面改为明确说明：当前以人工导入和回复草稿为主；小红书只有一次性读取尝试，列表结构/ID 尚未真实验收；不做后台持续扫描。能力 API 和策略文件保持原样。

## 验证

```text
python -m pytest tests/unit/support/test_xhs_inbox_import.py tests/integration/test_xhs_inbox_import_ui.py tests/integration/test_xhs_inbox_operator.py tests/integration/test_xhs_inbox_navigation.py tests/integration/test_local_draft_api.py::test_xhs_capabilities_separate_login_from_publish_and_inbox tests/integration/test_local_draft_api.py::test_xhs_capabilities_reflect_browser_submit_opt_in -q
17 passed, 1 warning
```

- 唯一警告是现有 Starlette/AnyIO `BlockingPortal` 弃用提示。
- `node --check apps/web-console/src/assets/xhs-inbox-controls.js` 通过。
- `python scripts/check_task_card_precision.py --strict --task BROWSER-S01 --registry docs/task-registry-browser.yaml`：`scoped=1 precise=1 gaps=0`。
- `git diff --check` 返回 0；Git 只报告工作区 CRLF 行尾转换提示。
- Playwright 使用合成账号与模拟路由，断言手动风险默认待判定、同账号重复 ID 不增会话、跨账号相同 ID 可独立保存，没有外部网络请求。

## 验收边界

本项没有启动真实小红书/抖音账号窗口，没有读取真实消息或凭证，也没有点击发送、发布或调用平台 API。合成测试不能验证平台页面选择器、ID 稳定性、账号真实性或风控表现。下一步按计划进入 S02 基于已保存的账号知识与可核验证据生成回复草稿；发送仍遵循现有人工/策略边界。
