# BROWSER-C04 验收证据

## 已交付

- 新增 `TopicEvaluationService`，将 C03 当前活动候选映射为必要的 TopicSignal 字段；不复制来源摘录、URL、作者或条款正文。
- 复用 `topic-score-v1` 服务端权重，编辑手工填写七项评分；记录不可变评分快照、候选/系列引用、总分、分项和权利阻断理由。
- 加入组织隔离的历史列表和评分配置读取；编辑可暂缓、淘汰和恢复，审核者可凭人工理由入围，所有写操作要求幂等键和版本号。
- shortlist 获取 C01 来源库写锁并重新验证当前候选、版本、来源快照、用途及证据；已撤销、过期、暂停或用途不符会被拒绝。
- 认证生产服务将 TopicSignal 和 TopicOpportunity 共用的 10 张登记表持久化到 `.local/topic-intelligence.sqlite3`，并加入离线备份固定白名单与恢复说明。

## 验收结果

任务卡中的完整回归命令通过：**84 passed，1 warning**。唯一警告是当前安装版本的 Starlette `TestClient` 提示 `anyio.abc.BlockingPortal` 弃用，不影响测试结果。

以下检查均通过：

- `node --check apps/web-console/src/assets/topic-evaluation.js`
- `node apps/web-console/scripts/build.mjs --out-dir D:/akagent/.local/browser-c04-build`
- `python -m py_compile modules/topic/evaluation.py modules/topic/opportunity.py modules/topic/pool.py apps/api/main.py`
- `python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-C04 --strict`（`scoped=1 precise=1 gaps=0`）
- 单测覆盖评分输入、幂等冲突、C03 候选关联、权利阻断、候选版本变化、权限和数据库完整离线恢复。
- API 集成覆盖编辑评分、查看者只读、审核者人工入围、复核时权利撤销拒绝以及关闭并重开评分数据库。
- Playwright 使用拦截的合成接口验证桌面与 390px 手工评分、评分快照、入围、暂缓、恢复、淘汰、原因和幂等键；未观察到横向溢出或外站请求。

视觉记录：

- `.local/quality-pilot/browser-c04/topic-evaluation-desktop.png`
- `.local/quality-pilot/browser-c04/topic-evaluation-mobile.png`

所有来源、角色和评分均为隔离测试数据；没有读取真实订阅、调用模型、访问真实平台、创建发布任务或发送回复。
