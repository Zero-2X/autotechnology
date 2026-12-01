# BROWSER-V01 本地验收记录

日期：2026-11-03

## 实施结果

- 增加 `technical-explainer-shots-v1` 镜头库，包含具体问题、解释、过程、对比、证据、边界和收束七种角色；每类有固定布局、标签数界限、建议时长、说明和运动意图。
- 内容计划 schema 暴露可选 `shot_type`；校验层检查角色/布局、标签数、每段 2–15 秒和 hook/close 位置。缺少类型的旧稿按布局/镜头序号确定性补齐。建议时长供编辑选择，不作为 hard rejection。
- 创作指令引用镜头库；编辑器显示角色解释、布局、标签约束和时长建议，改角色会同步布局，导出时将 `shot_type` 写入 plan 和 storyboard。
- 创作 UI 与后端默认一致：字幕驱动动态图形、45 秒、无配音。Canvas 模板 `continuous-subject-v3` 按角色调整进入、路径、扫描、边界移动与结尾收束，跨段连续混合。输出为代码原生、无音轨 MP4，没有调用生成图像或生成视频服务。
- 未改变人工审批、账号操作、发布或客服发送流程。

## 验证

- `python -m pytest tests/unit/content_studio/test_motion.py tests/unit/content_studio/test_shot_library.py tests/integration/test_shot_library_editor_ui.py -q`：9 passed。
- `python -m pytest tests/integration/test_motion_shot_library_render.py -q`：1 passed，渲染耗时约 70 秒。
- 合成导出由 Chromium/Playwright + FFmpeg 生成 45 秒竖版 MP4；ffprobe 确认仅有 video stream，1080×1920、30 fps、45 秒。模板和镜头库版本、6 类镜头元数据及 audio_present=false 均匹配。
- `node --check apps/web-console/src/assets/creative-studio-controls.js` 和 Python `py_compile`：通过。
- `python scripts/check_json_schemas.py`：`schema_errors=0`；任务卡精度：`scoped=1 precise=1 gaps=0`；registry references：`checked=157 errors=0`。
- `git diff --check`：无 whitespace error；Git 对本工作区若干既有修改提示 LF/CRLF 转换。

## 验收边界

分镜内容及其事实准确性未用真实模型评估；合成渲染仅验收媒体属性、镜头元数据与导出路径，未代替对实际字幕密度、平台转码和视觉表达的人工审片。所有数据为 synthetic fixture，不访问真实平台，不发布、不回复。
