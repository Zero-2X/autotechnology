# BROWSER-V04 本轮实现证据

状态：done。

## 改动

- `modules/content_studio/service.py`：封面与分镜 ImageGen request 增加唯一 ID、pending 状态和 Codex 内置工具标记；依旧不调用图像生成 API，模型状态未确认。
- `apps/web-console/src/index.html`：导入前验证 PNG/JPEG/WebP 文件签名与声明 MIME、12 MB/40 MP 限制和浏览器解码；重编码为最长边 1600 px 且不超过 500 KB 的 JPEG。记录原图与成品 hash/格式/尺寸/大小、导入 ID/时间、平台、提示词/request ID 及来源声明。同步失败回滚素材、请求状态、审批和草稿数据。
- `apps/web-console/src/assets/imagegen-manifest.json`：为已登记素材增加从磁盘文件实际计算的 SHA-256、MIME、宽和高。将有来源记录的 `rag-knowledge-evaluation-cover.png` 纳入清单；无来源证据的 `rag-evaluation-cover.png` 仍不标为 Codex 生成素材。
- `modules/media/image_manifest.py`、`scripts/validate_imagegen_manifest.py`：提供 PNG/JPEG/WebP 签名与尺寸读取、manifest 字段/路径 containment/hash/格式/尺寸校验及元数据刷新命令。
- `apps/api/main.py`：图片序列视频组装前复验 manifest；清单无效返回 HTTP 409 `IMAGE_MANIFEST_INVALID`。
- `docs/tasks/BROWSER-V04.md`、`docs/browser-development-plan.md`、`docs/task-registry-browser.yaml`：记录审计、实现范围及待完成验证。

## 已执行的检查

- `python scripts/validate_imagegen_manifest.py --write-metadata`：更新 8 项登记素材。
- `python scripts/validate_imagegen_manifest.py`：`image_manifest_verified=8`。
- Python `py_compile`：新增/修改的 Python 模块编译通过。
- 提取 `index.html` 的 20 个 inline script 并运行 `node --check`：0 个语法错误；工作区图片选择器语法通过。
- `python scripts/check_json_schemas.py`：0 schema 错误。
- 定向回归：`python -m pytest tests/unit/media/test_image_manifest.py tests/unit/content_studio/test_service.py tests/integration/test_creative_quality.py::test_production_plan_keeps_scene_text_separate_from_pending_images tests/integration/test_platform_browser_api.py::test_studio_video_route_allows_only_manifest_image_assets tests/integration/test_platform_browser_api.py::test_studio_video_route_rejects_manifest_integrity_failure tests/integration/test_content_image_import_ui.py -q`：26 passed，1 项既有 Starlette/AnyIO 弃用警告。

Chromium UI 用例用合成数据验证真实页面中的文件选择、来源确认、请求绑定、MIME/签名/大小拒绝、同步失败回滚和清单素材完整性；API 用例确认缺失 manifest 文件时返回 409 并且不调用 assembler。页面只发起本地草稿状态保存和平台只读能力查询；没有平台发布/回复写请求。不调用图像服务或任何平台账号，也未生成 raster 图片。
