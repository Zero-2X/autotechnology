# BROWSER-A04 验收记录

日期：2026-11-02。本轮只完善现有浏览器路径，没有新增平台发布 API、修改运营策略或执行真实发帖/回复。

## 改动与验收范围

- 标准旧账号目录保持原路径；长标识、大小写、Unicode 新账号使用确定性摘要路径，避免 Windows 归一化/截断碰撞。
- 存在明确匹配身份的特殊旧目录继续复用，包括通用平台历史去除两端连字符的目录和小红书未截断的长目录；不自动移动、合并或删除旧目录。
- `session-owner.json` 是本机非敏感账号 ID 绑定。读取、领取及写状态时拒绝跨账号、跨平台或损坏标记，不读取 Cookie/Token。
- 通用 runner 检查平台、账号、任务编号和操作目标；回执身份与原 job 文件不一致时不返回成功。
- 小红书网页 runner、独立登录、独立草稿工具、命令队列使用相同目录解析。队列任务检查账号和 job_id。
- 小红书浏览器进程检测比较完整 `--user-data-dir` 参数，避免 account-1 误命中 account-10；拒绝渲染子进程和多重冲突参数。
- 抖音评论 worker 在打开持久化浏览器前领取同一账号绑定目录。

## 测试

```text
python -m pytest tests/unit/platform_adapter/test_browser_identity.py tests/integration/test_browser_job_binding.py tests/unit/platform_adapter/test_browser_operator.py tests/integration/test_platform_browser_api.py tests/integration/test_youtube_browser_wizard.py tests/integration/test_xhs_launch_status.py tests/integration/test_xhs_browser_preparation.py tests/integration/test_xhs_inbox_navigation.py tests/integration/test_douyin_reply_binding.py tests/unit/test_douyin_comments.py tests/unit/test_comment_worker_diagnostics.py -q --junitxml=.local/quality-pilot/browser-a04/tests.xml
```

结果：91 passed，46.13 秒；1 个已有 Starlette/anyio 弃用警告。JUnit 路径为 `.local/quality-pilot/browser-a04/tests.xml`。

随后增加回执账号校验：任务绑定、通用浏览器适配及接口回归 32 passed；最后加入两个账号各自持有发布任务和会话目录的测试后，身份与任务绑定测试 28 passed（1.74 秒）。全部使用临时目录和假进程，未发送真实平台内容。

编译检查：所有改动 Python 模块与脚本 `py_compile` 通过。任务卡严格检查通过，`git diff --check` 通过（仅 Git 行尾转换提示）。

回归中发现旧小红书导航假页面缺少生产代码已有的 screenshot/inner_text 接口；补齐假对象，并为排队 fixture 补齐真实任务已有的 job_id，保留原来“未保存编辑器不被覆盖”断言。

## 限制及后续

这里保证本机账号 ID、任务与目录的一致性，不能证明操作者在该浏览器中登录的是哪个真实平台用户。通用创作者中心标记仍不是平台用户身份凭证；本轮没有把本地测试提升成真实账号验收。实际平台侧作者身份及首次投递仍需对应平台证据。

损坏/身份不符的旧记录会停止操作，不自动覆盖或猜测归属；旧目录资料均保留。运行中的旧版小红书窗口应在保存未完成编辑后关闭，再通过原入口重新打开以加载新代码。

下一项 A05：会话失效、断线、进程退出、状态原子更新及安全恢复。不得把未知提交结果当作可直接重试。

## 源码指纹

- `adapters/platform_browser/identity.py`：`a484a3118b7f01f27757fcc086203319d47ab070428aa7f2562b389f4c44dae6`
- `adapters/platform_browser/operator.py`：`bdde8089761e5bd785aab3a955e783747826e7e3e35b8614a46d99f3b0ce77e9`
- `adapters/xiaohongshu/session.py`：`ed51b3bb34fa7bf0201dbb750fe4c97ee69b11d103728b2e454b2bea03330931`
- `adapters/xiaohongshu/operator.py`：`0e60ddab6a5b9cb9673527031e632c72afa96e091906befc71198ecc8db3dac1`
- `scripts/open-platform-session.py`：`9446c2e505f34044adcc3ba61fcdaacf52854849cd83a40cba2a1eff76e55870`
- `scripts/open-xhs-session.py`：`d454bb2efd09acab8f619941064b79d3dd15c4f28f30d47b0866e19df4b9f65e`
- `scripts/douyin-comment-worker.py`：`0a639125bb9898b73ab85d839622de8edac95619079788865a5dfef5e5bdab96`
- `scripts/start-xhs-login.py`：`975941618ae174769cb781c2a3ba58cd3f4ddd0461b8509544943726a8f87e1f`
- `scripts/prepare-xhs-draft.py`：`7513b356e110a17ac289da844b14c3b6e127fbc1433a3e0f4792b6f271ea2264`
- `tests/unit/platform_adapter/test_browser_identity.py`：`55796f1f27bfb9eddd45dae3c5599ea270e0d5f7c48a1284942e25810818278a`
- `tests/integration/test_browser_job_binding.py`：`05dac78fe54078bc467bc495e2cc20a3cce9d98764702945beec07fac625e18c`
