# BROWSER-V02 verification evidence

Date: 2026-11-03

## Scope

Implemented optional Chinese/English motion subtitles, locale pairing, operator-controlled landscape/portrait export, and safe Canvas typography. Existing human review, approval, and browser publishing gates remain in place. All test content was synthetic; no external platform, account, or publishing action was used.

## Behavior verified

- Single-language remains the default. The bilingual option is limited to motion graphics, is passed through the generation command, and creates editable secondary headline/caption fields.
- Backend plan validation requires paired secondary text for every scene, verifies supported opposite locales (`zh-CN`/`en-US`), and enforces bounded text. Image-sequence assembly validates corresponding caption arrays and locale pairs.
- The visible orientation selector defaults to landscape for YouTube and portrait for short-video platforms, can be overridden, and is sent by both motion and image-sequence assembly paths. Export records the selected orientation, dimensions, and template version.
- Canvas v4 displays both locales in distinct safe-area blocks for 1080×1920 and 1920×1080. Browser verification checks that representative English words remain whole during line wrapping. The main subject stays in its central motion area.
- Local video output is marked silent for motion graphics. Existing source/asset allowlisting and manual review gates were unchanged.

## Verification

- `python -m pytest tests/unit/content_studio/test_motion.py tests/unit/content_studio/test_shot_library.py tests/unit/content_studio/test_video.py tests/integration/test_shot_library_editor_ui.py tests/integration/test_bilingual_motion_canvas.py tests/integration/test_platform_browser_api.py::test_studio_video_route_allows_only_manifest_image_assets -q` — 16 passed, 1 existing AnyIO deprecation warning; API forwarding assertions cover secondary captions and both locales.
- `python -m pytest tests/integration/test_motion_shot_library_render.py -q` — 1 passed; produced a 45-second bilingual Canvas MP4. ffprobe assertions confirm 1080×1920, 30 fps, and no audio stream; renderer metadata carries both locales, secondary captions, shot roles, and `continuous-subject-v4`.
- `node --check` on the modified editor/generation JavaScript and `py_compile` on modified Python modules/tests — passed.
- `python scripts/check_json_schemas.py` — `schema_errors=0`.
- `python scripts/check_task_card_precision.py --strict --task BROWSER-V02 --registry docs/task-registry-browser.yaml` — `scoped=1 precise=1 gaps=0`.
- `python scripts/check_task_card_registry_refs.py` — `checked=157 errors=0`.
- `git diff --check` — passed; Git emitted existing LF/CRLF normalization warnings only.

## Limits

Fixtures do not establish translation quality or technical correctness. C07 currently does not inspect storyboard subtitle text, so an operator must review both language tracks and the final video before approval. No external platform transcoding, account operations, or publishing was tested.
