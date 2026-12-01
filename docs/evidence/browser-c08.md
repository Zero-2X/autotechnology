# BROWSER-C08 验收证据

日期：2026-11-03。环境：本地 Windows、合成 C05 TopicBrief/source/rights、SQLite、固定 API/浏览器响应、Playwright Chromium。

## 结果

- C05/C07/C08、CanonicalContent 和权限专项回归：**109 passed, 1 warning in 33.19s**。唯一 warning 是 Starlette TestClient 使用 AnyIO `BlockingPortal` 别名的弃用提示。
- API 验证：approved brief + 当前 rights 成功；Claim→Evidence 推导来源快照 ID；相同幂等键重放返回同一记录，异载荷冲突；撤权、跨租户、未批准 brief、未知 Claim、伪造 locale/来源/作者/核验字段均拒绝。
- 持久化检查：贡献表由 UPDATE/DELETE trigger 保护；仅存变体 SHA-256、简短作者说明、Claim key、服务端派生 source snapshot ID、actor/time/trace 和 brief grounding hash；正文不在存储或响应中。
- 浏览器验证：工作台从草稿卡打开贡献表单、选择 Claim 和作者声明的 AI 参与方式、保存并查看历史；编辑变体后旧记录显示“对应旧版本”，审批状态保持原值。390px 页面与弹层无横向溢出。截图：`.local/quality-pilot/browser-c08/contribution-history-mobile.png`。
- `py_compile`、`node --check apps/web-console/src/assets/studio-contributions.js`、C08 JSON Schema 单独结构验证与任务卡精度检查通过；精度检查输出 `scoped=1 precise=1 gaps=0`。

## 复现命令

```powershell
python -m pytest -q tests/unit/qa/test_cross_locale.py tests/unit/qa/test_service.py tests/unit/topic/test_grounding.py tests/unit/iam/test_console_permissions.py tests/unit/content_studio/test_contributions.py tests/unit/content_studio/test_service.py tests/unit/canonical_content tests/integration/test_canonical_content_api.py tests/integration/test_cross_locale_fact_review.py tests/integration/test_cross_locale_fact_review_ui.py tests/integration/test_topic_grounding_api.py tests/integration/test_content_studio_terminology.py tests/integration/test_studio_contributions.py tests/integration/test_studio_contributions_ui.py
python -m py_compile apps/api/main.py modules/content_studio/contributions.py modules/content_studio/__init__.py modules/iam/domain/console_permissions.py
node --check apps/web-console/src/assets/studio-contributions.js
python -c "import json; from jsonschema import Draft202012Validator; schema=json.load(open('packages/contracts/jsonschema/content-contribution-record.schema.json',encoding='utf-8')); Draft202012Validator.check_schema(schema)"
python scripts/check_task_card_precision.py --strict --task BROWSER-C08 --registry docs/task-registry-browser.yaml
```

`python scripts/check_json_schemas.py` 全库检查因未跟踪文件 `packages/contracts/jsonschema/topic-pool.schema.json` 失败，报告“top-level object is not closed”和“explicit required list missing”。C08 新增 schema 单独验证通过；未更改该未跟踪文件。

## 结论边界

记录描述的是作者/编辑自述，不是独立作者身份验证、版权意见、抄袭检测或原创认证。AI 参与方式也由记录者声明。系统不计算原创度，不生成学术/法律结论，也不自动批准或发布。变体正文只用于请求内的指纹计算。
