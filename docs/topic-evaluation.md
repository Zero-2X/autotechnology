# C04 选题评估与人工调整

C04 把 C03 主题系列中的活动候选接入现有 `TopicSignal` 和 `TopicOpportunity` 评分器。编辑手动选择同一主题系列中的一项或多项候选，填写七项分数和评估有效期；后端读取来源语言、编辑切入角度、人工登记地区、当前 C01 快照及权利证据，使用 `topic-score-v1` 固定权重写入机会与不可变快照。

## 工作流

1. 在“内容库 → 来源库 → 双向选题池”建立系列并加入当前 C01 来源快照。
2. 在同页“选题评估”选择系列和活动候选。确认目标主题、地区及候选版本后，手工输入需求强度、受众相关性、证据可用性、差异化、时效性、制作成本和内容风险。
3. 页面读取服务端评分配置并展示权重；评分公式、舍入、扣分和版本只由 `TopicOpportunityService` 计算。
4. 提交后查看总分、分项、成本/风险扣分、权利阻断原因、候选引用和 SHA-256 评分快照。评分快照不支持原位修改。
5. 编辑可对待评估或已入围项执行“暂缓”或“淘汰”，填写原因；暂缓项可恢复。重新评估应先处理旧机会，再创建新机会，历史快照保留。
6. 具备 `approval:review` 权限的审核者可以填写入围理由并人工入围。服务端在状态转换期间重新检查 C03 候选仍活动、版本未变、C01 当前快照相同，且当前用途已核验、有证据并允许 editorial/commercial 用途。C01 更新在复核完成前由来源库写锁阻挡。

权利未核验、证据缺失、用途为 research/none、来源快照变化、候选归档或当前权利被撤销/过期/投诉暂停时，评分记录仍可用于编辑评估，但证据分归零且 shortlist 会被拒绝。评分库只保存候选关联键、标题、切入角度和权利状态/证据指纹；来源摘录、条款正文、URL、作者和 IP 不写入 TopicSignal。

## API 与权限

- `GET /internal/topic-opportunities/scoring-config`：读取评分版本和固定权重。
- `GET /internal/topic-opportunities?status=...&q=...&limit=...&offset=...`：按当前登录组织分页读取历史机会、评分快照及 C03 候选引用。
- `POST /internal/topic-opportunities:score-family`：需要 `resource:write` 和 `Idempotency-Key`；请求严格包含 `family_id`、`candidate_ids`、`scores`、UTC `expires_at`。
- `POST /internal/topic-opportunities/{id}:shortlist`：需要 `approval:review`、`X-Actor-Type: user`、`Idempotency-Key`、`expected_version` 和人工理由。
- 现有 `:defer`、`:reject`、`:resume` 转换复用 TopicOpportunity 事件/版本机制，并要求幂等键；暂缓/淘汰必须有理由。

组织和操作者来自登录上下文。只读角色可以查看记录；编辑可评分和调整状态；审核者可人工入围。服务端权限检查是最终边界，浏览器按钮显隐不构成授权。

## 持久化与恢复

认证生产运行使用 `.local/topic-intelligence.sqlite3`；开发模式保留内存数据库。该文件固定包含 10 张登记表：3 张 TopicSignal 表和 7 张 TopicOpportunity 表，覆盖输入、机会、评分快照、复算验证、幂等命令及追加式事件。原先仅在进程内的记录不视为可迁移数据。

离线备份只在 API、Worker 和调度任务停止后执行，数据库已加入固定白名单。完整快照不包含于普通业务 JSON，需依照[备份恢复说明](runbooks/workflow-backup-and-restore.md)备份和恢复。

评分不调用模型或 Agent，不自动翻译、生成正文、创建发布任务、排期或发布。shortlist 只是人工评估状态，后续事实底稿仍须单独创建与审核。
