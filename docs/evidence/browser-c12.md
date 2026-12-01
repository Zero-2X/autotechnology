# BROWSER-C12 验收证据

日期：2026-11-03。范围：本机影响追踪 SQLite/API、隔离浏览器 fixture、C11 修订历史和离线备份 fixture。没有访问真实平台、发送平台请求、发布/删除作品、调用模型或操作用户服务。

## 实现结果

- 新增 `modules/content_studio/impact_tracking.py`，在 `.local/content-impact-tracking.sqlite3` 保存更正/撤稿事件、逐次扫描快照和人工关联/处置事件。三类记录都有 SQLite append-only 约束和幂等键；事件保存来源快照 ID/hash、处置理由、操作者与 UTC 时间。
- 对一个来源快照按明确 ID 扫描：当前 `sourceRecord.library.snapshot_id`、C05 TopicBrief grounding evidence、C08 contribution `source_snapshot_ids` 和 C11 草稿修订快照。没有按相似标题、正文、URL 或模型判断建立关系。无法确认的旧稿通过工作台人工选择，并保留人工关联理由。
- 追踪器只读映射 `browser-publish-reservations.sqlite3` 和 `publish-receipts.sqlite3`。界面按原始状态展示已提交、未知、已核实等回执；已提交不当作已公开，回执状态不会触发平台查询或其它网络动作。
- 每次重扫新增一个不可变扫描快照。旧扫描已发现但后来从当前草稿/回执中消失的项目仍保留；新增项目重新待处理。草稿、目标发布回执均有终态人工处置后才标记完成。没有任何关联的事件显示“待人工关联”，不会判断为无影响。
- 增加 `source-library.js` 的“追踪影响”入口和内容工作台追踪面板。可建事件、重新扫描、人工关联旧稿、记录草稿更正/取消、平台更正/撤稿确认、保留或待复核，并可选填公开作品链接。服务端拒绝带凭据/签名参数的链接和与事件类型不符的处置结果。
- 影响 API 的读取使用 `resource:read`，写操作使用 `approval:review`。响应只复制来源摘要和必要回执字段，不复制正文、来源摘录、data URI、浏览器 profile、cookie、认证链接或原发布确认备注。
- 扩展 A12 固定离线恢复库白名单，增加 C11 `draft-revisions.sqlite3` 与 C12 `content-impact-tracking.sqlite3`，并验证两库记录可恢复。普通业务 JSON 仍不携带这两类历史库。

## 验证

- C12 服务与 API：**6 passed**，覆盖来源/TopicBrief/贡献/历史修订明确关联、相似标题不匹配、只读投递回执、敏感字段过滤、幂等冲突、重扫保留旧项、人工关联、处置终态及认证 URL 拒绝。
- C12 Playwright UI：**1 passed**，覆盖创建事件、来源库按钮预填快照、影响内容显示与 390px 无横向溢出；未调用 publish/reply 路由。
- 权限与 C11 API 回归：**53 passed**，覆盖新增角色路由边界及原草稿修订保存/审批流程。
- A12 离线恢复回归：**18 passed**，覆盖 C11/C12 SQLite 数据随恢复包往返保留。
- 总计：**78 passed**。API 测试出现 2 次既有 Starlette/AnyIO `BlockingPortal` 弃用警告；无失败。
- Python 编译、`node --check apps/web-console/src/assets/impact-tracking.js`、`git diff --check`、C12 strict task-card precision（`precise=1 gaps=0`）和 task-card registry reference（`checked=157 errors=0`）通过。Ruff 未安装，本项未运行。

## 边界

- 新建事件由操作者从来源详情或内容工作台显式启动；来源状态变化本身不会自动创建更正/撤稿事件。
- 自动链只覆盖本机保存且能按快照 ID 追溯的内容与回执。外部平台旧作品、未保存的历史数据、缺失来源关系和无法读取的数据库仍需人工发现/关联；空结果不证明没有影响。
- 处置记录是本地操作员声明，不是平台或第三方自动验证。发布更正、删除作品仍须操作者使用现有浏览器/平台流程完成；追踪没有新增平台 API 发布或删除功能。
- 单本机工作区，未部署或验证生产数据、多租户隔离、真实账号/作品覆盖率。
