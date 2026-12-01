# BROWSER-C07 验收证据

日期：2026-11-03。环境：本地 Windows、合成 C05 TopicBrief/来源及 SQLite、固定模型 stub、Playwright Chromium。

## 结果

- C07 与相邻 C05/C06 回归：**73 passed, 1 warning in 23.81s**。唯一 warning 是 Starlette TestClient 使用 AnyIO `BlockingPortal` 别名的弃用提示。
- Python 编译：`apps/api/main.py`、`modules/qa/cross_locale.py`、`modules/topic/grounding.py`、`modules/content_studio/service.py` 通过 `py_compile`。
- 前端脚本：`studio-fact-review.js`、`studio-generation-jobs.js` 通过 `node --check`。
- 任务卡精度：`scripts/check_task_card_precision.py --strict --task BROWSER-C07 --registry docs/task-registry-browser.yaml` 输出 `scoped=1 precise=1 gaps=0`；registry JSON 可解析，C07 状态为 done。
- 390px 浏览器验证：可从生成弹窗加载并选择已批准底稿；草稿卡按平台显示 Claim 状态和待核断言。更改变体的视频素材后原复核标记为过期。页面及卡片无横向溢出。
- API 使用固定模型 stub，验证了同租户 approved brief 和当前 rights 的双语复核、跨租户拒绝、伪造 locale 拒绝、rights 撤销后阻止模型调用；模型结果只按 review-only 输出，来源 quote 不被复制到响应。
- C05 双 locale grounding 回归发现并修复 Rights Guard 的 `checked_at` 唯一约束冲突：同一 rights version 的每个 locale/market 检查现在使用本次检查起点加 scope 序号微调的微秒时间戳，授权时刻仍在当前校验时刻附近。

## 实现边界

复核入口是 `POST /internal/content/studio:fact-review`，服务端从当前租户读取 approved brief，并在请求模型前运行 `TopicGroundingService.verify_brief`。目标 locale 由服务端依据平台和生成语言派生。模型输出必须覆盖全部平台和 Claim；输出结构错误、quote 回显、越权 locale、失效权利或 grounding 错误都不会产生复核结论。

模型提供的是语义审阅线索，不保证发现全部事实偏差，也不证明来源内容真实。响应始终标记 `needs_human_review=true`、`decision=review_only`、`approved=false`、`published=false`；没有自动改稿、批准、发布或客服动作。审核人员仍需对照原始依据作决定。

## 可复现命令

```powershell
python -m pytest -q tests/unit/qa/test_cross_locale.py tests/unit/qa/test_service.py tests/unit/topic/test_grounding.py tests/unit/iam/test_console_permissions.py tests/integration/test_cross_locale_fact_review.py tests/integration/test_cross_locale_fact_review_ui.py tests/integration/test_topic_grounding_api.py tests/integration/test_content_studio_terminology.py
node --check apps/web-console/src/assets/studio-fact-review.js
node --check apps/web-console/src/assets/studio-generation-jobs.js
python -m py_compile apps/api/main.py modules/qa/cross_locale.py modules/topic/grounding.py modules/content_studio/service.py
python scripts/check_task_card_precision.py --strict --task BROWSER-C07 --registry docs/task-registry-browser.yaml
```

## 浏览器截图

- 生成弹窗、已批准底稿选择器（390px）：`.local/quality-pilot/browser-c07/fact-review-modal-mobile.png`
- 内容卡及过期状态（390px）：`.local/quality-pilot/browser-c07/fact-review-content-mobile.png`

所有验收使用合成 brief/source、固定 stub 和拦截的本地路由；未调用真实模型、外部来源、翻译服务或发布平台。
