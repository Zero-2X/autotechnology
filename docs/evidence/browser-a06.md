# BROWSER-A06 验收记录

日期：2026-11-02。现有浏览器操作能力与限制；无平台 API 发布改造，无真实平台登录、发布、扫描或回复。

## 改动及依据

- 现有能力接口读取最新全局运营规则和两个本机开关（开发直发、小红书独立回复），不缓存允许结论、不修改规则。
- 发布区分准备后人工确认、全局规则阻止和仍需账号/任务检查。开发直发不覆盖紧急停止、人工平台限制；小红书的自动提交与通用平台的开发直发限制分别按现有代码呈现。
- 抖音评论任务的扫描与回复共享回复规则；小红书只读消息扫描和发送分开呈现，不把发送限制误称为扫描开关。具体账号、作品选择、审批、剩余限额、时段仍由原操作入口检查。
- 未实现或缺失文件的能力不能被开关提升。所有操作投影都明确 account_evaluated=false、grants_permission=false。
- 六个平台增加当前代码支持的内容格式、限制及人工替代方式。依据为 `adapters/platform_browser/operator.py`、`scripts/open-platform-session.py`、`adapters/xiaohongshu/operator.py`、`scripts/open-xhs-session.py`、`adapters/douyin/comment_jobs.py` 及现有运营策略。
- 特别记录现有附件处理：通用图文最多传入四张，`_upload_many` 遇到仅接受单图的控件时回退首张；该能力说明不等于本轮修复了附件回退行为。视频平台使用本地视频；小红书当前为单张图文路径。说明描述本项目实现，不声称是平台当前产品规格或授权。
- 设置面板显示限制、内容格式和人工路径，明确为本次读取快照。刷新失败清除旧结论。HTML 内容转义，旧响应没有新增字段时显示未读取限制。

## 测试

```text
python -m pytest tests/unit/test_browser_capabilities.py tests/integration/test_browser_capabilities_api.py tests/integration/test_browser_capability_panel.py tests/integration/test_console_startup.py tests/unit/operations/test_policy.py tests/integration/test_operations_policy_api.py tests/integration/test_platform_browser_api.py -q --junitxml=.local/quality-pilot/browser-a06/tests.xml
```

49 passed，29.53 秒。调整未实现能力的说明后，能力单元、接口及面板执行测试再次通过：19 passed，13.68 秒，JUnit 为 `.local/quality-pilot/browser-a06/final-focused.xml`。仅有既有 Starlette/anyio 弃用警告。

用临时策略验证实时刷新、紧急停止、人工平台、功能开关、缺失文件、未实现操作、策略损坏脱敏错误及不泄露账号/负责人/停机原因。假 DOM 运行实际脚本验证平台筛选、转义、失败清除和恢复。原发布与策略回归通过，没有平台副作用。

`node --check`、Python 编译、任务卡严格检查通过。前端构建输出 `.local/browser-a06-build`；`git diff --check` 通过。

## 组件预览

Playwright 在隔离的内存 HTML 中加载实际能力脚本、组件样式与既有内联样式，fetch 使用合成策略报告；没有连接真实后台或平台。检查 1440×1050 与 390×844 视口。已查看截图，内容和操作限制可读；窄屏表格在容器内横向滚动，页面本身无横向溢出。

- `.local/quality-pilot/browser-a06/panel-desktop.png`
- `.local/quality-pilot/browser-a06/panel-mobile.png`

这是组件预览，完整控制台视觉重构与回归基线仍属于后续 U 系列任务。

## 兼容与限制

报告契约新增可选 operation、formats、limitations、manual_fallback，保留原字段；无数据库迁移和业务写入。策略读取失败返回脱敏 503，不降级为允许；不读取控制台账号详情或会话文件，只通过已有策略读取器取得配置并投影全局字段。

快照不能证明当前账号登录有效、平台允许自动化、内容已审批或实际投递成功。账号停用/额度/时段等未做账号级评估，原执行检查全部保留。本轮未启用任何暂停平台，也未引入 A02/A03。

回滚只需撤回新增报告字段及面板展示，不修改账号、草稿、发布记录和运营策略。

## 源码指纹

- `modules/operations/capabilities.py`：`19c5ab00e227f80bb664bfd8e98dfe7dd178050e14e3c571cbdfd7f2629e8b18`
- `apps/api/main.py`：`1c4fadaad996c3c1f7cfd5008cb91017a13271a94547adfbf290ef1947435ce4`
- `docs/platform-capabilities.json`：`897e25bae59c351b9a09c2bd7e1f0a556cede8220edb4c398053389ef0cd0fa1`
- `packages/contracts/jsonschema/browser-capability-report.schema.json`：`9688ff5203f321685aad9b94f9f76f2c44687eaf16f7d0eb3fe24b4b29b2d474`
- `apps/web-console/src/assets/platform-capabilities.js`：`a4e56d7b12b4c6ac8fabf06e0aad72ab02919c3f16917aef86d5e7414dffc318`
- `apps/web-console/src/assets/platform-capabilities.css`：`31019ae934a9982be1e1c0215e8702ffef886ff0aa24e0726d2c1dfc2759bdec`
- `tests/unit/test_browser_capabilities.py`：`d17d0b08b0e71eda01d8735e53be72f6a9db3378a53dd6d869e29cd3c5f168e8`
- `tests/integration/test_browser_capabilities_api.py`：`e738d9c9844837814e2cf1893138b245c5f601e12e0bda23303eb2d2186915d9`
- `tests/integration/test_browser_capability_panel.py`：`bba6bf1c98988e3075749eb7da6ac13e5e0697ea65a3072ad687da5d0cfc115a`
