# BROWSER-C04 — 选题评估与人工调整

状态：done。Owner：team/topic、team/content-studio、team/web-console。依赖：BROWSER-C01、BROWSER-C03；复用已有 TopicSignal、TopicOpportunity 评分与快照能力。

## 目标与边界

把双向选题池的人工候选接入现有可解释评分和人工入围流程。编辑选择主题系列和候选，手工填写 7 项评分；系统使用 `topic-score-v1` 固定权重计算总分、保存输入/权利/公式快照并显示扣分原因。评分快照提交后不可原位改写；重新评估需把旧机会移入 deferred/rejected 后新建评分版本。

不得调用模型或 Agent 自动填写/改变分数、代替人工 shortlist、自动翻译或生成正文、创建发布任务或调用平台发布接口。C04 不改变 C03 候选、C01 来源快照和授权状态；候选只引用固定快照，TopicSignal 只保存必要的候选/评分输入引用，不复制来源摘录或授权条款正文。

## 实现规格

- 复用 `TopicOpportunityService.score` 的七项 0–100 输入：`demand`、`relevance`、`evidence_availability`、`differentiation`、`timeliness`、`cost`、`risk`；正向/扣分权重、舍入和版本来自现有 `topic-score-v1`，不得在 UI 另设公式。用户可在提交前手动调整所有分值。
- 新增 `TopicEvaluationService` 协调 TopicPoolService、TopicSignalImportService 和 TopicOpportunityService。评分请求必须显式给出当前活动 `family_id`、活动 `candidate_ids`、7 个分值和 UTC `expires_at`；服务端验证候选属于该系列、引用当前 C01 快照并绑定服务端组织/actor。
- 将每个被选候选映射成确定性 TopicSignal：`source_ref` 使用 family/candidate/revision 关联键；来源语言、操作者登记地区、标题、原创切入角度、C01 当前权利状态及当前权利证据指纹来自服务端。不得从 URL/作者/IP 推断地区。来源正文、条款正文不复制到评分库。缺失/待核验/受限权限必须映射成不可入围的 signal 状态。
- TopicOpportunity 与 TopicSignal 在生产模式使用 `.local/topic-intelligence.sqlite3` 持久化；开发模式可继续使用内存库。已有进程内临时数据不假定可恢复。扩展离线备份固定清单，登记 10 张 topic-intelligence 表；恢复说明明确完整评分快照在业务 JSON 之外。
- 增加按组织分页/筛选的机会读取、评分配置读取和“从候选评分”路由，返回机会、不可变评分快照及候选引用。保留已有直接 TopicSignal API。错误码稳定、组织边界从登录上下文读取、所有写操作要求幂等键。
- `shortlist` 继续要求人工 `X-Actor-Type: user`、审核角色、理由和 expected version；对 C03 候选来源，服务端在入围事务前重新读取 C01 当前候选、当前快照和当前已核验用途。快照失效、候选归档、授权过期/撤销/投诉暂停/用途不符时拒绝入围，即使历史评分快照曾显示可入围。
- 来源工作台增加“选题评估”面板：选系列和活动候选、手工填写七项分数、显示实际权重、提交后查看总分/分项/扣分/权利阻断、人工入围或说明原因 defer/reject/resume。查看历史机会及固定评分快照。桌面与 390px 可操作，权限分别遵循 `resource:read`、`resource:write`、`approval:review`。
- 评分不自动触发 C05/C06/C07、内容生成、排期或发布；shortlist 仅供后续人工创建事实底稿。

## Given–When–Then

1. C03 系列含当前中文/英文候选 → 编辑选择系列和候选、手工提交七项分值 → 按已登记权重生成机会与可复算不可变快照，并返回对应 family/candidate/snapshot 引用。
2. 候选未核验用途或 rights evidence 缺失 → 评分并尝试入围 → 保存评分用于人工评估，但证据分归零/标记阻断，服务端拒绝 shortlist。
3. 历史评分时授权有效、之后 C01 权利变为过期/撤销/投诉暂停或来源快照变化 → 尝试 shortlist → 服务端重新核验并拒绝；不依赖浏览器按钮状态。
4. 同幂等键同 payload 重放 / 同键不同 payload / 陈旧 expected version → 重试/编辑 → 返回既有结果、稳定冲突或版本冲突，不重复机会与事件。
5. 当前评分需调整 → 人工 defer/reject 旧机会并填写原因，再手工提交新评分 → 原快照和状态事件保留，新机会有新的独立评分快照。
6. production 服务重启或完整离线备份恢复 → 读取评分库 → opportunities、信号关联、快照、verification 和 append-only events 可恢复；备份不含登录态。
7. 桌面和 390px 评估面板 → 评分、查看快照、执行有权限的人工状态决定 → 无横向溢出，无隐式模型/翻译/发布请求。

## 契约与恢复

- `modules/topic/evaluation.py`
- `packages/contracts/jsonschema/topic-evaluation.schema.json`
- existing `topic-opportunity.schema.json`、`topic-score-snapshot.schema.json`、event contracts 保持兼容
- production SQLite: `.local/topic-intelligence.sqlite3`，10 张登记表
- 更新 `modules/operations/offline_backup.py`、备份恢复说明与单测

## allowed_paths

`modules/topic/evaluation.py`、`modules/topic/pool.py`、`modules/topic/opportunity.py`、`modules/topic/__init__.py`、`apps/api/main.py`、`modules/iam/domain/console_permissions.py`、`modules/operations/offline_backup.py`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/topic-evaluation.js`、`apps/web-console/src/assets/topic-evaluation.css`、`packages/contracts/jsonschema/topic-evaluation.schema.json`、`tests/unit/topic/test_evaluation.py`、`tests/unit/topic/test_opportunity.py`、`tests/unit/iam/test_console_permissions.py`、`tests/unit/operations/test_offline_backup.py`、`tests/integration/test_topic_evaluation_api.py`、`tests/integration/test_topic_evaluation_ui.py`、`tests/integration/test_source_library_api.py`、`tests/integration/test_topic_pool_api.py`、`docs/topic-evaluation.md`、`docs/runbooks/workflow-backup-and-restore.md`、`docs/tasks/BROWSER-C04.md`、`docs/evidence/browser-c04.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`、`docs/repo-inventory.md`。

## 验证

```powershell
python -m pytest tests/unit/topic/test_evaluation.py tests/unit/topic/test_opportunity.py tests/unit/iam/test_console_permissions.py tests/unit/operations/test_offline_backup.py tests/integration/test_topic_evaluation_api.py tests/integration/test_topic_evaluation_ui.py tests/integration/test_topic_opportunity.py tests/integration/test_source_library_api.py tests/integration/test_topic_pool_api.py -q --tb=short
node --check apps/web-console/src/assets/topic-evaluation.js
node apps/web-console/scripts/build.mjs --out-dir D:/akagent/.local/browser-c04-build
python -m py_compile modules/topic/evaluation.py modules/topic/opportunity.py apps/api/main.py
```

使用临时 SQLite、合成 C01/C03 来源和本地浏览器；不读取真实订阅，不访问外站，不调用模型/翻译或平台，不创建发布任务或回复消息。
