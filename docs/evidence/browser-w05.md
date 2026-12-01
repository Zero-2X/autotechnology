# BROWSER-W05 本地验收记录

日期：2026-11-03

## 实施前审计

- `ToolGateway` 已存在，但 repository search 显示它此前只被单元测试引用，没有接入 API/model request。
- 内容工作台首次生成把来源 URL 与摘录直接插入 user 文本；编辑复写把来源、原稿、质量问题插入一段自然语言。
- 客服回复将公开评论、知识和上一版回复拼接成 user 文本。客服系统本已有敏感问题 handoff 和回复质量检查。
- C07 跨语言事实复核已经将输入 JSON 编码为单条 user message，system message 明确将来源引用和草稿视为不可信数据，因此本次未改其业务路径。

## 完成范围

- ToolGateway 校验 source type/ref/content 的类型与上限，清理控制字符及双向文本控制字符；URL reference 只保留 scheme/host/port，无 scheme 引用用 hash 表示。
- prompt-data 采用有限 JSON 编码和 `untrusted_data` 标签，拒绝非有限值和不可序列化对象。
- 内容工作台生成与编辑复写、客服直答与修订均维持独立 system message；来源摘录/评论/原稿/知识/质量问题经 JSON 数据字段传递。模型 payload 不含 URL path、query、fragment、用户名或密码。
- 本地 draft generation 将 topic/audience 改为 JSON 字段；schema、rights gate、客服 handoff/quality gate、人工发布/回复流程不变。

## 验证

- `python -m pytest tests/unit/agent/test_tools.py tests/integration/test_content_editorial_rewrite.py tests/integration/test_local_draft_api.py tests/integration/test_support_reply_quality.py tests/integration/test_support_account_context.py tests/integration/test_content_studio_terminology.py tests/integration/test_source_library_api.py -q`：67 passed，1 个 AnyIO deprecation warning。
- `python -m compileall -q apps/api/main.py modules/agent/tools.py modules/support/reply_service.py tests/unit/agent/test_tools.py tests/integration/test_content_editorial_rewrite.py tests/integration/test_local_draft_api.py tests/integration/test_support_reply_quality.py`：通过。
- `python scripts/check_json_schemas.py`：`schema_errors=0`。
- `python scripts/check_task_card_precision.py --strict --task BROWSER-W05 --registry docs/task-registry-browser.yaml`：`precise=1 gaps=0`。
- `python scripts/check_task_card_registry_refs.py`：`checked=157 errors=0`。
- `git diff --check`：无 whitespace error；Git 输出工作区现有文件 LF/CRLF 转换提示。

## 验收边界

- 测试使用 fake model、伪造来源/评论、测试客户端和 SQLite fixtures；没有向真实模型 Provider 发送用户内容，也没有真实账号、外部工具、平台 API、发布或客服发送副作用。
- JSON framing 和 system-role 分离只能降低误把资料当命令的概率，不能证明模型抵抗所有 prompt injection。需在部署环境使用真实 Provider 和经过脱敏的攻击语料开展红队验收。
- 目前仍无附件解析或可执行外部工具；浏览器采集、发布、客服发送边界未被本任务改变。
