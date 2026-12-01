# BROWSER-C03 双向选题池验收

日期：2026-11-03。类型：本地实现、合成数据与隔离浏览器验收。范围卡：`docs/tasks/BROWSER-C03.md`。

## 已完成

- 将 C01 来源库从 v2 连续迁移到 `user_version=3`，新增主题系列、固定快照候选、幂等命令和追加写审计事件四张表；离线备份白名单扩至 26 张表。
- 新增 `TopicPoolService` 和内部 API。候选绑定当前来源快照 ID/hash、人工选择的来源地区与目标语言、原创切入角度；服务端执行组织隔离、幂等、revision 冲突、方向约束、材料/权利当前状态检查和软归档。
- 来源工作台展示中文→英文、英文→中文两侧候选和系列覆盖状态，支持建改系列、筛选、人工添加候选、填写归档原因及打开固定快照。地区与目标语言均须显式选择。
- 增加契约、权限规则、操作说明、迁移/恢复说明和隔离验收用例。

## 验证结果

```text
python -m pytest tests/unit/topic/test_pool.py tests/unit/content_studio/test_source_library.py tests/unit/content_studio/test_source_collection.py tests/unit/operations/test_offline_backup.py tests/unit/iam/test_console_permissions.py tests/integration/test_topic_pool_api.py tests/integration/test_topic_pool_ui.py -q --tb=short
104 passed, 1 warning

node --check apps/web-console/src/assets/topic-pool.js
passed

node apps/web-console/scripts/build.mjs --out-dir D:/akagent/.local/browser-c03-build
built web-console to D:\akagent\.local\browser-c03-build

python -m py_compile modules/topic/pool.py modules/content_studio/source_library.py apps/api/main.py tests/integration/test_topic_pool_api.py tests/integration/test_topic_pool_ui.py
passed

python scripts/check_task_card_precision.py --registry docs/task-registry-browser.yaml --task BROWSER-C03 --strict
scoped=1 precise=1 gaps=0
```

隔离 UI 覆盖系列创建、两种语言方向、地区/目标语言的显式选择、权利状态显示、候选软归档、固定快照打开，以及 1440px 和 390px 下无横向溢出。截图：`.local/quality-pilot/browser-c03/topic-pool-desktop.png`、`.local/quality-pilot/browser-c03/topic-pool-mobile.png`。

唯一测试警告来自 Starlette/TestClient 对 anyio alias 的弃用提示；测试全部通过。测试使用临时 SQLite 和本地浏览器合成响应，没有读取真实订阅、访问外站、调用模型/翻译、创建发布任务、调用平台 API 或执行发布/客服回复。

## 后续边界

主题关系已可供后续 C04 选题评估消费；本项没有自动打分、翻译、生成正文、确认转载或商业授权，也没有真实来源采集或生产恢复演练。真实账号、来源授权和上线运行仍须按既有人工审核与发布控制处理。
