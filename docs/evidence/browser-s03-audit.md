# BROWSER-S03 审计记录：对话上下文与账号隔离

状态：done。本机实现、服务/API/Worker 定向回归和隔离 UI 验收完成。验收日期：2026-11-03。没有操作真实账号、平台消息或平台发布接口。S04 放权与 S05 人工回查继续独立验收。

## 结论与验收范围

回复生成现在固定到唯一、有效的账号及服务器保存的会话；历史只作为不可信的对话连续性材料，事实继续来自 S02 有效 KnowledgeCore/Evidence。人工导入按账号、平台、渠道和稳定会话 ID 追加；没有会话 ID 时保持独立。只有明确确认已发送的回复进入 assistant 历史。

本轮不是对“项目没有任何 bug”的保证。它完成 S03 的明确边界检查，并覆盖知识、权限、Worker、工作区状态和 UI 邻接回归；真实平台页面结构、会话 ID 的含义及实际送达不在本地合成服务验收内。

## 检查发现及修复

|发现|修复与可观察结果|
|---|---|
|明确账号 ID 可能回退显示名称；重复 ID、稳定别名和平台冲突检查不一致|前后端只对旧名称做唯一迁移；显式 ID 不按名称猜测，冲突/重复/演示账号不可生成，旧线程平台不被迁移改写|
|空值/数字 thread ID 可能进入预览；带空格 ID 解析后仍按原值查找|只要请求带 thread_id 就进入严格线程路径；拒绝空值和错误类型，统一使用规范化 ID|
|当前问题被强制转字符串；最新历史事件与当前消息 ID 不一致|检查消息类型、长度、最新用户事件和消息 ID 一致性；异常历史失败关闭|
|生成期间后台消息、接管、账号、知识或证据改变，仍可能签发旧授权|模型返回后重读持久状态，比较线程上下文哈希并复核当前 Core/知识；变化或重读失败时不返回回复及授权；其他账号线程更新不误伤当前请求|
|导入后立即生成时记录尚未保存；保存响应替换 state 后仍写入旧对象|生成前等待同步成功，只发送 thread/account ID；响应写入当前 state 的唯一线程，保存失败时不发起模型请求|
|重复点击和迟到结果覆盖新问题、接管、知识变更或手工编辑|按线程限制一个在途请求；返回时核对线程、账号知识和编辑内容，变化后丢弃；后台线程结果不重建另一线程草稿及接管表单|
|XHS 任务结果只按消息 ID 查找，两个账号同 ID 时可能改错记录|同时核对账号、平台、内部线程、当前消息、风险、回复和处理状态；不把提交结果当成已发送历史|
|重复消息/会话用 find 静默选首项；同毫秒导入内部 ID 可能碰撞|消息按账号/平台隔离，多重匹配要求人工核对；同会话键也拒绝多重匹配；内部线程使用随机唯一 ID，外部 ID 仍由人工提供|
|按钮刷新把首条历史 assistant 标签改成当前草稿状态|移除重复标签改写；已确认历史持续显示“已由你确认发送”，追加新问题后保持该标签|

## 实现边界

- `modules/support/context.py`：拒绝账号缺失/冲突、线程重复、已处理/转人工重放和格式异常；历史最多最近 10 条、每条 2,000 字符、合计 8,000 字符，仅接收人工确认来源的 assistant 历史。
- `apps/api/main.py`：忽略客户端 message/history/risk，按服务器线程恢复问题和历史；生成结束后复核线程和知识版本，再进入既有授权签发逻辑。
- `apps/web-console/src/index.html`：统一账号归属、导入键、连续时间线、人工确认记录、同步与异步结果保护；XHS 既有任务结果写回增加归属验证，没有改变平台发送方式。
- `apps/web-console/src/assets/xhs-inbox-controls.js`：按稳定账号和平台去重，检查历史消息 ID，拒绝多重匹配；扫描仍是原有单次范围。
- `modules/support/reply_service.py`：沿用已有服务端有限历史和事实来源分离；未增加外部消息读取。

## 最终测试证据

|报告（位于 `.local/quality-pilot/`）|本次运行结果|
|---|---|
|`browser-s03-support-regression.xml`|80 passed：客服单元、账号上下文、回复质量、Knowledge/Evidence API、抖音 Worker|
|`browser-s03-context-api-final.xml`|40 passed：25 项线程服务边界和 15 项 API，包括生成期间 7 类变更|
|`browser-s03-ui.xml`|16 passed：初始页面专项及导入纯逻辑|
|`browser-s03-background-final.xml`|3 passed：后台结果、其他账号未保存编辑/接管表单和结果归属|
|`browser-s03-timeline-final.xml`|1 passed：人工确认、追加消息、历史标签、桌面/移动截图|
|`browser-s03-job-results.xml`|4 passed：合成浏览器任务填入/提交结果，同消息 ID 跨账号及迟到结果|
|`browser-s03-workspace-regression.xml`|42 passed：导航、无障碍、近期入口、状态同步/备份、S02 知识设置 UI|

报告有重叠，186 次执行去重后为 **158 个不同用例，全部最终通过**；没有把重跑计为新增覆盖。汇总：`.local/quality-pilot/browser-s03-verification.json`。页面请求全部由测试服务拦截，账号和内容均为合成数据。

初次线程服务用例暴露显式 ID 按名称回退，已修复。新增 UI 用例调试中还修正了测试入口应打开“人工处理”、测试汇总需允许初始空收件箱、标签断言应使用已有“已由你确认发送”文案；相应用例最终复验通过，没有以放宽产品边界或更新视觉基线消除失败。

## 视觉、构建与静态检查

- 最终视觉：`.local/quality-pilot/browser-s03-visuals-final/report.json`，24 个固定场景全部通过，changed_pixels 均为 0；没有更新基线。
- 专项时间线截图：`.local/quality-pilot/browser-s03-ui/timeline-desktop.png` 和 `timeline-mobile.png`；1440px 与 390px 页面已目视检查。确认历史标签正确、消息顺序保留、移动页无横向溢出。
- Node 语法：44 个外部脚本及 17 个有效 inline 脚本，共 61 个通过。
- Python：7 个本轮相关文件 AST 解析通过；没有声称运行未安装的 lint 工具。
- 网页构建：`node apps/web-console/scripts/build.mjs --out-dir D:/akagent/.local/quality-pilot/browser-s03-build-final` 通过。
- S03 task precision：`scoped=1 precise=1 gaps=0`；原任务卡引用检查 `checked=157 errors=0`；浏览器 registry JSON、引用存在性及相关 `git diff --check` 通过。

补充：一次临时关闭 Git 换行转换的检查把现有 CRLF 整文件误报为行尾空白；按仓库正常配置重跑 `git diff --check` 返回 0，没有为此修改 Git 配置或批量转换文件。新增未跟踪文件另做行尾空白检查。

## 后续边界

没有新增平台发布 API，没有购买/生成账号，没有操作真实浏览器发送。没有把人工登记当成平台送达回执。真实平台 ID 稳定性、页面唯一控件、账号授权及发送防重放仍按 S04/S05 和既有低频试点规则单独验收；整个开发清单尚未完成。
