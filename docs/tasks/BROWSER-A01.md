# BROWSER-A01 — 浏览器平台能力与证据清单

状态：done。Owner：team/operations。依赖：现有浏览器运营路径。
验收证据：docs/evidence/browser-a01.md（2026-11-02，65 项回归通过；补入证据后 12 项增量测试再次通过）。

## 实现规格

在设置页增加只读能力清单，覆盖抖音、小红书、YouTube、TikTok、X、LinkedIn 的登录、发布、评论读取、评论回复、私信回复。每项显示代码引用、测试引用、本地验证记录、历史平台验证记录与日期。不存在的引用不得算作已实现或已验证。报告不代表当前账号可用，也不改变发布路径。

allowed_paths：
- modules/operations/capabilities.py
- docs/platform-capabilities.json
- docs/browser-development-plan.md
- docs/task-registry-browser.yaml
- docs/tasks/BROWSER-A01.md
- docs/adr/ADR-003-browser-first-incremental-development.md
- docs/evidence/browser-a01.md
- docs/repo-inventory.md
- apps/api/main.py
- apps/web-console/src/index.html
- apps/web-console/src/assets/platform-capabilities.js
- apps/web-console/src/assets/platform-capabilities.css
- packages/contracts/jsonschema/browser-capability-report.schema.json
- tests/unit/test_browser_capabilities.py
- tests/integration/test_browser_capabilities_api.py
- scripts/check_task_card_precision.py

禁止：真实账号数据、凭据、平台发布适配行为及运营规则变更。
契约：packages/contracts/jsonschema/browser-capability-report.schema.json。
迁移：不适用，只读仓库投影，无业务写入或新存储。

## Given–When–Then

1. 合法：完整目录 → 读取 → 分别报告代码、测试及两种验证记录。
2. 缺失：引用文件不存在 → 读取 → 标记缺失，不提升完成状态。
3. 非法：引用逃逸仓库或指向私有目录 → 读取 → 拒绝报告，不读取目标内容。
4. 幂等：重复 GET → 读取 → 业务文件不变，不触发浏览器/平台动作。
5. 权限/隔离：无账号资料的公开能力投影 → 读取 → 不包含账号、Cookie 或 Token；遵循现有本地 internal 只读接口边界。
6. 外部失败：没有网络/账号/模型 → 读取 → 仍可返回本地证据；无本地清单则明确失败，不显示空白成功。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A01 --strict
python -m pytest tests/unit/test_browser_capabilities.py tests/integration/test_browser_capabilities_api.py -q
node --check apps/web-console/src/assets/platform-capabilities.js
node apps/web-console/scripts/build.mjs --out-dir ../../.local/browser-a01-build

相关浏览器与运营规则测试需独立执行；测试存在不能等同测试通过。真实账号当前状态不在验收范围内。

## 回滚

移除新增脚本/样式引用、只读路由及其 import，即隐藏该投影；无数据迁移，无账号或已发布记录改动。保留任务和证据记录。
