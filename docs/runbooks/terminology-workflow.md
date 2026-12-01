# 术语表与翻译记忆工作流

## 适用范围

工作台为每个控制台组织和目标语言保存不可变术语版本，以及人工确认过的翻译记忆。当前工作台支持 `zh-CN` 与 `en-US`。记录只用于起草提示和确定性检查；它不代表译文已通过事实、版权或发布审批。

## 建立术语版本

1. 由审核身份打开“连接与设置”中的“术语与翻译记忆”。
2. 选择目标语言，逐行填写 `source => target`；产品名按每行一个填写。
3. 创建后核对语言、版本号、版本 ID 和内容 hash。术语版本只追加，发现错误时创建下一版本，不修改历史记录。
4. 双语内容分别维护中文和英文版本。锁定产品名会保留原名，不会翻译或自动校正品牌写法。

## 审核并录入 Translation Memory

1. 对来源文本与目标文本进行人工核对，包括事实、数字、代码、URL、上下文和授权范围。
2. 由审核身份录入已批准翻译。系统只保存来源文本的 SHA-256，不保存来源原文；目标文本与批准者 ID 会作为追加记录保存。
3. 建议查询要求组织、目标语言和来源全文 hash 完全匹配。修改空格或标点会形成不同 hash；系统不做模糊匹配。
4. 模型只会把精确匹配记录作为参考材料，不会将它直接粘贴成译文。生成记录保存建议 ID，不复制 TM 原文。

## 生成与人工复核

- 生成前按每个平台实际输出语言读取最新术语版本，并在一次生成开始时固定版本 ID/hash。中英双语平台分别读取对应 locale。
- 可用来源文本长度不超过 10,000 字符时才执行 TM 精确查询和规则检查；更长文本会在结果中标为 `source_text_too_long`，避免把截断文本误当作原文 hash。
- 规则检查比较产品名、优选术语、数字、代码片段和 URL。检查结果显示在草稿详情中；finding 只提示人工核查，不触发自动改稿、批准或发布。
- 如果没有该 locale 的术语版本，草稿仍可生成，结果会标明 `not_configured`。缺少来源文本时会标明 `not_checked`。
- 术语检查不能证明译文语义准确，也不能替代事实、版权、受众语气与平台长度审核。

## 权限和数据恢复

- 查看版本、查询精确建议和运行规则检查需要 `resource:read`。
- 创建术语版本和录入已批准翻译需要 `approval:review`。组织、操作者和 trace 由服务端会话/请求上下文绑定，客户端 body 不可指定审批者或组织。
- 本机数据库为 `.local/terminology.sqlite3`。停止 API 服务后，使用已有离线备份工具创建/恢复快照。备份器只接受固定的三个术语/TM 表；身份、会话、cookie、密钥和平台浏览器资料不进入该数据库备份。

## 本地验收

```powershell
python -m pytest -q tests/unit/production/test_terminology.py tests/unit/iam/test_console_permissions.py tests/unit/operations/test_offline_backup.py tests/integration/test_terminology_api.py tests/integration/test_content_studio_terminology.py tests/integration/test_terminology_ui.py
node --check apps/web-console/src/assets/terminology-workbench.js
```
