# BROWSER-A04 — 浏览器账号与任务身份绑定

状态：done（本地实现与隔离测试）。Owner：team/operations。依赖：BROWSER-A01。
证据：docs/evidence/browser-a04.md。真实平台用户身份及投递不在本轮完成声明内。

## 实现规格

保留现有浏览器发布。为通用平台及小红书会话增加账号目录校验，避免路径归一化、截断、Windows 大小写带来的串号；旧账号目录有匹配的身份记录时继续复用，绝不移动或删除 Cookie。启动前与状态读取时检查身份。通用发布 runner 校验任务的 platform/account_key/job_id/target 与命令一致，错误时不得打开浏览器。抖音评论 worker 同样使用绑定检查。

目录绑定是本机账号 ID 的一致性保证，不将创作者中心的通用登录标记解释成真实平台用户身份。平台账户资料核对属于现有登录操作；本任务不实现 A02/A03。

allowed_paths：adapters/platform_browser/identity.py、adapters/platform_browser/operator.py、adapters/xiaohongshu/session.py、scripts/open-platform-session.py、scripts/douyin-comment-worker.py、tests/unit/platform_adapter/test_browser_identity.py、tests/unit/platform_adapter/test_browser_operator.py、tests/integration/test_browser_job_binding.py、docs/tasks/BROWSER-A04.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/evidence/browser-a04.md、docs/repo-inventory.md。

补充 allowed_paths：adapters/xiaohongshu/operator.py、scripts/open-xhs-session.py。小红书 runner 原先直接拼接目录，必须与 API 使用同一解析器；队列也使用相同目录名并绑定账号。
补充 allowed_paths：tests/integration/test_xhs_inbox_navigation.py（为排队任务 fixture 补上实际任务拥有的 job_id）。进程匹配改为完整 user-data-dir 参数比较，避免 account-1 误命中 account-10。
补充 allowed_paths：scripts/start-xhs-login.py、scripts/prepare-xhs-draft.py。独立登录和草稿脚本同样使用绑定目录，避免与网页 runner 选用不同目录。旧导航测试补充真实代码已有的截图/正文读取接口假对象。

契约：保持原会话/任务字段，新增明确 INVALID_BROWSER_ACCOUNT / BROWSER_IDENTITY_MISMATCH 错误，不变更平台动作或审批规则。只新增非敏感目录所有者标记，无数据库迁移；原 session.json 可兼容读取。

## Given–When–Then

1. 标准旧账号目录 → 解析和使用 → 路径保持不变，旧发布回执保留。
2. 两个长前缀相同的账号/大小写差异账号 → 解析 → 新目录不同。
3. 路径穿越、设备名、结尾点或空格 → 解析 → 拒绝且不创建文件。
4. 会话或目录标记属于其他账号 → 读取/启动/写入 → 报错，不覆盖身份或跨账号返回内容。
5. CLI 与任务身份不同 → runner → 打开浏览器之前终止。
6. 重复领取同一目录 → 绑定 → 同一身份幂等，不改变登录资料；错误 JSON/缺失外部依赖明确失败。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A04 --strict
python -m pytest tests/unit/platform_adapter/test_browser_identity.py tests/integration/test_browser_job_binding.py tests/unit/platform_adapter/test_browser_operator.py tests/integration/test_platform_browser_api.py tests/integration/test_youtube_browser_wizard.py tests/integration/test_xhs_launch_status.py tests/integration/test_xhs_browser_preparation.py tests/integration/test_douyin_reply_binding.py -q

使用 tmp_path、假页面和假进程，不读取真实凭据或执行平台动作。

## 回滚

代码可回退；不删除旧目录、新目录或身份标记。存在哈希路径的账号不应直接退回旧版本自动运营，需先停用对应任务并人工检查路径。不得自动合并两个会话。
