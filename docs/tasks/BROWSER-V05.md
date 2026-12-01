# BROWSER-V05：媒体技术质检

状态：done。

## 实施前审计

- `modules/media/media_qa_service.py` 已有针对持久化 RenderJob 的 MEDIA-005A QA：支持注入式 `MediaProbePort`，核验视频/音频配置、字幕时间轴、私有存储字节数与 SHA-256，并以 needs_review 表达探测/存储不确定性。
- 当前内容工作室另有两条本地成片链：`modules/content_studio/motion.py` → `scripts/render-motion-video.py` 的 Canvas 动态图形，以及 `modules/content_studio/video.py` 的 FFmpeg 图片序列。两条链都保存成片 provenance，但没有将 ffprobe 实际结果与预期配置做统一比对。
- 动态成片记录含输出 hash；图片序列记录含宽高、帧率、目标时长和音轨声明，但未记录最终文件 hash/大小或实际探测结果。
- V01–V03 曾在专门的渲染集成测试里临时调用 ffprobe；该验证不进入每次导出记录，也没有覆盖图片序列生产函数。
- 本项聚焦生成后的本地 MP4 及其 provenance。MEDIA-005A 的领域服务保持原样；不改浏览器发布、账号操作或平台 API。

## 目标

每次内容工作室视频导出后，对真实 MP4 做一次确定性技术检查，并将期望值、探测值、结果、文件大小与 SHA-256 写入该版本的 provenance。遇到缺失的探测器或无法解析的媒体时明确标为 needs_review；实际属性不符时给出稳定失败项，不能将仅有预设值的成片元数据表述成已验证。

## 实现规格

1. 新增可复用的本地 MP4 技术质检模块；调用 ffprobe 可执行文件，支持显式路径/环境配置及 PATH 查找，并对不可用、超时和非零退出做可读但不泄漏进程输出的结果。
2. 核验文件存在且非空、MP4 容器、恰好一个视频流、H.264/yuv420p、目标画幅、帧率、时长（容差最多 0.25 秒）、声明的音轨数量与可读性；记录实际大小、SHA-256、探测版本和稳定 finding code。期望输出 hash 存在时必须相等。
3. 图片序列和 Canvas 动态图形导出都调用同一质检器，并把 `technical_qa` 报告以及最终文件大小/hash写入各自 provenance；图片序列复用相同版本 ID/追加式保留规则。
4. 工作台的图片序列组装结果应能看见通过、失败或待人工复核状态及关键探测值；失败不能悄悄挂到草稿视频素材指针上。不得把 QA 结果当内容事实、字幕翻译或视觉美学背书。
5. 缺少 ffprobe 时导出仍可保存为待复核报告，不伪造通过；deterministic mismatch 返回失败。QA 不触发重试、审批、提交或平台发布。

## Given–When–Then

1. 给定尺寸/时长/编码/音轨都符合预期的本地 MP4 → 两种导出链任一完成 → 版本记录含 passed 报告、实际文件 hash/大小和探测属性。
2. 给定损坏/截断 MP4、意外音轨、画幅/帧率/时长/编码不符或输出 hash 变化 → 运行检查 → 报告 failed，列出稳定 finding code，不得标记为通过。
3. 给定 ffprobe 缺失、超时或无法解析 JSON → 运行检查 → 报告 needs_review，保留人工查看素材的路径且不编造实际属性。
4. 给定图片序列组装 API 返回 technical_qa=failed → 工作台 → 显示失败摘要且不把该素材挂到草稿；通过或 needs_review 时显示真实状态与关键参数。
5. 任一 QA 报告产生或失败 → 浏览器发布任务、账号状态、平台写操作和审批状态均不被调用或修改。

## 验证

- 单元测试覆盖成功 probe、字段缺失、各项失配、文件 hash、错误 JSON、执行失败、超时与找不到 ffprobe；验证 finding code/status 稳定。
- FFmpeg/ffprobe 本地集成：合成一段静音视频与一段带音轨视频，验证横/竖画幅、帧率、时长和音轨；对畸形文件确认失败/待复核边界。
- Canvas 45 秒渲染 smoke test 追加真实 technical_qa 断言；图片序列 API/UI 覆盖 QA 报告显示及失败不更新素材指针。
- 运行相关 Python/Node 语法、schema、task-card precision、registry reference 和 `git diff --check`。
- 全程只使用合成素材和本地 ffmpeg/ffprobe；不调用外部媒体服务，不访问真实平台、不使用平台发布 API、不执行账号写操作。

## 验收边界

本项只证明可确定的封装/编码/时长/帧率/画幅/音轨/文件完整性，不判断画面是否好看、字幕是否正确、技术陈述是否真实、压缩后平台是否接受。媒体 QA 对平台发布保持独立，不触发或替代人工内容审核；未知结果保持待人工复核。

## 实际完成与验证

- 新增 `modules/content_studio/video_qa.py`：从显式路径、`FFPROBE_EXECUTABLE`、FFmpeg 同目录或 PATH 解析探测器；报告包含探测器版本、容器、视频编码/像素格式、画幅、帧率、时长、音轨、实际文件大小和 SHA-256。稳定区分确定性失败与缺少/超时/无法启动探测器时的 needs_review；不记录原始 stdout/stderr。
- 图片序列与 Canvas 动态图形导出都将 `technical_qa`、`output_size_bytes`、`output_sha256` 写入版本 provenance。工作台展示关键技术结果；failed 报告不会追加到 `video_versions`，不会改变当前素材指针。needs_review 可保留成片并显式提示人工检查。
- 真实 Canvas 探测发现旧 JPEG 输入输出 `yuvj420p`，与期望 `yuv420p` 不符。渲染命令现将全范围输入转换为电视范围 `yuv420p`，缓存版本升为 v2 使旧编码片段失效；45 秒样本重新渲染并通过检查。
- `python -m pytest tests/unit/content_studio/test_video_qa.py tests/unit/content_studio/test_video.py tests/unit/content_studio/test_audio.py tests/unit/content_studio/test_motion.py tests/integration/test_content_studio_video_qa.py tests/integration/test_shot_library_editor_ui.py tests/integration/test_platform_browser_api.py::test_studio_video_route_allows_only_manifest_image_assets tests/integration/test_platform_browser_api.py::test_studio_video_route_rejects_manifest_integrity_failure -q` — 28 passed，1 项既有 Starlette/AnyIO 弃用警告。
- `python -m pytest tests/integration/test_content_image_import_ui.py tests/integration/test_shot_library_editor_ui.py -q` — 2 passed；覆盖直接视频素材选择时技术质检失败不填入草稿路径。与前一命令中的编辑器用例有 1 项重叠。
- `python -m pytest tests/integration/test_motion_shot_library_render.py tests/integration/test_motion_scene_cache.py -q` — 2 passed；包括实际 45 秒 Canvas MP4 探测和缓存回归。
- 汇总去重后 31 项定向测试通过。任务卡精度 `scoped=1 precise=1 gaps=0`、JSON Schema `schema_errors=0`、ImageGen manifest `verified=8`、通用 registry refs `checked=157 errors=0`；相关 Python compileall 与前端 JS syntax 通过。
- 不确定 probe 结果维持人工复核；未评估视觉美学、字幕/翻译事实、技术内容真实性或平台转码。没有改动平台发布 API/操作，没有连接真实账号或执行平台写操作。
