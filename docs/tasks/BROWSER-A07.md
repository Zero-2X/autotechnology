# BROWSER-A07 — 浏览器发布可见范围检查

状态：done（现有能力范围内的本地实现与隔离验证）。Owner：team/operations。依赖：BROWSER-A05、BROWSER-A06。

## 实现规格

按当前浏览器实现支持的选项处理：YouTube 的 PRIVATE/UNLISTED/PUBLIC 与 made_for_kids 严格校验、页面选中状态回读、提交前再次核对。当前其余五个平台没有可见范围选择适配，保留既有官方页面默认值，不改变原发布方式；若要求指定范围则明确拒绝，不丢弃参数后继续发布。记录 PLATFORM_DEFAULT、observed=null、verified=false，不能把既有自动发布退化成默认全人工，也不能把未知范围当成公开。

YouTube 控件不唯一、可见范围改变、平台警告或最终按钮不明确时停在提交前；aria-checked=false 时不能把残留 checked 属性当作选中。使用最终核对返回的唯一按钮提交，避免核对一个控件却点击另一个。编辑保存继续撤销审批。非法选项在创建新浏览器任务前拒绝；浏览器接口不允许临时覆盖草稿中的选项。小红书任务和通用任务保留同一可见范围元数据。

allowed_paths：adapters/platform_browser/visibility.py、adapters/platform_browser/youtube.py、adapters/platform_browser/operator.py、adapters/xiaohongshu/operator.py、scripts/open-platform-session.py、scripts/open-xhs-session.py、apps/api/main.py、apps/web-console/src/assets/youtube-publish-controls.js、apps/web-console/src/index.html、docs/platform-capabilities.json、packages/contracts/jsonschema/browser-visibility-check.schema.json、tests/unit/platform_adapter/test_browser_visibility.py、tests/unit/platform_adapter/test_browser_operator.py、tests/integration/test_youtube_browser_wizard.py、tests/integration/test_platform_browser_api.py、tests/integration/test_browser_job_binding.py、tests/integration/test_browser_visibility_controls.py、docs/tasks/BROWSER-A07.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/evidence/browser-a07.md、docs/repo-inventory.md。

契约：新增 browser-visibility-check.schema.json，仅表示发布编辑器的检查结果，不表示发布后的真实可见性。保留 youtube_options 字段；不改数据库，无迁移。不变更平台 API 适配器、账号策略或真实平台设置。

## Given–When–Then

1. 三种合法 YouTube 可见范围 → 准备并回读 → 与草稿一致且未点击发布。
2. 非法类型/未知字段/其他平台指定范围 → 创建浏览器任务 → 可读错误，不启动进程。
3. 已准备后选项变化、重复选中或控件不唯一 → 最后核对 → 不提交。
4. PRIVATE 选项带 aria-checked=false、checked 属性残留 → 回读 → 不误报已选中。
5. 编辑可见范围后保存 → 内容更新 → 审批失效、旧发布记录保留；请求不能绕过已保存草稿覆盖范围。
6. 其他平台使用既有页面默认 → 发布路径 → 明确未核实，不伪造观测范围或公开状态；页面异常沿用未知结果保护。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A07 --strict
python -m pytest tests/unit/platform_adapter/test_browser_visibility.py tests/integration/test_youtube_browser_wizard.py tests/integration/test_platform_browser_api.py tests/integration/test_browser_job_binding.py tests/integration/test_browser_visibility_controls.py -q
node --check apps/web-console/src/assets/youtube-publish-controls.js

验证仅使用临时文件、假进程和本地拦截的 HTML；不得用这些结果宣称真实平台当前 DOM 或发布后可见范围已验收。

执行结果：156 项相关测试通过；补充浏览器预览说明后 8 项网页测试通过，最终非法类型提示专项 1 项通过。证据见 `docs/evidence/browser-a07.md`。

## 回滚

保留任务和回执元数据；撤回新增检查前停止未完成任务，避免旧 runner 忽略可见范围。旧版本不认识的新状态说明可忽略，但未知投递不得重放。无数据迁移。
