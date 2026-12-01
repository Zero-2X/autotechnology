# BROWSER-V04：内置 ImageGen 任务和导入校验

状态：done。

## 实施前审计

- 内容服务为封面和分镜生成提示词，但没有 request ID；封面请求缺少状态，复制提示词不会改变任务状态，也无法判断某一图片对应哪条任务。
- 图片生成明确应由 Codex 会话内置 ImageGen 完成；工作台没有调用图像生成 API。这条边界正确，需要继续保留。
- 手动导入仅检查 MIME 前缀、12 MB 上限及浏览器能否解码；接受任意 `image/*`，不记录源/输出 hash、实际格式、原始尺寸和导入时间。
- Codex 来源由操作者选择后写入 `source`，没有区分操作者声明与可验证来源。已有工作区 manifest 的 7 个条目都有文件路径和提示词，但没有 hash、宽高、MIME 或显式模型确认字段；9 个图片文件在目录中，manifest 覆盖其中 7 个。
- 图片选入媒体槽后只保存当前平台的一份素材，不会更新对应的 ImageGen 请求。视频 assembler 将 manifest 当 allowlist，但导入前不核验文件 hash 和 manifest 尺寸/格式元数据。

## 目标

使提示词任务可追踪到导入素材，并在导入前验证图像真实格式、解码结果、尺寸和体积；为已登记工作区图片记录可复验的文件完整性信息。清晰记录来源声明、已验证的文件属性和模型确认状态，不将人工声明冒充工具侧证明。

## 实现规格

1. 每个封面/分镜 ImageGen 请求有唯一 request ID、`pending` 状态和 `codex_builtin_imagegen` 工具标记；创建请求只生成提示词，不触发 ImageGen API。模型偏好可以记录，但 `model_confirmed` 默认必须为 false。
2. 手动导入只接受可解码的 PNG/JPEG/WebP 栅格图；校验签名字节与 MIME 一致、原图 ≤12 MB、宽高正数且总像素 ≤40 MP，输出最大边 ≤1600 px 且 JPEG ≤500 KB。拒绝 SVG、GIF、伪装 MIME、超限及解码失败文件。
3. 记录原图 SHA-256、原始 MIME/字节数/宽高，及压缩图 SHA-256/MIME/字节数/宽高、导入 ID/时间、平台、对应 request ID、prompt、来源声明和模型确认状态。若无安全上下文支持 SHA-256，拒绝保存并提示以 localhost/HTTPS 打开。
4. 手动选择来源要明确记为 `operator_declared`。选择 Codex 内置 ImageGen 表示操作者声明素材来自该会话工具，不表示有独立工具证明；模型名仍未确认。自有非 AI 素材单独记录来源类别。
5. 导入后只更新同平台封面请求为 `imported`，保存素材 ID和时间；如果本素材不是已绑定请求的封面，不得错绑分镜请求。素材保存或同步失败时恢复之前图片、request 状态、审批和草稿状态。
6. 已登记 manifest 的每个图片都记录相对路径、SHA-256、实际 MIME 和像素尺寸。增加本地 manifest 校验命令；验证版本、唯一 ID、source、模型确认布尔值、相对路径 containment、文件存在/非空、hash/MIME/尺寸与磁盘内容一致。视频 assembler 在使用前重新验证条目，校验失败不生成视频。
7. 工作区图片选择器在压缩前对文件计算 SHA-256 并与 manifest 比对，再记录 `manifest_integrity_verified`；它只证明文件与登记条目一致，不证明图像生成模型或 prompt 执行来源。
8. 内容素材区显示请求状态摘要；提示词导出包含 request ID、平台、方向和状态，方便在 Codex ImageGen 与工作台之间人工交接。

## Given–When–Then

1. 给定新建内容草稿 → 生成封面/分镜提示词 → 每条请求 ID 唯一、状态为 pending、工具为 Codex 内置 ImageGen，模型确认仍为 false；没有服务端图像生成请求。
2. 给定有效 PNG/JPEG/WebP → 操作者声明来源并导入到指定平台 → 文件被解码/压缩，原图与成品 hash 和尺寸均保存，目标封面请求变为 imported，素材保留其 request ID 与来源声明。
3. 给定伪造 MIME、SVG/GIF、过大文件、超 40 MP 或无法解码内容 → 尝试导入 → 明确拒绝且不改写旧素材、请求、审批或草稿状态。
4. 给定 manifest 图片 → 选择导入 → 压缩前源 hash 与登记值一致，导入素材标注 `manifest_integrity_verified`；model_confirmed 不从缺失或错误字段推断为 true。
5. 给定 manifest 文件缺失、越界路径、内容 hash/尺寸/格式被改动或重复 ID → 执行 validator / 请求视频组装 → validator 给出具体错误，API 拒绝生成。
6. 给定图片导入保存/同步失败 → 恢复前状态 → 旧图片指针、request 状态和审批均不变；导入操作不会发布内容。

## 验证

- 纯本地单元测试：PNG/JPEG/WebP 签名识别、尺寸/MIME/字节限制、manifest 路径和 hash 属性校验、ImageGen request ID 及默认状态。
- Chromium 集成测试：有效图导入与 request 绑定、模型未确认、错误文件 fail-safe、manifest hash 不符拒绝、保存/同步失败回滚、审批失效与页面无错误。
- 运行 manifest 校验命令、schema/任务卡精度/registry 引用/语法门禁。
- 仅校验现有图片与 synthetic fixture，不生成 raster 图片、不调用图像服务、不操作平台账号。

## 验收边界

浏览器中的来源选择属于操作者声明，无法独立证明某文件确实来自 Codex ImageGen；manifest hash 仅证明文件与本地登记一致。模型/生成来源没有工具侧返回证据时继续标记未确认。请求失败时不会通过其他图像 API 降级；本任务不自动生成、审批、提交或发布素材。

## 本轮实现与验证记录

- 封面和分镜提示词均生成唯一 `imgreq-*` ID 与 `pending` 状态；请求仍仅描述 Codex 内置 ImageGen 的人工交接，不调用图像生成 API，模型确认默认 false。旧请求在首次导入绑定时获得本地兼容 ID。
- 导入只接受签名与 MIME 一致的 PNG/JPEG/WebP；原图最多 12 MB、40 MP，压缩后最长边 1600 px、JPEG 不超过 500 KB。保存原图/成品 SHA-256、格式、宽高、字节数、导入 ID/时间、目标平台、请求 ID、提示词及来源声明；无安全上下文支持 SHA-256 时拒绝保存。
- Codex 导入 UI 明确提示来源由操作者声明；自有非 AI 素材使用独立声明。manifest 导入先核对文件 SHA、MIME 和像素尺寸，再记录 `manifest_integrity_verified`；它不代表模型来源已由工具证明。
- 7 个原清单条目补全 SHA-256/MIME/尺寸；根据已有 provenance 证据将 `rag-knowledge-evaluation-cover.png` 加入清单，现有 8 项通过验证。`rag-evaluation-cover.png` 尚无来源记录，未登记为 Codex 生成资产。
- 新增 `python scripts/validate_imagegen_manifest.py`，可只读验证；`--write-metadata` 从磁盘图片字节补全 hash/MIME/尺寸。视频组装 API 在读取素材前复验清单，错误返回 `IMAGE_MANIFEST_INVALID`。
- 新增的定向回归覆盖封面/分镜请求 ID 与默认状态、PNG/JPEG/WebP 文件头和尺寸、manifest 重复 ID/越界路径/hash 篡改、导入 MIME 错配/错误签名/超 12 MB、同步失败恢复、工作区 manifest hash 导入、损坏 manifest 时 API 阻止组装。Chromium 用例验证素材 provenance 与审批失效，并断言没有平台写操作。
- 定向测试共 26 项通过，1 项既有 Starlette/AnyIO 弃用警告。Python 编译、20 个内嵌 JS 块 Node 语法检查、工作区图片选择器语法、schema 校验（0 错误）、清单校验（8 项通过）、任务卡精度和 registry 引用校验均通过。未调用图像服务或任何平台账号，也未生成 raster 图片。
