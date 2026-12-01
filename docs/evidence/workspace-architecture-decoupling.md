# 工作台架构依赖整改

日期：2026-11-03。关联：整体检查、ADR-004、BROWSER-G03 前置工作。G03 整体仍为 `in_progress`。

## 最终结构

原 23 处跨模块/adapter/infra 直接依赖已从业务模块移除。`scripts/check_architecture.py` 严格检查为 0 错误。检查器、v1/v2 两份规则的哈希与整改前相同，没有白名单、动态服务发现或跳过负例。对照记录：`.local/quality-pilot/architecture-decoupling-20261103/strict-rules-unchanged.json`。

- 私有文件备份和媒体引用扫描使用同一不可变持久化契约。13 个库的表集合及内容指纹与原实现一致，清单没有新增认证库或清理授权。
- 浏览器纯状态合并、工作区身份、locale 和稳定错误类型成为公开共享契约；原入口保留兼容导出。`packages/local_state` 只承载通用文件锁、原子替换和进程身份查询。
- Policy、容量调度、恢复、队列质量检查、回复模型、输入隔离器及最终证据读取使用显式 Port。API/Worker 提供实际组件，未配置必要组件不能默认授权发布或回复。
- `apps/workspace_services.py` 装配来源、权利、知识和选题服务。原连接、RLock 和初始化顺序保留；领域类不再构造其他模块实现。仓库内 15 个脚本/测试文件的 Python 装配调用已迁移，HTTP 接口与数据格式不变。

Python 类的构造方式有明确调整：直接构造来源库需要 `services`，直接构造选题证据服务需要知识 Port。常规调用改用应用工厂；详见 `docs/runbooks/workspace-service-composition.md`。不能把这项内部接口调整描述成所有 Python 调用方式均未变化。

## 验证记录

证据目录：`.local/quality-pilot/architecture-decoupling-20261103`。阶段测试均为合成数据；较大范围回归在独立源码副本、清除凭据的子进程和非 loopback TCP 被拒绝的环境中运行。

- `primitives.xml`：196 项通过，覆盖备份恢复、当前媒体引用、并发资源池、浏览器恢复、PID 重用/权限未知、JSON 保存故障和 locale。
- `api-workers.xml`：中间版本的 166 项 API/Worker 联合回归通过；它早于最终来源库装配调整，不能单独作为最终组合的验收证据。
- `composition-initial.xml`：最终组合的 45 项专项通过，含实际 SQLite 来源库、选题和连接/锁一致性。
- `final-non-ui.xml`：2,223 项较大范围回归，初次为 2,222 通过、1 项测试路径断言失败。包含所有 unit、contract、accessibility 及所选非 UI integration；具体选择保存在 `final-test-selection.json`。未选全部 UI、真实 PostgreSQL 和未改动的耗时视频渲染验收。
- `final-focused.xml`：修正测试路径，并复验最终契约/装配、来源库、选题、清点和严格架构门禁，58 项通过；此前失败的当前树架构检查和整体 smoke 均通过。

按 classname/name 对阶段及最终报告去重，**2,223 个不同用例全部通过，0 失败、0 跳过**。这是较大范围回归加最终定向复验，不是一份全量含 UI 的新报告；统计和来源在 `verification.json`。原失败报告保留，不计作通过，不累加重复执行次数。唯一警告为既有 AnyIO BlockingPortal 弃用提示。

923 个 Python 文件 AST、契约 schema 及 G03 任务卡精度检查通过。业务 `operations-policy.json` 与 `workflow-state.json` 前后 SHA-256 一致，记录在 `verification.json`。根工作区没有运行素材迁移、备份恢复或自动发送。

较大范围回归发现目录剪枝测试误把外层临时路径中的 `.local` 也判为违规。已复现并改为判断相对路径；禁止进入私有和依赖目录的枚举断言保留。`pruning-before.xml` 保留失败，`pruning-fixed.xml` 的 6 项复测通过。生产清点工具未因这个测试错误而放宽过滤。

本轮没有重新运行全部视觉用例或真实 PostgreSQL 验收，没有改前端代码、业务数据库格式或平台发布方式，也没有运行真实云端存储验收。

## 后续范围

本次完成架构前置整改，G03 的媒体登记、引用写入协调、可恢复隔离、权限入口、工作台和媒体字节备份仍需继续开发。旧视频和导入音频保护、Codex 内置 ImageGen 来源规则及浏览器发布要求继续保留。
