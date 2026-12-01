# BROWSER-C06 验收证据

日期：2026-11-03。环境：本地 Windows、临时/注入 SQLite、Playwright Chromium、合成术语/翻译文本。

## 结果

- C06 专项：**72 passed, 1 warning in 26.78s**。唯一警告为 Starlette 测试客户端使用 AnyIO `BlockingPortal` 别名的弃用提示。
- Python 编译：`python -m py_compile apps/api/main.py modules/production/terminology.py` 通过。
- 前端语法：`node --check apps/web-console/src/assets/terminology-workbench.js` 通过。
- 任务卡精度：`scripts/check_task_card_precision.py --strict --task BROWSER-C06 --registry docs/task-registry-browser.yaml` 输出 `scoped=1 precise=1 gaps=0`。
- 任务注册的 JSON 兼容 YAML 可解析。
- 浏览器 UI 可创建 en-US 术语版本、录入已批准 TM、查看优选词/锁定产品名、查找精确建议并运行数字/产品名/术语检查。写操作带 Idempotency-Key；测试只访问本地合成路由，无发布、投递或翻译外站请求。
- 1440px 桌面和 390px 手机宽度均满足 `document.documentElement.scrollWidth <= innerWidth`；工作台本身也没有横向溢出。截图已目视检查。
- 离线恢复测试验证 glossary、批准 TM 和幂等命令记录在恢复后可读取；备份器只接受术语数据库三个登记表。

## 行为覆盖

- 术语版本递增、不可变、hash 和相同幂等键重放；租户列表隔离。
- 服务端从请求上下文绑定创建者/审批者，body 中伪造 `org_id` 或 `created_by` 被拒绝；viewer/editor/reviewer 路由权限边界由 IAM 单元测试覆盖。
- Translation Memory 以来源 SHA-256 精确匹配；不同文本、超长建议查询和超长检查不会得到条目或创建记录。
- 生成提示包含目标 locale 的优选术语、锁定产品名和精确 TM 参考；生成结果只保存版本 ID/hash、建议 ID 和结构化 findings，不复制 TM 原文。生成 finding 后正文保持原样、草稿仍待人工审核。
- 无术语版本时仍可生成并标记 `not_configured`；来源超过 10,000 字符时不对截断文本执行 TM hash 查询或译文检查，标记 `source_text_too_long`。
- 规则 finding 覆盖遗漏数字、锁定产品名和优选术语；没有根据 finding 自动改写、批准或发布。

## 可复现命令

```powershell
python -m pytest -q tests/unit/production/test_terminology.py tests/unit/iam/test_console_permissions.py tests/unit/operations/test_offline_backup.py tests/integration/test_terminology_api.py tests/integration/test_content_studio_terminology.py tests/integration/test_terminology_ui.py
node --check apps/web-console/src/assets/terminology-workbench.js
python -m py_compile apps/api/main.py modules/production/terminology.py
python scripts/check_task_card_precision.py --strict --task BROWSER-C06 --registry docs/task-registry-browser.yaml
```

## 浏览器截图

- 桌面：`.local/quality-pilot/browser-c06/terminology-desktop.png`
- 390px 手机：`.local/quality-pilot/browser-c06/terminology-mobile.png`

## 扩展回归备注

另运行扩展集合（C06、内容生成/来源回归）：114 passed、2 failed、1 warning in 75.79s。两个失败为 `test_xhs_browser_endpoint_launches_requested_local_session` 和 `test_xhs_browser_endpoint_rejects_invalid_target`：当前小红书浏览器路由将 `on_prepared` 回调传给 `launch_operator_session`，而这两处测试替身签名未接收该关键字，导致 TypeError/500。路由及对应测试不属于 C06 改动；C06 专项及内容生成/来源相关回归通过。该问题未在 C06 中改动。

所有验收使用合成数据和本机/临时存储；未访问真实来源、调用翻译服务、发布到平台或操作真实账号。
