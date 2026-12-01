# BROWSER-C02 — 增量公开来源采集与去重

状态：done（本机实现、隔离验证）。Owner：team/content-studio、team/provenance。依赖：BROWSER-C01。既有 TopicSignal 批量导入只用于人工 JSON/CSV，不代替来源材料与快照。

## 实现规格

在 C01 来源库增加**需要显式建档并经审核启用**的公开 RSS/Atom 订阅和单网页观察。默认不新增订阅、不自动读取本机订阅。提供到期一次性采集命令，环境所有者可显式接入其自有计划任务；每次仅读取已启用、到期的订阅。来源工作台可登记/编辑/暂停订阅，审核者启用，运营人员显式立即检查。保持账号内容发布与客服流程不变；采集不能发布、自动回复、创建浏览器任务或直接把内容送入生成模型。

公开读取复用 C01 URL 安全校验、HTML 摘要提取、大小限制和来源库；RSS/Atom 使用 defusedxml 标准格式解析器。禁止认证/私网地址、userinfo、认证/签名参数，禁止跟随重定向和读取链接指向的文章。RSS 摘要/Atom 内容本身是已读取材料；页面观察只请求订阅人指定的单个公开 URL。每次正文都作为实际材料保存，携带订阅 ID、运行 ID、实际文章 URL、采集时间及响应 hash；采集依据仍只是声明，所有新材料进入 `captured`，须经 C01 审核后才可用于创作。

订阅类型为 `rss_atom` 或 `page_watch`。URL、类型、固定组织、采集依据/说明、条款链接/摘录及启停审核历史均持久化。间隔限 1 小时至 7 天（默认 24 小时），每次至多处理 50 个项目；单响应延用 1.5 MB、8 秒网络上限。RSS 支持 RSS 2.x 与 Atom 1.0；缺失正文、格式损坏及不安全项目分别保留可核验的拒绝原因。首次订阅只获取最近 50 项，不回溯翻页。

规则化 URL 只去掉 fragment、默认端口及明确跟踪参数（utm_*, gclid, fbclid），保留其余查询参数；不进行域名/路径猜测、代理跳转或删改签名语义参数。相同规范文章链接且材料/元数据规范 hash 相同 → 更新 last_seen 与计数，不建新快照；相同链接内容或材料元数据发生变化 → 在 C01 原来源下建立新不可变快照。跨文章链接相同或五词/字符 shingle Jaccard ≥0.92 → 标记 exact_duplicate/near_duplicate 并关联旧记录供人工查看，但保留各自 URL、材料和来源，不借用另一来源的权利授权、不自动丢弃候选。短于 80 个字符不做近似判重。词和数值用来匹配，不从内容推断权限。

URL/id 与完全相同 payload hash 决定稳定项目 ID 与幂等键。ETag/Last-Modified 只在项目持久化成功后用作下一次请求条件；304 记录空新增的成功运行，不清除旧材料。超时、429、5xx 与解析级整体失败记录脱敏分类并指数退避（上限 24 小时）；不提交新 validators，允许之后重取。逐条确定性无效写拒绝事实并继续其他项目。进程中断后租约可过期接管，已保存快照依稳定幂等键复用；每 host 至少 60 秒才允许再请求。状态、幂等命令、运行、逐条决策、ETag 检查点落在 C01 `source-library.sqlite3` 的 SQLite `user_version=2` 迁移中，更新 A12 允许表清单。运行与逐条决策追加写事件。组织与身份由登录控制台/固定本机自动化身份绑定；不可由客户端覆盖。

来源工作台增加“订阅与采集”面板：新建、草稿编辑、展示待审核/启用/暂停/限频状态、最近运行摘要与新增/更新/重复/近似/拒绝计数、查询单篇实际摘录/快照、角色化启用及“现在检查”。只展示安全 URL 和已保存材料，不执行自动发布。移动布局可用；活动错误只影响对应订阅，不能隐藏其他来源与运行记录。

## 契约与迁移

- `packages/contracts/jsonschema/content-source-collection.schema.json`
- `packages/contracts/jsonschema/content-source-library.schema.json`：来源材料方法与可选 collection provenance 向后兼容扩展。
- `modules/content_studio/source_collections_v2.sql`，SQLite `PRAGMA user_version=2`；从 v1 迁移，不修改既有快照、授权及命令/事件。C01 v1 与新库均可打开；未来 user_version 拒绝降级写入。
- 离线备份将新增 collection tables/append-only triggers 纳入固定白名单。

## allowed_paths

`modules/content_studio/source_collection.py`、`modules/content_studio/source_collections_v2.sql`、`modules/content_studio/source_library.py`、`modules/content_studio/source_import.py`、`modules/provenance/source.py`、`apps/api/main.py`、`modules/iam/domain/console_permissions.py`、`modules/operations/offline_backup.py`、`scripts/collect-content-sources.py`、`requirements.txt`、`requirements.lock`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/source-library.js`、`apps/web-console/src/assets/source-collection.js`、`apps/web-console/src/assets/source-collection.css`、`packages/contracts/jsonschema/source.schema.json`、`packages/contracts/jsonschema/content-source-library.schema.json`、`packages/contracts/jsonschema/content-source-collection.schema.json`、`tests/unit/content_studio/test_source_collection.py`、`tests/unit/content_studio/test_source_library.py`、`tests/unit/content_studio/test_source_import.py`、`tests/unit/operations/test_offline_backup.py`、`tests/unit/iam/test_console_permissions.py`、`tests/integration/test_source_collection_api.py`、`tests/integration/test_source_library_ui.py`、`tests/integration/test_workspace_navigation_ui.py`、`docs/source-collection.md`、`docs/runbooks/workflow-backup-and-restore.md`、`docs/tasks/BROWSER-C02.md`、`docs/evidence/browser-c02.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`、`docs/repo-inventory.md`。

## Given–When–Then

1. 未登记订阅/未审核订阅/只读身份 → 查阅或启用 → 未经授权的写入与抓取拒绝，且不启动外部请求。
2. RSS/Atom 公共 Feed、网页观察返回合成正文 → 到期执行一次 → 请求条件、安全检查、解析和真实材料快照各自可重放；redirect、私网、签名 URL、过大/慢响应、损坏 XML 被拒绝或退避。
3. 相同链接和相同内容重复出现 → 两次采集 → 稳定幂等、不创建重复快照而推进 last_seen/计数。链接相同正文变化 → 保留旧快照、创建新快照。
4. 相同/近似正文出现在不同 URL → 采集 → 识别 exact/near 重复，保留各自来源、材料、授权边界和人工可见候选。
5. 每 host 调用过密、单批 >50、429/5xx/超时 → 运行 → 拒绝限速或排期，指数退避，旧检查点不前进。
6. 运行中断/一个项目确定性拒绝/另一个订阅失败 → 接管或再次运行 → 已保存项按幂等恢复，逐条错误/事件保留，其他订阅独立可读。
7. C01 原授权版本、C02 订阅与运行历史 → 临时库离线备份恢复 → user_version=2、来源/材料/授权/检查点/历史和触发器保留；恢复后继续正常去重。
8. 桌面/390px 来源工作台管理订阅与阅读结果 → 编辑/审核/运营 → 正确按钮可用，安全错误、重复链接、待审材料清楚，不触发模型或发布。

## 验证

```powershell
python -m pytest tests/unit/content_studio/test_source_collection.py tests/unit/content_studio/test_source_library.py tests/unit/content_studio/test_source_import.py tests/unit/operations/test_offline_backup.py tests/integration/test_source_collection_api.py tests/integration/test_source_library_ui.py tests/integration/test_workspace_navigation_ui.py -q --tb=short
node --check apps/web-console/src/assets/source-collection.js
node --check apps/web-console/src/assets/source-library.js
node apps/web-console/scripts/build.mjs --out-dir D:/akagent/.local/browser-c02-build
python -m py_compile modules/content_studio/source_collection.py modules/content_studio/source_library.py modules/content_studio/source_import.py apps/api/main.py
```

全部 HTTP、时间、时钟和多 Worker 竞争均使用 Fake transport/clock 与临时 SQLite；不运行本机真实订阅，不访问外站或用户身份，不调用模型、发布或回复。逐项验证 C01 来源库与既有 TopicSignal 测试回归。

## 回滚

暂停 C02 :run/once 调度调用，保留 source-library.sqlite3 及 C01/C02 全部快照、订阅、last_seen、validators、运行和事件。回退前导出保留 user_version=2 库；C01 旧版不可读 v2 库，必须用同版本恢复代码先只读/核对并按迁移说明处理，不能删除 C02 表、复位 user_version 或重抓已有项目来“清理”。恢复版本失败时保持所有订阅暂停，重新部署兼容版本后再逐订阅核查。
