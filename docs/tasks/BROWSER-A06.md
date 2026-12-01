# BROWSER-A06 — 现有平台操作能力与限制

状态：done（本地实现与隔离验证）。Owner：team/operations。依赖：BROWSER-A01、BROWSER-A05。

## 实现规格

扩展已有只读能力清单，显示六个平台当前浏览器实现支持的内容类型、限制、人工替代方式，以及全局运营策略与本机功能开关造成的操作限制。每次读取重新取得当前策略，不缓存可操作结论；展示不授予操作权限、不执行平台探测、不输出账号详情。复用现有策略读取器，但不读取控制台账号资料或浏览器会话文件。

发布区分仅准备后人工确认、当前策略阻止、仍需账号检查。全局允许不得称为可直接发布；紧急停止、人工平台限制、自动回复开关和小红书独立回复开关应正确呈现。未实现能力及缺失代码优先显示未实现/缺失，不受开关提升。保留原发布和客服路径，A02/A03 不实施。

allowed_paths：modules/operations/capabilities.py、apps/api/main.py、docs/platform-capabilities.json、packages/contracts/jsonschema/browser-capability-report.schema.json、apps/web-console/src/assets/platform-capabilities.js、apps/web-console/src/assets/platform-capabilities.css、tests/unit/test_browser_capabilities.py、tests/integration/test_browser_capabilities_api.py、tests/integration/test_browser_capability_panel.py、docs/tasks/BROWSER-A06.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/evidence/browser-a06.md、docs/repo-inventory.md。

契约：browser-capability-report.schema.json 新增可选 operation、formats、limitations、manual_fallback 字段，兼容旧字段。只读投影，无迁移、Outbox 或业务写入。不得返回账号名、负责人、紧急停止自由文本或凭据；策略损坏返回脱敏错误，不展示允许。

## Given–When–Then

1. 完整实现且开关打开 → 读取 → 仍需账号、素材和审批检查，不宣称当前平台可用。
2. 紧急停止/人工平台 → 读取 → 相关发布回复显示阻止，登录仍可由操作者完成。
3. 通用开发直发关闭/小红书回复开关关闭 → 读取 → 展示对应限制及人工路径。
4. 修改策略 → 再次读取 → 立即反映变化，不写策略和账号数据。
5. 缺失/未实现能力 → 任意开关 → 不提升实现状态；私有策略字段不输出。
6. 策略损坏/网络失败 → API/页面 → 脱敏失败、清除旧操作结论，允许重新读取。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A06 --strict
python -m pytest tests/unit/test_browser_capabilities.py tests/integration/test_browser_capabilities_api.py tests/integration/test_browser_capability_panel.py tests/integration/test_console_startup.py -q
node --check apps/web-console/src/assets/platform-capabilities.js

用临时策略、假 DOM 与本地只读接口验证，不操作真实账号。内容类型说明来自已检查的适配器，不作为平台最新产品规格。

验证结果：49 项相关测试通过；最终展示调整后 19 项专项测试再次通过。桌面 1440 与窄屏 390 的隔离组件预览通过，窄屏表格在自身容器内横向滚动。证据见 `docs/evidence/browser-a06.md`。

## 回滚

撤回新增报告字段及展示即可；保留 A01 清单和证据。不涉及账号、任务回执、运营规则或发布行为迁移。
