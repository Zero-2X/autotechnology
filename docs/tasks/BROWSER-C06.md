# BROWSER-C06 — 术语表与 Translation Memory 接入

状态：done。Owner：team/production、team/content-studio、team/web-console。依赖：BROWSER-C05、PROD-003、AGENT-CORE-005D；复用现有 `TerminologyService`、术语版本契约与生成工作台。

## 现状与目标

PROD-003 已有租户范围、追加写的术语表版本和已批准 Translation Memory；支持精确 source hash 查询、数字/代码/URL/产品名/术语保护和 Variant draft 检查。Transform 输入也可接受术语。但当前 `apps/api/main.py` 没有组合该服务或术语 API，内容生成提示没有使用当前术语版本，网页没有编辑/查看入口，QA 也没有把术语检查结果接入生成草稿。因此现有能力不能被内容团队实际使用。

C06 将现有服务接入浏览器工作流：人工创建不可变术语表版本和批准 TM 条目；生成时按目标 locale 固定当前术语版本、读取完全匹配的 TM 建议、把术语要求加入模型上下文；返回确定性保护检查结果供人工复核。禁止自动替换译文、自动批准 Variant 或触发发布。

## 范围与边界

- 保留 PROD-003 现有术语与 TM 数据模型；新增按 org/locale 列表版本能力，不改变既有内容哈希、幂等和追加写约束。
- 应用组合根为术语库提供本机持久 SQLite 存储和明确生命周期；并将该数据库纳入固定清单离线备份/恢复。
- 新增受 Console Auth 保护的内部路由：读取术语版本、人工创建术语版本、按 locale 与 source hash 获取 TM 建议、由审核者录入已批准 TM、按指定版本运行纯确定性译文检查。
- GET/建议/检查只需要 `resource:read`；创建术语版本与已批准 TM 需要 `approval:review`。org、actor、trace 来自服务端会话/请求上下文，不接受客户端伪造租户或审批者。
- 内容生成针对输出平台 locale 加载当前可用术语版本；结果固定记录实际使用的 version ID/hash、TM suggestion ID 及检查 finding。无术语版本时显式记录未配置，不阻断草稿生成。
- 对完整匹配的 Translation Memory 只提供可审阅参考，不把它自动粘贴为译文；模型输出由确定性规则检查术语、产品名、数字、代码和 URL。finding 仅标记需人工检查，不自动修订或批准。
- 设置/内容工作台提供简洁的术语版本创建、已批准 TM 录入、目标语言查看和检查结果入口；UI 不保存凭据，也不调用外部翻译平台。

## 实现规格

- `TerminologyService` 提供 org+locale 限定的版本列表/最新版本读取；版本对象仍只追加，任何旧版本修改/删除均由现有数据库触发器拒绝。
- 新 API 写请求使用 `Idempotency-Key`；服务端取 TenantContext actor/org 和 trace。检查/建议请求接受有长度上限的 source/target 文本，响应不缓存明文 source。
- 生产数据库固定在 `.local/terminology.sqlite3`，连接启用跨请求线程安全与服务级写锁；仅服务创建的连接由应用 lifespan 关闭。测试可注入临时连接。
- 内容生成按 locale 解析最新术语版本；提示中明确目标译法和产品名必须保留，TM 是审核过的参考材料且不构成自动译文。输出中记录版本引用与规则 finding，不写回术语库。
- 各 locale 的规则检查只比较对应语言变体；源文本缺失或术语版本不存在时返回清晰的未检查原因，不伪造 pass。
- 术语管理页面默认折叠/独立区域，避免改动现有生成和发布流程。手机宽度下表单和 finding 可读。

## 数据与契约

- 复用 `terminology-version.schema.json`、`translation-memory-entry.schema.json` 和现有 `production_terminology_*` 表。
- 离线备份清单增加 `terminology.sqlite3` 与其精确允许表；身份、会话、cookie、密钥仍不可备份。
- 生成响应只保存 glossary version ID/hash、TM IDs、locale 与结构化 issues；不得将 TM 原文建议复制进审计元数据或发布记录。

## Given–When–Then

1. 审核者为 `en-US` 创建术语版本 → 相同幂等命令重试返回同一版本 → 新版本递增、内容 hash 固定、旧版本不可修改。
2. 编辑身份尝试创建术语或已批准 TM → 服务端拒绝；审核者写入后仅同一 org、locale、精确 source hash 能读取该建议。
3. 生成双语草稿 → 中文/英文平台分别引用正确 locale 的固定术语版本和精确 TM 建议 → 输出记录使用版本并显示确定性 finding；没有可用术语时仍可生成并标记未配置。
4. 译文遗漏优选术语、产品名、数字、代码或 URL → 检查返回对应平台/locale 的结构化 finding → 草稿仍为待人工审核，系统不自动改写或批准。
5. 外租户、错误 locale、错误 hash、超长文本或未授权请求 → 不泄漏 TM 条目、不创建版本、不调用模型。
6. 备份 `terminology.sqlite3` 后恢复 → glossary 版本、TM 建议、幂等命令记录可用；未登记表仍被离线备份拒绝。
7. 桌面与 390px 工作台 → 可创建术语版本、录入已批准 TM、查看建议与 finding，无横向溢出；不用外部翻译服务、不触发发布。

## 验证

- 单元测试：版本递增/不可变、幂等、租户/locale 隔离、source hash 命中、保护规则、未配置状态。
- API 测试：身份权限、服务端 org/actor、建议与检查、生成提示及响应映射；模型使用固定 stub，不访问真实服务。
- 离线备份恢复：验证术语数据库精确 allowlist 和记录恢复。
- Playwright：管理与 generation finding 桌面/390px 截图；检查没有外站翻译或发布调用。
- 前端 `node --check`，并运行 `scripts/check_task_card_precision.py --strict --task BROWSER-C06 --registry docs/task-registry-browser.yaml`。

## 实施与验收结果

已完成本机持久术语数据库、审核权限 API、locale 版本列表、生成提示上下文、精确 TM 参考、确定性译文 finding、设置页工作台和离线备份 allowlist。生成开始时固定 locale 对应的版本；超过 10,000 字符的来源不参与 TM 哈希匹配或规则检查，并明确标为未检查。TM 原文只进入模型参考上下文，响应/审计只保存建议 ID；finding 只显示给审核者，不自动改写、批准或发布。

桌面与 390px 浏览器 UI 可查看术语、创建版本、录入已批准翻译、查找精确建议和运行检查；两种宽度均无横向溢出，截图见 `docs/evidence/browser-c06.md`。专项回归为 72 passed、1 个 Starlette/AnyIO 弃用警告；Python 编译、前端语法、任务卡精度与任务注册 JSON 校验通过。扩展回归另有两项小红书浏览器端点测试失败：其测试替身没有接收现有 `on_prepared` 参数；不属于 C06 路由，详见验收证据。

实现、权限和复现命令详见 `docs/runbooks/terminology-workflow.md` 与 `docs/evidence/browser-c06.md`。验收使用临时 SQLite、合成文本和本地 Playwright 路由；未调用真实翻译服务、发布平台或生产账号。

## allowed_paths

`modules/production/terminology.py`、`apps/api/main.py`、`modules/iam/domain/console_permissions.py`、`modules/operations/offline_backup.py`、`apps/web-console/src/index.html`、`apps/web-console/src/assets/terminology-workbench.js`、`apps/web-console/src/assets/terminology-workbench.css`、`apps/web-console/src/assets/studio-generation-jobs.js`、`packages/contracts/jsonschema/terminology-version.schema.json`、`tests/unit/production/test_terminology.py`、`tests/unit/iam/test_console_permissions.py`、`tests/unit/operations/test_offline_backup.py`、`tests/integration/test_terminology_api.py`、`tests/integration/test_terminology_ui.py`、`tests/integration/test_content_studio_terminology.py`、`docs/runbooks/terminology-workflow.md`、`docs/tasks/BROWSER-C06.md`、`docs/evidence/browser-c06.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`、`docs/repo-inventory.md`。
