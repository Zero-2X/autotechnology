# BROWSER-C02 验收证据

状态：本机实现完成；自动化与桌面 UI 使用隔离数据验证。

## 结果

- 在 C01 来源库添加 RSS/Atom 与单页观察订阅。新订阅默认为草稿，审核者启用；运营者可以显式立即检查。单次命令只处理已启用且到期的订阅，不会自行创建计划任务。
- Feed/网页内容保存为 C01 实际材料和不可变快照，记录订阅、运行、请求响应 hash 和采集时间。材料仍需 C01 材料核对和用途核验；订阅声明不会自动成为授权。
- `source-library.sqlite3` 从 `user_version=1` 迁移到 `user_version=2`，新建 7 张采集表并纳入固定离线备份清单；旧快照、材料、用途版本与命令事件不被改写。
- 同规范文章 URL、材料和元数据完全一致时跨订阅复用原快照并推进观察计数；正文变化时在同一 C01 来源下创建新快照。不同 URL 的精确/近似重复仍各自保存材料和来源，并关联旧候选供人工查看。
- 来源工作台可建档、审核启用、暂停、立即检查和查看运行明细及固定快照。一次监听器冲突在窄屏验收中被发现并修复：C01 来源库现在只处理自身表单，不再接管采集面板提交。
- Feed XML 使用 `defusedxml==0.7.1`；请求不跟随重定向、不读取 Feed 链接指向的文章，并保留原有权限、限频、响应大小和退避边界。

## 验证

任务卡中的隔离验证命令通过：

```powershell
python -m pytest tests/unit/content_studio/test_source_collection.py tests/unit/content_studio/test_source_library.py tests/unit/content_studio/test_source_import.py tests/unit/operations/test_offline_backup.py tests/unit/iam/test_console_permissions.py tests/integration/test_source_collection_api.py tests/integration/test_source_library_ui.py tests/integration/test_workspace_navigation_ui.py -q --tb=short
```

结果：108 passed，1 项 Starlette/AnyIO 弃用提示。其余检查也通过：Python `py_compile`、两个前端脚本的 `node --check`、Web Console 构建、`check_task_card_precision.py --strict`（`scoped=1 precise=1 gaps=0`）、`check_lockfiles.py`（`lockfile_errors=0`）及 `repo_inventory.py --check`。

`check_plan_consistency.py --strict-contracts` 验证 157 项计划登记与 Markdown 清单一致，同时报告仓库中其他未开工任务的计划迁移文件尚未创建。`check_openapi_contract.py` 退出码为 0；它报告已有目录与 OpenAPI 的未映射项。C02 路由是内部控制台接口，不加入公开 OpenAPI。

桌面与 390px 交互截图：

- `.local/quality-pilot/browser-c02/source-collection-desktop.png`
- `.local/quality-pilot/browser-c02/source-collection-mobile.png`

## 验收边界

网络响应、时间、身份及数据库均由 fake transport/clock、合成 Feed 和临时 SQLite 提供。没有读取真实外站或用户订阅，没有调用模型，没有创建计划任务，没有运行发布、客服回复或生产服务重启。首次生产采集仍须由工作区授权人员审核订阅，并由环境所有者自行决定是否配置计划任务。
