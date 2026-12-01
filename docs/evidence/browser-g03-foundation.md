# G03 媒体存储基础阶段证据

日期：2026-11-03。任务保持 `in_progress`，本文件不是 G03 完成验收。

后续架构前置整改已完成：严格门禁由 23 处依赖问题降为 0，2,223 个不同用例通过；见 `docs/evidence/workspace-architecture-decoupling.md`。本文件下列 93 项记录保留基础阶段范围，不能当作完整生命周期验收。

## 已实现范围

`infra/foundation/local_storage.py` 实现持久私有文件对象、SQLite 元数据、流式校验、不可变身份和幂等记录。验证重启、独立进程竞争、源文件变化、写入中断、篡改、链接/硬链接及 SQLite companion 边界。删除端口仅为底层存储能力，没有向工作台开放清理入口。

`infra/foundation/s3_storage.py` 为可选对象存储后端，依赖 `requirements-storage.txt`。配置工厂只读核验私有桶策略；不创建桶，不改 ACL 或生命周期。通过真实 boto3 对合成 loopback HTTP 服务验证条件写、checksum、版本访问和错误处理，未验证真实云端部署。

整体检查发现并修复：不能把 S3 字面值 `VersionId="null"` 当成不可变版本。读取和删除改用 ETag 条件，短期直链拒绝该版本，防止 HEAD 后对象替换时误删。相关语义见 [AWS 的暂停版本控制说明](https://docs.aws.amazon.com/AmazonS3/latest/userguide/AddingObjectstoVersionSuspendedBuckets.html)。

`modules/media/workspace_references.py` 只读收集当前稿件、历史修订、生成批次、队列、浏览器任务、来源库和固定媒体 sidecar 的引用。损坏数据、结构不完整、扫描上限或扫描期间变化均失败关闭；不扫描认证库、浏览器 profile 或凭据。已使用实际应用 store 的合成记录核对结构。

## 验证

最终基础阶段报告：`.local/quality-pilot/overall-audit-20261103/g03-fixed.xml`，**93 项通过、0 失败、0 跳过**。包含三个 `null` 版本竞争用例。早期失败报告保留，不计作通过。Windows WAL 夹具的显式连接关闭修正也包含在最终测试中。

测试使用临时文件、合成凭据和本机 HTTP fixture。没有初始化当前业务媒体库、迁移素材、访问真实云端、生成图片/视频、发布或删除现有素材。

## 仍需完成

1. 媒体目录和来源/别名/派生关系登记，接入导入、成片、修订及发布任务。
2. 引用核验与所有相关写入者协调；只读快照不能单独授权回收。
3. 清理预览、可恢复隔离、保护引用、宽限期和清除前再核验。
4. 身份/租户/版本绑定的访问入口、工作台和审计。
5. 包含媒体字节的备份、恢复及应用级验收；原 A12 备份仍不包含媒体文件。

旧视频版本、导入音频和既有浏览器发布流程继续保留。不能把基础端口完成描述为媒体生命周期已经上线。
