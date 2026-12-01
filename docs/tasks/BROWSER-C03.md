# BROWSER-C03 — 双向跨语种选题池

状态：done（本地实现与隔离验收）。Owner：team/topic、team/content-studio、team/web-console。依赖：BROWSER-C01、BROWSER-C02。

## 目标与边界

把 C01/C02 已保存的中英文技术来源快照纳入同一人工选题池，按来源语言到目标语言标出“中文→英文”和“英文→中文”两个方向。运营人员可将来自两种语言的候选明确归入同一主题系列，查看哪一方向已有来源、哪一方向仍待补充。

本任务只管理候选和来源关系。不得自动翻译、语义聚类、评分、调用模型、生成内容、创建发布任务或调用平台发布接口；评分与人工调整由 C04 处理，术语和翻译记忆由 C06 处理，跨语言事实一致性由 C07 处理。候选进入选题池不代表来源已核实或获得转载、改写、商业使用许可。

## 实现规格

- 在 C01 来源库 `user_version=2` 上增加 SQLite v3 增量迁移；创建 `studio_topic_families`、`studio_topic_candidates`、`studio_topic_commands`、`studio_topic_events` 四张表。保留已有来源、快照、授权、C02 订阅/运行事实；事件表追加写，禁止更新和删除。组织 ID 来自固定来源库与登录会话，客户端不能覆盖。
- `TopicPoolService` 接收 C01 来源库服务作为依赖，在其连接和锁内读取实际快照、写入候选关系。主题系列字段为 `id`、`org_id`、`canonical_topic`、`notes`、`revision`、`status`、创建/更新身份与时间；候选字段为 `id`、`org_id`、`family_id`、`source_id`、不可变 `snapshot_id`、`snapshot_hash`、`source_locale`、显式 `source_region`、`target_locale`、派生方向、`editorial_angle`、`status`、`revision` 与创建/归档事实。
- 可选来源仅来自当前组织的 C01 当前快照，且必须有经哈希校验的实际材料。来源 locale 只从快照材料读取，支持 primary language 为 `zh` 或 `en`；禁止根据 URL、作者或 IP 推断语言或地区。来源地区由操作者明确选择 `CN`、`US`、`EU` 或 `GLOBAL`。中文来源只能选目标 `en-US`，英文来源只能选目标 `zh-CN`；方向固定为 `zh_to_en` 或 `en_to_zh`。
- 同一快照可按不同人工选题角度加入不同主题系列；同一系列、快照和目标 locale 只能有一个活动候选。系列标签和成员关系由人明确选择，不做模糊匹配。系列的方向覆盖从活动候选计算：两类方向都有活动候选时显示双向，否则显示已有方向并提示另一侧待补。
- 候选保存 C01 `source_id`、固定 `snapshot_id` 和 `snapshot_hash`，不复制正文或权利记录。读取时联查当前 C01 材料状态与有效权利状态；缺失授权显示“用途待核验”，已隔离/过期/撤销/阻止的来源禁止新加入。授权变化后页面投影即时反映；任何后续内容使用仍须经 C01/C04/C07 既有核验流程。
- 写命令使用 `Idempotency-Key`、payload hash、服务端 actor/tenant 和审计事件。候选归档为软状态，必须提供原因及 `expected_revision`；禁止物理删除。系列和候选读取均组织隔离，列表支持方向与搜索筛选。
- 内部 API：`GET /internal/topic-pool/source-options`、`GET /internal/topic-pool/families`、`POST /internal/topic-pool/families`、`PUT /internal/topic-pool/families/{family_id}`、`POST /internal/topic-pool/families/{family_id}/candidates`、`PUT /internal/topic-pool/candidates/{candidate_id}`、`POST /internal/topic-pool/candidates/{candidate_id}:archive`。读取要求 `resource:read`，写入要求 `resource:write`；不新增公开平台 API。
- 来源工作台增加“双向选题池”面板：创建/编辑主题系列、从 C01 当前快照选择候选、显式选来源地区/目标语言/原创切入角度、按两个方向筛选、显示系列方向覆盖、来源快照状态与权利状态、归档候选。桌面和 390px 均可操作；来源详情仍通过固定快照打开。
- 更新 C01 来源库到 `user_version=3`；固定离线备份增加上述 4 张表。当前来源库登记表数由 22 增至 26。C01 v1、C02 v2 数据均经连续迁移保留；未来版本拒绝降级写入。

## 契约与迁移

- `modules/content_studio/source_topic_pool_v3.sql`
- `packages/contracts/jsonschema/topic-pool.schema.json`
- SQLite `PRAGMA user_version=3`
- 更新离线备份固定表白名单及恢复说明，校验四张选题池表与追加写事件触发器。

## Given–When–Then

1. 当前组织下存在 C01 实际快照 → 操作者选系列、来源地区和相反目标 locale → 保存固定 snapshot/hash 与派生方向，来源内容和授权版本不被复制或改写。
2. 中文与英文候选分别由人加入同一系列 → 查看系列 → 返回 `zh_to_en`、`en_to_zh` 两侧覆盖；缺少一侧时清楚提示待补，不自动翻译或推断等价关系。
3. 无材料、哈希不匹配、不支持语言、同语言目标、禁用来源状态、跨组织快照 → 加入候选 → 稳定拒绝且不写入候选。
4. 未核验来源加入选题池 → 读取候选 → 明确显示 C01 当前材料/权利状态；该候选不被当作已授权内容，不触发评分、生成或发布。
5. 相同幂等命令重放、并发版本更新、归档后再次读取 → 重放/更新/查看 → 返回既有结果或版本冲突；归档审计保留，不删除来源快照。
6. C02 v2 来源库包含材料、订阅、运行与 C02 历史 → 打开 C03 服务、执行 v3 迁移并备份恢复 → 26 张登记表、user_version=3、固定来源/授权/采集点/主题关系及追加写触发器均可重放。
7. 桌面和 390px 来源工作台 → 创建系列、加双向候选、搜索、归档 → 无横向溢出，状态和错误清楚，未发起外部网络或模型请求。

## allowed_paths

`modules/content_studio/source_library.py`、`modules/content_studio/source_topic_pool_v3.sql`、`modules/topic/pool.py`、`modules/topic/__init__.py`、`apps/api/main.py`、`modules/iam/domain/console_permissions.py`、`modules/operations/offline_backup.py`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/topic-pool.js`、`apps/web-console/src/assets/topic-pool.css`、`packages/contracts/jsonschema/topic-pool.schema.json`、`tests/unit/topic/test_pool.py`、`tests/unit/content_studio/test_source_library.py`、`tests/unit/content_studio/test_source_collection.py`、`tests/unit/operations/test_offline_backup.py`、`tests/unit/iam/test_console_permissions.py`、`tests/integration/test_topic_pool_api.py`、`tests/integration/test_topic_pool_ui.py`、`docs/bidirectional-topic-pool.md`、`docs/runbooks/workflow-backup-and-restore.md`、`docs/tasks/BROWSER-C03.md`、`docs/evidence/browser-c03.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`、`docs/repo-inventory.md`。

## 验证

```powershell
python -m pytest tests/unit/topic/test_pool.py tests/unit/content_studio/test_source_library.py tests/unit/content_studio/test_source_collection.py tests/unit/operations/test_offline_backup.py tests/unit/iam/test_console_permissions.py tests/integration/test_topic_pool_api.py tests/integration/test_topic_pool_ui.py -q --tb=short
node --check apps/web-console/src/assets/topic-pool.js
node apps/web-console/scripts/build.mjs --out-dir D:/akagent/.local/browser-c03-build
python -m py_compile modules/topic/pool.py modules/content_studio/source_library.py apps/api/main.py
```

所有测试使用临时 SQLite、合成来源材料和本地浏览器；不读取真实订阅，不访问外站，不调用模型/翻译，不创建发布任务，不执行平台发布或客服回复。
