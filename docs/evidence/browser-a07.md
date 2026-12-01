# BROWSER-A07 验收记录

日期：2026-11-02。保留现有浏览器发布方式；没有修改平台 API 发布、账号运营策略或执行真实平台动作。

## 实现与边界

- YouTube 保留 PRIVATE、UNLISTED、PUBLIC 与 made_for_kids 输入，严格校验对象、键集合、枚举和布尔类型；不把列表、字符串布尔、未知字段等输入默默改成默认值。
- 通用平台与小红书在创建浏览器任务前检查可见范围参数；API 使用保存的目标变体，拒绝发布请求顶层或 content 中的临时选项覆盖。小红书在复制变体字段前检查，避免先丢掉用户选项再发布。
- 其余五个平台现有浏览器适配尚未实现可见范围选择/回读；保持原官方页面设置和既有自动发布行为。若请求指定范围则明确拒绝。正常任务记录 requested=PLATFORM_DEFAULT、observed=null、verified=false，不伪装为公开或私密。
- YouTube 准备过程中检查唯一控件、可操作状态、受众和范围回读；aria-checked=false 优先于残留 checked 属性，多个选中值或重复控件均拒绝。
- 自动提交前重新回读范围、检查版权警告和唯一最终按钮，并直接使用核对返回的按钮。选项改变或按钮不唯一时不点击；真正点击前继续落盘 submitting_publish，点击异常仍按原未知结果保护处理。
- visibility_check 的 scope 固定为 composer_only。它是编辑器检查记录，不能用于确认发布后真实可见范围。最终回读失败会撤销先前的 verified 标记。
- 视频编辑保留保存选项后撤销审批的流程；浏览器发布预览显示目标范围或“沿用官方页面设置、尚未核实”。已有发布记录不受编辑测试影响。

## 测试

```text
python -m pytest tests/unit/platform_adapter/test_browser_visibility.py tests/unit/platform_adapter/test_browser_operator.py tests/unit/platform_adapter/test_browser_reservations.py tests/integration/test_youtube_browser_wizard.py tests/integration/test_platform_browser_api.py tests/integration/test_browser_job_binding.py tests/integration/test_browser_visibility_controls.py tests/integration/test_console_startup.py tests/integration/test_xhs_launch_status.py tests/integration/test_xhs_inbox_navigation.py tests/integration/test_xhs_browser_preparation.py tests/unit/test_browser_capabilities.py tests/integration/test_browser_capabilities_api.py -q --junitxml=.local/quality-pilot/browser-a07/tests.xml
```

最终结果：156 passed，134.14 秒；仅有既有 Starlette/anyio 弃用警告。最初 55 项专项通过；扩展回归曾发现旧远程视频测试缺少新校验需要的 YouTube 选项，给该视频测试补齐合法选项并改用临时根目录后，原“拒绝 URL 视频”断言仍通过。没有放宽可见范围校验。

随后发布预览增加范围说明：8 项网页测试通过（3.54 秒，`ui.xml`）；最后对非法数组类型的预览提示补充断言，专项 1 passed（1.28 秒）。

关键验证包括：

- 三种范围和两类儿童受众选择进入本地 Studio HTML；从准备到回读不点击发布。
- 页面选择改变、多个选中值、重复最终按钮、禁用按钮、版权警告、标题不一致均停止。
- 实际 runner 分支使用最终核对返回的唯一按钮；不匹配时零点击，匹配时点击前已有持久化提交标记。
- 非法输入不启动进程、不创建新任务；通用及小红书 HTTP 入口不能覆盖或丢弃范围选项。
- 执行真实网页保存处理函数：修改 PRIVATE→PUBLIC 撤销审批、回到 review、保留已有平台发布记录；非法/不完整选项不保存。
- 契约不接受 PLATFORM_DEFAULT verified=true，也不接受 requested 与 observed 不一致却声称 verified=true。

Python 编译、Node 语法、任务卡严格检查、前端构建及 git diff --check 通过。构建输出 `.local/browser-a07-build`。计划和引用检查通过；OpenAPI 保留既有目录差异（缺少 37、反向缺少 11）及历史 planned 迁移警告。

## UI 检查

隔离内存 HTML 加载真实控件脚本与既有内联样式，检查 label 能关联两项选择框、PRIVATE/false 正确回填、TikTok 显示默认未核实说明，以及 390 像素视口无页面横向溢出。无后台或平台连接。截图位于 `.local/quality-pilot/browser-a07/controls-desktop.png`、`controls-mobile.png`。

## 兼容、未验证项与回滚

新增 `browser-visibility-check.schema.json` 和任务 JSON 的 visibility_check 字段；沿用 youtube_options，无数据库迁移。旧的 YouTube 草稿缺少明确选项时需补填，非法额外选项需修正。其他平台未指定范围的任务继续按原路径执行。

本轮没有取得真实平台 DOM、账号权限或发布后可见范围证据。其他五个平台仍无可见范围设置/回读适配；能力清单如实标记此限制，未将其改称支持。平台控件发生变化时会停止待人工检查，而不是推断已设置。

回退前停止待处理任务，保留全部回执及未知提交记录；旧 runner 不得自动重放未知投递。其他平台未来新增范围适配时，应独立完成页面证据与最终回读验收。

## 源码指纹

- `adapters/platform_browser/visibility.py`：`ab74bd38eef1d82279e0e878cde909c8f0e2f7d5f1c31fd96e8b6cddf1abb64f`
- `adapters/platform_browser/youtube.py`：`511404fa3ac0abe821ae5df26a860f2686dbaed753e5b029f5dc747422fb317a`
- `adapters/platform_browser/operator.py`：`7652ed42b3f5737055a1ca59d67c563664eaad9c351a467949eb14615c96b16e`
- `adapters/xiaohongshu/operator.py`：`72b52cd6a52d9dda050c54c09cb17cf2acfe8bc35374d04db81c87665509a3aa`
- `scripts/open-platform-session.py`：`dab8d73a58fd5ac6f300f676fafa16a5d5da8214074272dcc5852352aa2258b5`
- `scripts/open-xhs-session.py`：`74683d16e7891ae67683968acae0e0a8451776d232632f7cbf522a7ae8b71f6c`
- `apps/api/main.py`：`d5da559df99ada8cb42db6df472fa0859abec5bec472312d62b9917c12875fa7`
- `apps/web-console/src/assets/youtube-publish-controls.js`：`91f63d4b00f89db72c28c867d14d7ced3a9aa3eff8210c1c1386c75044931ca2`
- `apps/web-console/src/index.html`：`817af74d177ee9fde69a386748d9907ae723aaa6ff36ede8584cc3a26d5a63c9`
- `packages/contracts/jsonschema/browser-visibility-check.schema.json`：`b3c11b21609238ccf9042ddca28c1353f075b575907f13b8018ec86d6ba94dff`
- `tests/unit/platform_adapter/test_browser_visibility.py`：`93ee68ce4800571596bd8149200c3b01c83c6bfec474607f8a41884798fb6256`
- `tests/unit/platform_adapter/test_browser_operator.py`：`ad4a5e3c4af25e2e6217e01bd729eb26ba35bc3bad6f4d9c24e265ea6e22dd9c`
- `tests/integration/test_youtube_browser_wizard.py`：`0e71927b71705a4adda00ebe56cc45705c53317fb170ddcfa6e531b1defdc457`
- `tests/integration/test_platform_browser_api.py`：`bd4a4a43002f6756da850a2d4d76b86b2d0c6ae33ae0cc00acbec63455fbc10e`
- `tests/integration/test_browser_job_binding.py`：`9f187297f3e0a9833a7344b0bcdf3b0b38f92ce9944ec7d28d24115693bf95a9`
- `tests/integration/test_browser_visibility_controls.py`：`918fb1fe9f755cd250a15c685f336405748844157cb03067e63e61d79c7b0303`
