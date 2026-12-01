# BROWSER-A12 本地验收证据

日期：2026-11-02。范围：业务导入导出、离线恢复清单、SQLite/WAL、未知投递/回复和敏感文件边界。所有演练使用临时合成数据，没有读取真实认证材料、备份真实工作区或启停用户服务。

## 完成内容

- 普通导出由后台产生 v2 JSON，业务顶层和 settings 受控，排除结构化认证字段、认证 URL 及浏览器/身份/服务配置。附业务状态 SHA-256，不把校验和称为签名或加密。
- 普通导入兼容旧 v1/裸 state，只合并未发布草稿，不删除已有集合。新稿撤销审批并进入 review；审批/投递事实不能覆盖，包含发布历史则要求离线恢复。生产 owner、登录和 CSRF 校验生效。
- 网页在后台保存成功后更新本地。损坏 JSON、409、网络失败不替换本地缓存。等待已有保存或导入期间又有编辑时，保留新修改；后台可能已接受的导入明确要求刷新核对。导入不排队自动同步旧快照。
- 本机 CLI 固定选择业务状态/策略、七类已登记 SQLite 和最小 job/status/launch 恢复字段，使用 SQLite backup API 包含 WAL 中已提交数据。源变化时不提交最终目录，拒绝链接和非登记数据库表。
- 恢复校验版本、清单、路径、文件哈希及数据库完整性，拒绝路径别名、Windows 大小写冲突、重复记录和既有目标。只原子创建新目录；写盘失败不覆盖原工作区。
- 完整恢复保留审批、占位及未知投递/回复，强制全局停止、自动发布/回复和连续发布关闭，账号待重新登录；不恢复 PID 作为浏览器进程身份，不执行原命令队列。

## 可重放验证

```powershell
python -m pytest tests/unit/operations/test_business_backup.py tests/unit/operations/test_offline_backup.py tests/unit/iam/test_console_permissions.py tests/integration/test_business_backup_api.py tests/integration/test_business_backup_ui.py tests/integration/test_console_api_recovery.py tests/integration/test_console_auth_api.py tests/integration/test_console_startup.py -q
```

阶段回归 78 passed，35.11 秒。最终加强清单校验、Windows 路径别名和等待旧保存时的编辑保护，并补充 CLI 演练后：

```powershell
python -m pytest tests/unit/operations/test_business_backup.py tests/unit/operations/test_offline_backup.py tests/integration/test_business_backup_api.py tests/integration/test_business_backup_ui.py -q
```

27 passed，25.74 秒，无跳过。仅既有 Starlette/AnyIO 弃用提示。早期一次失败是测试读取 UTF-8 中文文件未指定编码，已修正并重跑；服务保存的 UTF-8 文件内容正确。

恢复演练保持 SQLite WAL 连接，验证未 checkpoint 的 reason 字段恢复；恢复后的未知发布不能再次 reserve，未知回复不能再次 claim，原审批保留。测试给合成身份/Profile 文件设置读取哨兵，创建备份未访问这些文件。当前 Windows 不允许创建普通符号链接时，链接测试使用 OS 标志注入验证拒绝分支；不声称实际创建了系统符号链接。

真实 Python CLI 子进程验证缺少 --offline 拒绝、创建与新目录恢复成功；错误输出不包含合成敏感哨兵。Chromium 执行实际网页导入函数及模块，验证 409、网络失败、损坏文件、权限、成功后的缓存更新和两个编辑竞争窗口；未访问真实平台。

Python 编译、JS 语法、网页构建通过，构建 `.local/browser-a12-build`。任务卡、计划、引用与 OpenAPI 门禁通过；原基线仍有计划内迁移缺项及 OpenAPI catalog_missing=37、反向缺项=11。收尾重建并检查代码清点和 diff 空白。

## 源文件 SHA-256

|文件|SHA-256|
|---|---|
|modules/operations/business_backup.py|a66884e155fb8349321bb442ddd92cede8787f5c962cd855d93751a5be913c1e|
|modules/operations/offline_backup.py|dbd35cee7ff155a63a58c47e55cba08ec61ea9c4ed169f2e643a23d64234cbc3|
|scripts/workflow-backup.py|fe0656f0397ae46bd2e0025e6c0c2ad8deed7f64b2408a1755cf1e2dc2a06583|
|apps/api/main.py|09aae5fe3f592fa7f8306ac2d97e1a8004503caff81aea8a2804257776bf627e|
|modules/iam/domain/console_permissions.py|3f7ccc0ab65756642cf9a5408ee537975c5a14fdd8e7e26d1090ba294929b0a5|
|apps/web-console/src/assets/workflow-backup.js|ae6d97e72145d619fd401ed684f7b31043f79bd3f354f3ed3246289770106da5|
|apps/web-console/src/index.html|69972daa07c050b88df28bd99db4ad6ba42af051c509be4431936f4fb1f7b4dc|
|packages/contracts/jsonschema/workflow-business-backup.schema.json|710e64397749e976919bf6d9393521fdfdb975b8d4a6537c0909006928ff12e5|

## 边界

恢复包不含外部媒体文件、服务配置、后台用户和浏览器登录；内嵌图片之外需单独恢复/重新导入媒体。仅覆盖登记的本机业务存储，不代替 PostgreSQL、对象存储或整机备份。业务 SQLite 保留原数据，导出仍可能含个人信息；正文手工粘贴的任意敏感信息不能靠字段过滤完全识别。包未加密，校验和不认证来源。

--offline 依赖操作者已停止所有写入的声明，前后文件校验不能证明在线跨库事务一致。完整恢复是新目录演练，不是生产切换；本次未停止真实服务、创建真实用户、重新登录或执行真实平台投递。操作步骤见 `docs/runbooks/workflow-backup-and-restore.md`。
