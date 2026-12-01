# BROWSER-V05 验收证据：媒体技术质检

状态：done（本机代码、合成媒体和隔离浏览器 fixture 验收）。

## 范围

- 图片序列与 Canvas 动态图形 MP4 导出后的本地技术检查。
- Provenance 保存 `technical_qa`、探测版本、实际文件大小及 SHA-256。
- 工作台呈现质检状态；确定性失败时不把该视频追加为当前草稿素材。
- 不更改平台发布 API、平台浏览器操作、账号或人工审批流程。

## 主要实现

- `modules/content_studio/video_qa.py` 新增可复用的 ffprobe resolver 和报告生成器。验证 MP4 容器、恰好一个视频流、H.264/yuv420p、宽高、帧率、时长（±0.25 秒）、音轨数量/可读字段/AAC 编码、实际文件大小和 SHA-256。
- 探测器无法定位、启动失败或超时会标记 `needs_review`；解析失败、媒体不完整或实际配置不符会标记 `failed`。原始 ffprobe stdout/stderr 不进入 provenance。
- `modules/content_studio/video.py` 和 `modules/content_studio/motion.py` 将探测结果以及成品大小/hash写入各自版本 provenance。版本记录仍追加保存。
- `creative-studio-controls.js` 展示 QA 状态与关键值；技术质检失败时不追加视频版本、不移动当前视频素材指针。内容素材面板也不把失败视频路径填入草稿。
- 45 秒 Canvas 样本曾实际输出 `yuvj420p`。渲染器现在把 MJPEG 全范围颜色转换到电视范围 `yuv420p`；motion scene cache 版本从 v1 升到 v2，避免继续复用旧编码段。

## 验证

- 单元、API、浏览器工作台和图片序列真实媒体测试：28 passed，1 项既有 Starlette/AnyIO 弃用警告。
- ImageGen 导入 UI 与视频素材失败门禁：2 passed；与上一组共享 1 项 UI 用例。
- Canvas 45 秒渲染及镜头缓存回归：2 passed。ffprobe 实际确认 1080×1920、30 fps、45 秒、H.264/yuv420p、无音轨，输出哈希匹配 provenance。
- 去重后共 31 项定向测试通过；JSON Schema 0 错误，ImageGen manifest 8 项通过，任务卡精度 1/1，registry refs 157 项通过，相关 Python 编译和 JavaScript 语法检查通过。
- 图片序列真实 FFmpeg 样本覆盖竖版静音与横版 AAC 音轨；两类 MP4 均通过实际 ffprobe 检查。

## 边界

- 只验证可确定的媒体封装与技术属性，不判断视觉美学、事实准确性、字幕翻译质量或目标平台转码结果。
- 缺少 ffprobe 时需人工核对；`needs_review` 不是通过。失败文件保留在本机生成目录以供检查，但不会通过工作台成为当前草稿素材。
- 仅本机 FFmpeg/ffprobe、合成素材和隔离浏览器 fixture；没有访问真实账号、发布或回复，也没有调用平台 API。
