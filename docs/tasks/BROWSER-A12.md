# BROWSER-A12 — 备份恢复和敏感数据边界

状态：done（本机实现、隔离恢复演练）。Owner：team/operations。依赖：BROWSER-A11。证据：docs/evidence/browser-a12.md。操作说明：docs/runbooks/workflow-backup-and-restore.md。

## 实现规格

先补强网页普通业务导出/草稿导入：服务端产生 format_version=2 的可校验业务 JSON；仅接受已知业务顶层集合，settings 用字段白名单，递归排除认证类字段和带认证信息的 URL。不读取浏览器目录、环境配置或身份库。导出可能包含正文及客服个人信息，不能宣传为匿名数据。旧 v1/裸 state 仅作为草稿交换兼容。

网页导入先完成后端验证和 revision 冲突校验，再更新本地投影。只合并未发布草稿，不删除现有集合、不覆盖审批或提交事实；新导入审批失效并进入 review。包含发布历史的数据需走完整离线恢复，不能把已发布内容降为可重新投递的新稿。viewer/editor 不可使用恢复写入口，恢复入口 owner 专属，生产沿用 A09 身份/CSRF。

新增本机离线备份 CLI：调用者必须显式声明服务/Worker 已停止，并已全局停止；按固定白名单选择业务 JSON、投递/回复/生成等 SQLite，SQLite 使用在线备份 API 捕获 WAL；JSON 任务记录仅包含恢复所需字段。绝不遍历或读取浏览器 profile、console-auth.sqlite3、.env、启动配置、原日志/截图/命令队列。备份清单记录各文件校验和、包含范围和缺项；源数据前后变化则失败，不声称在线跨库事务快照。媒体文件、后台用户和浏览器登录不在本项默认包内，恢复后需按清单重新导入/授权，明确限制。

完整恢复只写到不存在的新目录，校验清单、版本、哈希和固定路径，拒绝链接和越界，不覆盖现有工作区。用临时相邻目录准备全部结果后原子改名，失败保留目标不存在。保留原审批/投递/占位/未知回复事实，强制全局停止、自动发布/回复关闭、连续发布关闭；不启动服务、不创建账号、不执行发布。清单/校验和用于完整性检测，不构成备份来源签名或加密。

allowed_paths：modules/operations/business_backup.py、modules/operations/offline_backup.py、apps/api/main.py、modules/iam/domain/console_permissions.py、apps/web-console/src/index.html、apps/web-console/src/assets/workflow-backup.js、packages/contracts/jsonschema/workflow-business-backup.schema.json、scripts/workflow-backup.py、tests/unit/operations/test_business_backup.py、tests/unit/operations/test_offline_backup.py、tests/integration/test_business_backup_api.py、tests/integration/test_business_backup_ui.py、docs/runbooks/workflow-backup-and-restore.md、docs/evidence/browser-a12.md、docs/tasks/BROWSER-A12.md、docs/task-registry-browser.yaml、docs/browser-development-plan.md、docs/repo-inventory.md。

契约：workflow-business-backup.schema.json，format_version=2；兼容 v1/裸 state 草稿输入，无数据库迁移，新恢复目标沿用已登记 SQLite 结构。普通导入沿用服务器 state revision；完整离线恢复不是普通网页编辑授权的替代入口。

## Given–When–Then

1. 合成状态夹带嵌套 Token/密码/Cookie、认证 URL 或不可信 settings → 导出 → 字段排除，正常内容可校验还原，真实身份/Profile 不被访问。
2. 导入旧备份或审批草稿 → 合并 → 审批撤销进入 review；已有集合和受保护事实不删除；含已发布历史需离线恢复。
3. 文件损坏、哈希不符、版本未知或保存期间其他窗口更新 → 导入 → 拒绝且本地和后台数据不改变，不自动重试。
4. viewer/editor、未登录或无 CSRF → 恢复入口 → 拒绝；owner 合法导入原子保存后更新网页。
5. WAL 中存在未 checkpoint 业务数据 → 离线备份与新目录恢复 → 记录保留，未知投递/回复仍阻止重试，恢复策略强制停止。
6. 备份源变化、越界/链接路径、非白名单、目标已存在或写盘失败 → 备份/恢复 → 失败且不覆盖原目录或既有目标。

## 验证

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-A12 --strict
python -m pytest tests/unit/operations/test_business_backup.py tests/unit/operations/test_offline_backup.py tests/integration/test_business_backup_api.py tests/integration/test_business_backup_ui.py -q

只使用临时合成快照/数据库、假敏感材料哨兵和隔离浏览器进行备份、损坏、权限、冲突、恢复演练；不备份或读取真实业务/认证数据、不改变用户服务或执行真实投递。

## 回滚

保留原业务目录、备份目录、恢复清单和版本字段，先保持停止再回滚代码。新恢复目标是独立副本，可停用但不自动删除。网页恢复失败不写本地缓存。旧网页备份不能替代包含投递事实的离线包，不能因缺少回执而重发。
