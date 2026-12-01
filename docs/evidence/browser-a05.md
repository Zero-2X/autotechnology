# BROWSER-A05 验收记录

日期：2026-11-02。范围：现有浏览器发布和账号会话的本地恢复；没有新增平台发布 API，没有执行真实发布、登录或客服回复。

## 实现

- 会话、任务状态、会话目录所有者标记采用同目录临时文件、fsync、原子替换；读改写使用操作系统文件锁。损坏 JSON 停止写入，不重置回执。替换失败保留原文件并清理临时文件。
- 通用 runner 在点击发布前持久化 submitting_publish。断线、平台风险提示带 requires_requery、后续登录失败都不能解除已开始提交的约束。
- 通用及小红书 runner 拒绝重放已提交、结果未知、验证中和已交人工的原任务。小红书已进入提交阶段后停止内部页面重试。缺失发布按钮可退回人工草稿，继续保留待核实边界。
- SQLite 占位在事务中合并状态，历史提交记录不被普通失败覆盖；兼容旧版 operator_action_required + requires_requery 数据。未知结果可以接收后续提交证据，不能直接重领。
- 任务及会话记录保存 PID 和进程创建时间，识别 PID 复用。确认会话进程已停止后，提交前任务提示重新打开；提交中/人工草稿/验证中任务提示核实原结果。旧记录缺少身份或无权限时保持未知，不依据时间或锁文件推断死亡。
- 登录刷新和登录失败保留最近提交标记；账号页使用服务端恢复提示。保存的登录记录不等于平台当前仍认可登录。

## 验证

```text
python -m pytest tests/unit/platform_adapter/test_browser_recovery.py tests/unit/platform_adapter/test_browser_reservations.py tests/unit/platform_adapter/test_browser_operator.py tests/unit/platform_adapter/test_browser_identity.py tests/integration/test_browser_job_binding.py tests/integration/test_platform_browser_api.py tests/integration/test_xhs_launch_status.py tests/integration/test_xhs_inbox_navigation.py tests/integration/test_xhs_browser_preparation.py tests/integration/test_youtube_browser_wizard.py tests/integration/test_douyin_reply_binding.py tests/unit/test_douyin_comments.py tests/unit/test_comment_worker_diagnostics.py tests/integration/test_console_startup.py -q --junitxml=.local/quality-pilot/browser-a05/tests.xml
```

158 passed，78.51 秒。一个既有 Starlette/anyio 弃用警告。此前专项集 66 passed，原流程回归 82 passed。

测试覆盖并发更新、原子替换失败、损坏文件保留、PID 复用/无权限、死亡进程各阶段恢复、重新登录保留回执、占位不重领、旧任务禁止重放，以及在模拟点击函数中验证磁盘已存在 submitting_publish 后制造断线。全部使用临时数据和假浏览器，未访问平台。

任务卡严格检查：scoped=1 precise=1 gaps=0。计划一致性及注册表引用通过；OpenAPI 检查保留既有 catalog_missing=37、反向缺少 11 的警告。改动 Python 模块编译通过；git diff --check 通过。

## 兼容与限制

新增字段 runner_pid、runner_created_at、runtime_state、recovery_action、message 不包含凭据。沿用原状态枚举和 SQLite 表，无数据库迁移。状态读取会合成恢复提示，发布占位经原查询路径持久化保护。

PID 记录跟踪会话执行进程，不证明平台登录有效，也不保证异常退出后没有遗留浏览器窗口；页面要求确认旧窗口已关闭。缺少进程身份的历史记录保持未知。未知提交必须通过既有平台核实流程处理，不能靠重新登录或 --resume 强制重放。真实平台长期稳定性、多 Worker 生产环境与孤儿窗口处理仍需后续任务证据。

回退前停止待处理任务，保留 JSON、SQLite、目录所有者标记和发布回执；旧版本不得自动接管未知投递。

## 源码指纹

- `adapters/platform_browser/state.py`：`15c283af4000e6148e327b07244d4881a6747e5fc94fcca4486051ef17d86a32`
- `adapters/platform_browser/identity.py`：`01653f187052374efcf322e088ee737de694d2390bf73b431f09b512c68276c0`
- `adapters/platform_browser/operator.py`：`973fc43b2bd3f4cb3e660cd653aa7ac2eb75c2d099928d85b6d8d5dbe5256680`
- `adapters/platform_browser/reservations.py`：`1efc31b39527e4bac9d2069d3aea4ee685e7978dca195b556fd65c976084d87b`
- `adapters/xiaohongshu/session.py`：`ba7bb0462ab9bac8aae3f8ac6ffe5546e8492db07dd51d7f50e4268b1130a7b3`
- `adapters/xiaohongshu/operator.py`：`889192c5fe6c2c6d189d1af941a8b4405be215ccdbc1b50ca4cfd4bf0d08167b`
- `scripts/open-platform-session.py`：`d3c55d776eb3dde0845eef8a63099300c73e7afed11f3bdd2cc7a559f6c18665`
- `scripts/open-xhs-session.py`：`720f083c287d1444fcd8f4de9ed28e9bd95cbc3bab89f2614a3fb9c1c3c85215`
- `apps/web-console/src/index.html`：`af5a67de24028adf80dd5e8ff1ef450960ab9afc897731978bf5df0d68651789`
- `tests/unit/platform_adapter/test_browser_recovery.py`：`844594c9a43205068db50b58e412e78c1b72883122e0c69bbdd28194547cd446`
- `tests/unit/platform_adapter/test_browser_reservations.py`：`5298fb7544ba5174191ebb22b0a4c389de9cbc2eeaaf6f10a4b57d31ecf25826`
- `tests/integration/test_browser_job_binding.py`：`bc51bbf5f4398ef2faae48a6413dedc5f60a46254f7621732643164b8816d63a`
