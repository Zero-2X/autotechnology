# BROWSER-C01 — 来源库与采集依据

状态：done（本机实现、隔离来源/授权/网页/恢复验收）。Owner：team/content-studio、team/provenance。依赖：BROWSER-U02。

## 实现规格

复用 SourceService/SourceSnapshot/RightsService，在工作台提供持久化来源库，而非另一套仅随草稿保存的来源字符串。库位于本机 source-library.sqlite3，按控制台固定组织隔离、延迟初始化；不改变既有原型来源 API 的内存默认，不读写真实账号/凭据。来源含标题、作者、语言、主题、URL、采集方式、采集依据/说明、条款链接与摘录；支持手工摘录和操作者显式读取一次公开摘要，不新增后台采集或平台发布 API。未知采集依据不得执行公开读取。

实际摘录与依据内容按不可变快照保存，来源/快照/内容/事件同一事务落盘。为 SourceService 注入可选 snapshot_writer 内部存储端口，在其事务内保存 bytes；默认无端口行为不变。新材料表使用 source_materials_v1.sql（SQLite user_version=1），禁止改写/删除。内容哈希对应整个规范材料，另列 excerpt_hash；公开响应原始哈希与摘录哈希分开，不把 private:// 指针冒充已保存材料。

复用既有 captured→quarantined→usable 和阻断/撤销状态，接口返回快照 revision，旧版修改返回冲突。保存采集依据只是声明；审核者可核对材料并按既有转换标记可用。复用 RightsService 的不可变用途授权版本、证据/条款哈希、范围和核验记录：编辑者登记待核版本，reviewer 核验最新版本；核验必须快照可用且存在证据与条款依据。支持暂停/撤销既有授权，保留历史。注册、状态改变和授权命令均幂等且绑定服务器操作者；库接口不接受客户端组织/操作者覆盖。

内容生成支持 library_snapshot_id，服务端从库读取固定材料，忽略客户端对其摘录/URL/依据的覆盖；快照不可用、材料丢失或哈希不匹配时拒绝，不回退自由文本。来源绑定写入生成结果和恢复任务；待核或范围不足的授权保持 review_required，不自动赋予发布资格；已撤销/过期/投诉的授权阻止继续使用。已核验范围只在当前快照、实际输出语言/地区/媒介/用途相符且仍有效时显示 verified_basis。生成前后、恢复批次、读取完成结果及导入时复查；已完成结果刷新当前来源和质量投影，不改写原批次。任务列表以可选 import_error 显示来源阻断，保留其余任务可见性。生成草稿仍需既有事实/版权审批。

网页来源库放在内容工作区内，可从上下文及工具直达；支持列表/筛选、登记与新快照、查看摘录和声明、状态/授权处理、选择来源进入现有创作弹窗。保留手工起稿路径，不新增发布动作。新库进入 A12 离线备份固定业务清单，普通导出仍不包含认证材料。

allowed_paths：modules/provenance/source.py、modules/content_studio/source_library.py、modules/content_studio/source_materials_v1.sql、modules/content_studio/service.py、apps/api/main.py、modules/iam/domain/console_permissions.py、modules/operations/offline_backup.py、apps/web-console/src/index.html、apps/web-console/src/assets/source-library.js、apps/web-console/src/assets/source-library.css、apps/web-console/src/assets/studio-generation-jobs.js、apps/web-console/src/assets/workspace-navigation.js、packages/contracts/jsonschema/content-source-library.schema.json、tests/unit/content_studio/test_source_library.py、tests/unit/content_studio/test_service.py、tests/unit/provenance/test_source.py、tests/unit/operations/test_offline_backup.py、tests/integration/test_source_library_api.py、tests/integration/test_source_library_ui.py、tests/integration/test_workspace_navigation_ui.py、docs/source-library.md、docs/runbooks/workflow-backup-and-restore.md、docs/tasks/BROWSER-C01.md、docs/evidence/browser-c01.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/repo-inventory.md。

契约：content-source-library.schema.json；既有 Source/SourceSnapshot/RightsRecordVersion 结构保持不变。内部 snapshot_writer(connection,snapshot,raw_bytes) 端口 Owner 为 team/provenance，只用于事务内保存不可变材料。新本机迁移 source_materials_v1.sql，revision=1；无旧业务数据重写。库授权接口沿用既有 RightsService 权限及版本规则，新增字段仅控制台来源投影和生成引用。

## Given–When–Then

1. 手工材料/显式公开读取 → 保存并重新打开库 → 实际摘录、元数据和哈希一致；无依据不得抓取；认证 URL、无效输入先拒绝且不请求网络。
2. 内容存储失败/重复请求/同幂等键不同材料 → 保存 → 原子回滚或返回原记录/冲突，不留下“已保存”空指针。
3. 编辑者声明依据和用途范围 → reviewer 核验 → 快照可用、证据/条款齐全才核验；角色、版本、操作者和事件正确，历史不覆盖。
4. 固定来源快照 + 伪造摘录/旧授权/权限范围不足/材料缺失 → 生成 → 服务端材料为准，待核不伪装已授权；失效/撤销/损坏拒绝，无静默回退。
5. 原自由文本/无来源起稿和后台分批恢复 → 生成 → 兼容原流程；选中的快照编号保留，恢复仍复查来源。
6. 网页登记、审核、选择进入创作、失败重试与窄屏 → 操作 → 状态真实、可读、不自动发布/回复；生成仅使用所选材料引用。
7. 新库 + 离线恢复演练 → 新目录恢复 → 来源、材料和授权事实保留，原停止边界继续有效。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-C01 --strict
python -m pytest tests/unit/content_studio/test_source_library.py tests/unit/provenance/test_source.py tests/unit/provenance/test_rights.py tests/unit/content_studio/test_service.py tests/unit/operations/test_offline_backup.py tests/integration/test_source_library_api.py tests/integration/test_source_library_ui.py -q

使用临时数据库、合成身份/材料、Fake HTTP transport 和隔离 Chromium 路由；不读取真实账号、不实际抓取网页、不启动用户服务、不调用真实模型或执行投递。分阶段证据保持 in_progress，不能以仅后端通过标为完整 C01 完成。

完成证据：docs/evidence/browser-c01.md。阶段 135 项回归、收尾 47 项及契约专项 2 项通过；测试数有重叠。操作说明：docs/source-library.md。

## 回滚

保持停止，停止本工作区服务后恢复代码，保留新增库、schema revision、不可变材料、授权与事件。旧版本不认识库引用时不可按丢失材料自动起稿或重新投递。保留已有草稿和审批事实，不重写历史快照；备份中的新库缺项须明确展示。
