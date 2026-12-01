# 工作台服务装配

Owner：Foundation / 应用入口。关联：ADR-004，BROWSER-G03 前置架构整改。

## 应用入口

网页 HTTP 接口、持久化格式、平台浏览器发布路径不变。API 与 Worker 需要同版本的 `apps/workspace_services.py`、业务模块、`packages/contracts` 和 `packages/local_state`。

Python 调用方使用：

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from apps.workspace_services import create_source_library

with TemporaryDirectory() as directory:
    library = create_source_library(Path(directory) / "synthetic-sources.sqlite3")
    try:
        assert library.sources.connection is library.connection
        assert library.sources.lock is library.lock
    finally:
        library.close()
```

选题证据使用 `create_topic_grounding(briefs, library, knowledge=None)`。不传 knowledge 时由应用工厂创建；提供已有实例时沿用该实例。工厂绑定原来源库写锁，所有相关业务事实仍在原连接中处理。

直接构造领域类 `ContentSourceLibrary` 时必须传 `services=SourceLibraryServices(...)`；直接构造 `TopicGroundingService` 时必须提供知识 Port。原来依赖构造器自动发现具体服务的 Python 调用方需改用上述应用工厂。仓库内 API、脚本与测试调用方已迁移，未隐藏动态导入或安装全局服务注册器。

## 本地能力及最终发送门

`OperationsPolicyStore(..., write_json=...)`、`BrowserScheduler(..., identify_process=...)` 和 `BrowserRecovery(..., process_status=...)` 可注入本地能力。默认使用相同实现的通用本机提供者；旧 `infra.foundation.local_json` 和 `adapters.platform_browser.state` 保留兼容导出。缺少进程身份或查询权限仍返回 unknown，不能据此释放占用。

`generate_reply_draft` 的模型和输入隔离器由应用传入；遗漏时不能默认调用网络模型。队列在 exceptions 模式下遗漏质量检查组件会等待人工复核。小红书最终检查的 `open_evidence` 由 Worker 提供，每次重读持久证据，关闭时释放连接；省略组件则停止自动回复。

## 部署和回滚

本次开发没有重启运营 API 或浏览器 Worker。部署时需使用一致版本，先等待现有浏览器任务的结果及窗口状态明确，不能通过杀死未知任务或清除占位完成切换。启动仍使用现有工作流脚本，不新增平台发布 API。

本次没有业务数据库迁移或存储格式变更。回滚应回滚整组代码，保留业务状态、运营规则、占位、未知结果和媒体文件；不能只删除新共享包，或恢复旧业务数据来适配旧代码。
