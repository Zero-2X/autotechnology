# BROWSER-A01 验收记录

日期：2026-11-02。任务：浏览器平台能力与证据清单。

## 本地验证

以下命令退出码 0：65 passed，1 个现有 Starlette/anyio 弃用警告，68.05 秒。

```text
python -m pytest tests/unit/test_browser_capabilities.py tests/integration/test_browser_capabilities_api.py tests/integration/test_platform_browser_api.py tests/integration/test_youtube_browser_wizard.py tests/unit/test_douyin_comments.py tests/integration/test_douyin_reply_binding.py tests/integration/test_xhs_inbox_operator.py tests/integration/test_xhs_browser_preparation.py tests/integration/test_xhs_launch_status.py tests/integration/test_operations_policy_api.py tests/integration/test_console_startup.py -q --junitxml=.local/quality-pilot/browser-a01/tests.xml
```

原始 JUnit 输出：`.local/quality-pilot/browser-a01/tests.xml`（本机生成，未将其当成真实平台证据）。

范围：能力契约、缺失证据降级、引用目录限制、无副作用读取、503 失败、既有浏览器任务的假适配器测试、YouTube 假页面向导、小红书假页面准备/读取/回复、抖音本地评论绑定和去重、运营规则与脚本启动。**不验证真实平台 DOM、登录有效性或账号当前可发布状态。**

平台级“本地验证记录”只附到有对应测试覆盖的功能；共享任务路由测试不会自动提升所有平台的浏览器实现验收状态。

附加检查：任务卡严格检查通过；JSON Schema 离线完整性检查 0 错误；新增脚本 `node --check` 通过；网页构建通过。

补入本地验证记录后，能力清单单元与接口测试再次执行：12 passed，8.04 秒。`git diff --check` 通过，仅出现 Git 行尾转换提示。

Ruff 未安装，未执行 Ruff 检查，不声明已通过。历史 OpenAPI 目录检查有 37 项 catalog 未进入 OpenAPI、11 项 OpenAPI 未进入 catalog 的警告，本轮未改写这些历史记录。

## 页面验收

使用隔离只读预览 `127.0.0.1:8789`，加载真实样式和新增脚本、读取真实能力清单；不加载真实账号数据，不启动后台调度，不接受写请求。

已通过浏览器实际操作确认：面板展开、六个平台展示、按抖音筛选、历史发布依据展开、刷新记录。截图检查表格对齐、信息层级和证据展开区域。此次为新增面板隔离验收，不冒充完整应用或真实平台验收。

## 历史真实平台证据

保留 `docs/douyin-comment-automation.md` 中 2026-10-14 单条 Jev 发布和两条评论回复回查的记录，仅标注“历史记录 · 未重验”。不提升为本轮真实验证。

## 交付边界

只新增读取清单和前端展示；发布/回复适配器、运营规则、真实账号和内容均未改动。A02/A03 跳过，其他任务仍未完成。回滚见任务卡。

## 验收源码指纹

- `modules/operations/capabilities.py`：`0d12c7c345752f3ddf685cc3878f945a9e267e545375fed23a3ab44b3098f6f4`
- `apps/web-console/src/assets/platform-capabilities.js`：`0e305a7ecd07ed7cff29ec82d870a19f95a25288e88c8211de97bd25c9779309`
- `apps/web-console/src/assets/platform-capabilities.css`：`74bf7e78c73d0b6cf34ed604414b5c7b2f1cb56b0ecfc06312649b0ea9ce3e4d`
- `docs/platform-capabilities.json`：`2f39963b88e62e054a9d98690ee1d0ad9d8520e35c0e897694616a89caf89e45`
- `tests/unit/test_browser_capabilities.py`：`9f9548a745ef6c14d7e6e8d31c1bb80eaa7223de1e902cb8ed6a5b1159eecc06`
- `tests/integration/test_browser_capabilities_api.py`：`a28a4b512695dbbd1182d0102439066f7be0dd6f53f862e94a6b8f28aa88aa08`
