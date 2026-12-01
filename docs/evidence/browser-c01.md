# BROWSER-C01 本地验收证据

日期：2026-11-03。范围：持久化来源材料、采集依据、版权用途版本、生成/恢复引用和控制台来源库。使用临时数据库、合成身份与材料、Fake transport、拦截全部请求的隔离 Chromium；没有读取真实凭据、实际采集外站、调用真实模型、发布/回复、备份真实目录或重启用户服务。

## 完成内容

- 复用 Source/SourceSnapshot/Rights/Guard，延迟创建本机 `source-library.sqlite3`。实际规范材料和来源/快照/命令/事件同事务保存，存储失败原子回滚；不把旧 private 引用当作已保存摘录。
- 手工登记及显式一次公开读取，保存标题、作者、语言、主题、URL、摘录、采集方式、依据/说明和条款。未知依据不得执行公开读取。原始响应、规范材料及摘录三类哈希分开。
- 材料与授权各自审核。服务器绑定身份/组织，生产角色、CSRF、幂等和预期版本检查生效；不可变用途版本绑定实际快照及条款哈希。没有证据或实际条款时核验失败，声明不会自动变成授权。
- 固定快照进入原创作流程；服务器摘录覆盖伪造客户端文本。按实际输出语言与媒介组合、地区和用途复查。待核/范围不足仍为 review_required，失效/撤销/投诉/损坏/不可用拒绝；新待核版本不能清掉原暂停。
- 生成前后、未完成批次恢复、已完成任务读取和导入复查来源。读取刷新来源/质量投影，原完成批次保留；受阻自动导入任务带 import_error 留在列表，不使其他任务消失，网页显示原因并关闭其导入入口。
- 内容区新增来源库和固定 hash 入口，列表搜索/筛选/分页、登记/新快照、材料/授权处理、历史查看及创作选择器。失败保留表单和原幂等键，迟到详情响应不覆盖新表单/后选来源；只读角色不能写入。桌面与窄屏使用 U01 设计变量。
- 实际材料迁移 `source_materials_v1.sql`，SQLite user_version=1，禁止改写/删除。旧元数据库升级不补造材料；未来版本拒绝降级写入。15 张业务表和触发器纳入 A12 固定离线清单。

## 可重放验证

```powershell
python -m pytest tests/unit/content_studio/test_source_library.py tests/unit/content_studio/test_source_import.py tests/unit/content_studio/test_service.py tests/unit/content_studio/test_jobs.py tests/unit/provenance/test_source.py tests/unit/provenance/test_rights.py tests/unit/provenance/test_rights_guard.py tests/unit/operations/test_offline_backup.py tests/unit/iam/test_console_permissions.py tests/integration/test_source_library_api.py tests/integration/test_source_library_ui.py tests/integration/test_provenance.py tests/integration/test_rights_api.py tests/integration/test_rights_guard_api.py tests/integration/test_generation_job_api.py tests/integration/test_console_auth_api.py tests/integration/test_workspace_navigation_ui.py tests/integration/test_design_tokens_ui.py -q --tb=short
```

阶段回归 **135 passed，119.16 秒**。覆盖既有来源/版权/Guard API、手工起稿、生成任务、权限、离线恢复及完整网页导航/设计。浏览器专项 **2 passed，17.37 秒**，验证完整登记→重试→材料审核→用途核验→权限切换→选择入稿的实际请求，以及迟到响应保护。

收尾补充实际条款/证据缺项，以及完整用途暂停恢复演练后：

```powershell
python -m pytest tests/unit/content_studio/test_source_library.py tests/unit/operations/test_offline_backup.py tests/integration/test_source_library_api.py -q --tb=short
```

最终 **47 passed，69.07 秒**。恢复后完整来源投影、材料和版权事件、Guard 决定、revision=1 与不可删除触发器保留；投诉暂停继续阻断使用。相同键双连接并发只保存一条；这里验证的是两个 SQLite 连接/线程，并非生产多 Worker 验收。

新增列表与 import_error 契约后，两项真实生产身份 API 专项再次验证：

```powershell
python -m pytest tests/integration/test_source_library_api.py::test_editor_capture_reviewer_state_and_rights_are_server_bound tests/integration/test_source_library_api.py::test_completed_job_read_refreshes_source_and_blocked_backlog_remains_visible -q --tb=short
```

**2 passed，11.73 秒**。测试数含重叠，不合并成总通过数。仅出现既有 Starlette/AnyIO 弃用提示。

实际查看以下截图，内容、摘录和按钮清晰，390px 页面和创作弹窗无横向溢出；XSS 合成标题按纯文本显示：

- `.local/quality-pilot/browser-c01/library-desktop.png`
- `.local/quality-pilot/browser-c01/library-mobile.png`
- `.local/quality-pilot/browser-c01/picker-mobile.png`

Node 语法、Python 编译、diff 空白检查及静态构建 `.local/browser-c01-build` 通过。构建资源与源文件哈希一致。精确任务卡、计划、引用、OpenAPI 及增量注册表检查通过；原主计划仍有 planned 迁移缺项，OpenAPI catalog_missing=37、反向缺项=11，均为既有基线。本项新增本机控制台接口按现有惯例不进入公开 OpenAPI，另用 JSON Schema 和实际路由测试验收。收尾重建并检查仓库清点。

## 源文件 SHA-256

|文件|SHA-256|
|---|---|
|modules/content_studio/source_library.py|75f3ee473777c6b05da236b822365c0e0d1f90e63e15a7d8e77d849e1d3824a3|
|modules/content_studio/source_materials_v1.sql|f8dfb11e1e90e879e0da58054a3902b5d80b6fe8362ab0086abf47baa596d44f|
|modules/provenance/source.py|12dcf86697fb80ec805fb2e5ce5f91c36f6090292186a139123c287712b4a60a|
|packages/contracts/jsonschema/content-source-library.schema.json|790f29f40567ae9b6ac43f73ef51b23766ef42ea65a6f8112c83e5c32e8c70e4|
|apps/api/main.py|158386d56499dd48bb9b93609a7f4b7cee9073bf4577a0377e79b4114630f737|
|apps/web-console/src/assets/source-library.js|eca1bb7422a9758a0a2e581283a64ccbe858ddf520ef3d1989ed004312f4ae8b|
|apps/web-console/src/assets/source-library.css|06779927c2a5f57d22987b67cd9dbc9df431aac429b0d627055c51d73acda51e|
|apps/web-console/src/assets/studio-generation-jobs.js|dd07749e0ac79cf4ea0e4be61f1f8e4b27db1f5d726f797ebdc8059e12e3eb3f|
|apps/web-console/src/assets/workspace-navigation.js|321661f904a73bea7319179f673b9d2d494006b971fb82e9d48b375b052426aa|
|apps/web-console/src/index.html|3cebf076a288c8202da1bef6298b4ef94794a0069e844510da27fd7e09c2ac10|

## 边界与回滚

这证明本机实现和隔离数据流程，未部署生产、未验收真实公开采集。**在本证据日期（2026-11-02）**，C02 的定时增量采集与近似去重、C05 的逐项事实定位、C12 的历史作品影响/撤稿及 G09 的多客户组织仍待后续任务；C12 当前完成情况见 `docs/evidence/browser-c12.md`。现有发布使用浏览器，不新增平台发布 API；A02/A03 继续跳过。

已绑定快照的当前生成/恢复受检查；旧草稿或已发布内容不会因本项自动回溯修改/撤稿。普通导出只有草稿来源记录，固定快照跨目录恢复需配套离线库。模型调用结束前再次停止来源可拒绝返回，但已调用的模型费用/数据发送不能自动撤回。

回滚保持停止，保留新库、材料、授权、事件和原完成批次；恢复同版本服务后核对来源及原任务。旧代码不认识引用时不得静默改用自由文本或重新投递。没有为完成本项创建真实身份、生成图片/视频或执行平台动作。
