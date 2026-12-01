# BROWSER-V03 verification evidence

Date: 2026-11-03

## Scope and audit result

The existing renderer produced a new UUID-named file on each export, but rerendered every motion scene. The editor kept limited history only for motion graphics and replaced image-sequence media without a common history browser. The user-facing current media pointer was `variant.video`.

V03 adds content-addressed per-scene Canvas segments and a shared append-only version list for motion and image-sequence output. Existing approval and browser delivery remain gated. All render tests use synthetic plans and local media; no platform or account was operated.

## Implemented behavior

- Every motion storyboard receives a validated stable scene ID; old drafts map deterministically by original order. Image-sequence provenance records the associated scene IDs.
- A Canvas segment cache key includes source template SHA-256, output dimensions/orientation, fps, total timeline/frame count, title, locale pair, shot-library version, index, current scene, and preceding scene used by the transition. A single-scene edit invalidates that scene and its next transition-dependent scene; independent matching segments are reused.
- Segment cache entries include a content hash and expected media metadata. Missing/corrupt entries are rebuilt. An unavailable cache directory or segment/concat error falls back to full-video rendering. The final MP4 is concatenated into a distinct UUID output; existing output/provenance paths are rejected to prevent overwriting a version.
- Provenance records `version_id`, `parent_version_id`, output hash, template/shot library, scene cache keys, rendered/reused scene IDs and counts, locale, dimensions, duration, and audio status. Image-sequence output also has a template version, scene IDs, and parent version.
- The editor appends both production modes to `variant.video_versions`, migrates legacy `production_history` rows for display, previews versions, and lets the operator explicitly select a current delivery video. Selecting a historic video clears approval and returns a ready draft to review. A failed sync restores the previous video pointer and approval state. Export sync errors surface the local path and version ID.

## Verification

- `python -m pytest tests/unit/content_studio/test_motion.py tests/unit/content_studio/test_shot_library.py tests/unit/content_studio/test_video.py tests/integration/test_shot_library_editor_ui.py tests/integration/test_bilingual_motion_canvas.py tests/integration/test_platform_browser_api.py::test_studio_video_route_allows_only_manifest_image_assets -q` — 16 passed, 1 existing AnyIO deprecation warning. The editor test also passed again after the final version-history UI updates.
- `python -m pytest tests/integration/test_motion_scene_cache.py -q` — 1 passed in 65 seconds. Real Chromium/FFmpeg runs verify an initial full render, changing one scene rerenders that scene plus its dependent transition scene, unchanged segment reuse, cache-key changes for title/orientation, corrupted-segment repair, cache-directory-unavailable full fallback, MP4 dimensions/duration/silent stream/hash, and refusal to overwrite an output version.
- `python -m pytest tests/integration/test_motion_shot_library_render.py -q` — 1 passed in 80 seconds. A 45-second bilingual video verifies 1080×1920, 30 fps, no audio, template/shot-library metadata, scene IDs, version ID, and full-render counters with ffprobe.
- `python -m pytest tests/integration/test_shot_library_editor_ui.py -q` — 1 passed after the final visible history refresh; verifies both production modes, version append, parent ID, historic selection, approval invalidation, and rollback on sync failure.
- `node --check` and Python `py_compile` on modified frontend/backend/render/test files — passed.
- `python scripts/check_json_schemas.py` — `schema_errors=0`.
- `python scripts/check_task_card_precision.py --strict --task BROWSER-V03 --registry docs/task-registry-browser.yaml` — `scoped=1 precise=1 gaps=0`.
- `python scripts/check_task_card_registry_refs.py` — `checked=157 errors=0`.
- `git diff --check` — passed; Git reported LF/CRLF normalization warnings in the already dirty working tree only.

## Limits

The cache is local to the project and is not shared across machines. Image-sequence assembly creates immutable versions but does not use per-scene video cache. Cache reuse proves identical renderer inputs, not factual or visual quality. Operators still review the current export; no external platform transcode, account action, approval, or publish was performed.
