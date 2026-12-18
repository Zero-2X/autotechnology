"""HTTP boundary for the hotspot desk.

This module holds no SQL and no business rules; it maps HTTP to the domain
service and converts `HotspotError` into a stable JSON error body.  The
composition root injects the pipeline so the module graph stays acyclic.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from fastapi import Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from adapters.platform_browser import BrowserLaunchError
from integrations.langchain.model import ModelError
from modules.hotspot import HotspotError
from modules.operations.account_health import OperationBlocked
from modules.hotspot.domain import hash_json
from modules.hotspot.media import cover_from_draft
from modules.hotspot.topics import topic_seeds
from modules.hotspot.pipeline import MAX_BASE_KEY_LENGTH


# Hotspot desk supports 小红书 (text + image) and 抖音 (text -> generated video).
# 抖音 publishes a vertical motion video rendered from the draft copy; the
# route renders it on demand when the draft has no video yet.
_PLATFORMS = {"小红书", "抖音"}
# Platforms that publish a video file.
_VIDEO_PLATFORMS = {"抖音", "YouTube", "TikTok"}
# Platforms that publish an image-note (图文) with a cover image.
_IMAGE_NOTE_PLATFORMS = {"小红书"}
_TITLE_LIMITS = {"小红书": 20, "抖音": 30}


def _platform_title(platform: str, title: str) -> str:
    limit = _TITLE_LIMITS.get(platform)
    value = str(title or "").strip()
    return value[:limit].strip() if limit and len(value) > limit else value
_PUBLISH_KEY_PREFIX = "publish:"
_CONFLICT_CODES = {
    "IDEMPOTENCY_KEY_REUSED",
    "INVALID_STATUS_TRANSITION",
    "PIPELINE_GATE_BLOCKED",
    "PANEL_QUORUM_MISSING",
    "PANEL_EVIDENCE_REQUIRED",
    "PANEL_EVIDENCE_CHANGED",
    "CANDIDATE_NOT_REVERIFIABLE",
    "CANDIDATE_TERMINAL",
    "DRAFT_ID_CONFLICT",
    "DRAFT_PLATFORM_MISSING",
    "DRAFT_EMPTY",
    "PUBLISH_VIDEO_REQUIRED",
    "PUBLISH_COVER_REQUIRED",
}
_UPSTREAM_CODES = {"SEARCH_RETURNED_NOTHING"}
# Server-side misconfiguration: the request is fine, so it is not a 4xx.
_CONFIG_CODES = {"PANEL_CONFIG_INVALID", "SCORING_CONFIG_INVALID"}
_PAGE_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; "
                               "frame-ancestors 'none'; form-action 'self'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
}


def _error(exc: HotspotError) -> HTTPException:
    if exc.code == "HOTSPOT_NOT_FOUND":
        status = 404
    elif exc.code in _CONFLICT_CODES:
        status = 409
    elif exc.code in _UPSTREAM_CODES:
        status = 502
    elif exc.code in _CONFIG_CODES:
        status = 500
    else:
        status = 400
    return HTTPException(status_code=status, detail={"code": exc.code, "message": str(exc)})


def _desk_file(desk_dir: Path, name: str, media_type: str) -> FileResponse | JSONResponse:
    path = desk_dir / name
    if not path.is_file():
        return JSONResponse({"detail": {"code": "DESK_NOT_BUILT"}}, status_code=404,
                            headers=_PAGE_HEADERS)
    return FileResponse(path, media_type=media_type, headers=_PAGE_HEADERS)


def install_hotspot_routes(
    app, *, pipeline, launch, desk_dir, tenant_context, header_uuid,
    require_idempotency_key, success_response, video_render=None,
) -> None:
    """Register hotspot routes and the static desk page.

    `tenant_context`, `header_uuid`, `require_idempotency_key`, and
    `success_response` are the composition root's local helpers, passed in so
    this module does not import from `apps.api.main`.  `launch` is
    `launch(platform, account_key, content) -> dict` and must always run with
    `auto_publish=False`; the desk never clicks Publish for the operator.
    """

    def _ensure_douyin_video(*, org_id: str, hotspot_id: str, platform: str,
                             candidate: Mapping[str, Any], variant: Mapping[str, Any],
                             draft: Mapping[str, Any]) -> Mapping[str, Any] | None:
        videos = draft.get("videos") if isinstance(draft.get("videos"), Mapping) else {}
        record = videos.get(platform) if isinstance(videos, Mapping) else None
        if isinstance(record, Mapping):
            path = str(record.get("output_path") or "")
            if path and Path(path).is_file():
                return record
        if video_render is None:
            raise HotspotError(
                "PUBLISH_VIDEO_REQUIRED",
                "抖音发布需要视频文件；当前环境未配置视频渲染",
            )
        try:
            rendered = video_render(candidate, variant, platform)
        except HotspotError:
            raise
        except Exception as exc:
            raise HotspotError(
                "PUBLISH_VIDEO_REQUIRED",
                f"抖音视频渲染失败：{exc}",
            ) from exc
        if not isinstance(rendered, Mapping) or not str(rendered.get("output_path") or "").strip():
            raise HotspotError("PUBLISH_VIDEO_REQUIRED", "抖音视频渲染未返回视频文件")
        pipeline.candidates.attach_draft_video(
            org_id=org_id, hotspot_id=hotspot_id, platform=platform, video=rendered,
        )
        return rendered

    def context() -> tuple[str, str, Any]:
        current = tenant_context()
        if current is None:
            raise HTTPException(status_code=400, detail={"code": "TENANT_CONTEXT_REQUIRED"})
        return (header_uuid(current.org_id, "X-Org-Id"),
                header_uuid(current.actor_id, "X-Actor-Id"), current)

    def call(fn):
        # Only the three known upstream types are mapped.  Everything else
        # propagates so FastAPI still surfaces it as a real 500.
        try:
            return success_response(fn())
        except HotspotError as exc:
            raise _error(exc) from exc
        except ModelError as exc:
            raise HTTPException(status_code=502, detail={
                "code": "MODEL_UNAVAILABLE", "message": str(exc),
            }) from exc
        except BrowserLaunchError as exc:
            raise HTTPException(status_code=409, detail={
                "code": exc.code, "message": str(exc),
            }) from exc
        except OperationBlocked as exc:
            raise HTTPException(status_code=409, detail={
                "code": "OPERATION_BLOCKED",
                "message": f"{exc}。请先点「打开账号窗口」在官方页面完成登录/验证，再回来点打发布页。",
            }) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_REQUEST", "message": str(exc),
            }) from exc

    def require_key(value: str | None) -> str:
        try:
            return require_idempotency_key(value)
        except ValueError as exc:
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_IDEMPOTENCY_KEY",
                                        "message": str(exc)}) from exc

    @app.get("/hotspot-desk/", include_in_schema=False)
    def desk_page():
        return _desk_file(desk_dir, "index.html", "text/html")

    @app.get("/hotspot-desk/app.js", include_in_schema=False)
    def desk_script():
        return _desk_file(desk_dir, "app.js", "text/javascript")

    @app.get("/hotspot-desk/url.js", include_in_schema=False)
    def desk_url_module():
        return _desk_file(desk_dir, "url.js", "text/javascript")

    @app.get("/hotspot-desk/styles.css", include_in_schema=False)
    def desk_styles():
        return _desk_file(desk_dir, "styles.css", "text/css")

    @app.get("/internal/hotspots", include_in_schema=False)
    def list_hotspots(status: str | None = None, category: str | None = None,
                      limit: int = 50, offset: int = 0):
        org_id, _, _ = context()
        return call(lambda: pipeline.candidates.list(
            org_id=org_id, status=status, category=category, limit=limit, offset=offset))

    @app.get("/internal/hotspots/{hotspot_id}", include_in_schema=False)
    def get_hotspot(hotspot_id: str):
        org_id, _, _ = context()

        def read() -> dict[str, Any]:
            return {
                "hotspot": pipeline.candidates.get(org_id=org_id, hotspot_id=hotspot_id),
                "evidence": pipeline.evidence.list(org_id=org_id, hotspot_id=hotspot_id),
                "panel": pipeline.panels.latest(org_id=org_id, hotspot_id=hotspot_id),
                "score": pipeline.scores.latest(org_id=org_id, hotspot_id=hotspot_id),
                "draft": pipeline.candidates.latest_draft(org_id=org_id, hotspot_id=hotspot_id),
            }

        return call(read)

    @app.post("/internal/hotspots:run", include_in_schema=False)
    def run_pipeline(command: dict[str, Any],
                     idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        org_id, actor_id, current = context()
        key = require_key(idempotency_key)
        query = command.get("query")
        platforms = command.get("platforms")
        if not isinstance(query, str) or not query.strip():
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_HOTSPOT_COMMAND",
                                        "message": "query is required"})
        if platforms is not None and (not isinstance(platforms, list)
                                      or any(not isinstance(item, str) for item in platforms)):
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_HOTSPOT_COMMAND",
                                        "message": "platforms must be a list of strings"})
        return call(lambda: pipeline.run(
            org_id=org_id, actor_id=actor_id, trace_id=current.trace_id,
            idempotency_key=key, query=query, platforms=platforms,
        ))

    @app.post("/internal/hotspots/{hotspot_id}:publish", include_in_schema=False)
    def prepare_publish(hotspot_id: str, command: dict[str, Any],
                        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        org_id, actor_id, current = context()
        key = require_key(idempotency_key)
        publish_key = f"{_PUBLISH_KEY_PREFIX}{key}"
        if len(publish_key) > MAX_BASE_KEY_LENGTH:
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_IDEMPOTENCY_KEY",
                "message": f"Idempotency-Key must be at most {MAX_BASE_KEY_LENGTH} characters",
            })
        platform = command.get("platform")
        account_key = command.get("account_key")
        if platform not in _PLATFORMS:
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_HOTSPOT_COMMAND",
                "message": "platform must be 小红书 or 抖音",
            })
        if not isinstance(account_key, str) or not account_key.strip():
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_HOTSPOT_COMMAND", "message": "account_key is required",
            })
        account_key = account_key.strip()

        def start() -> dict[str, Any]:
            candidate = pipeline.candidates.get(org_id=org_id, hotspot_id=hotspot_id)
            if candidate.get("status") == "rejected":
                raise HotspotError(
                    "CANDIDATE_TERMINAL",
                    "this hotspot was rejected; it cannot be published",
                )
            draft = pipeline.candidates.latest_draft(org_id=org_id, hotspot_id=hotspot_id)
            if not draft:
                raise HotspotError("DRAFT_REQUIRED",
                                   "run the pipeline before preparing a publish")
            digest = hash_json({
                "hotspot_id": hotspot_id, "platform": platform,
                "account_key": account_key, "draft_id": draft["draft_id"],
            })
            # A retried publish must not open a second browser session.
            prior = pipeline.candidates.pipeline_command_lookup(
                org_id=org_id, idempotency_key=publish_key, digest=digest,
            )
            if prior is not None:
                return prior
            variants = draft.get("variants") or []
            variant = next((row for row in variants if row.get("platform") == platform), None)
            if variant is None:
                # The draft was generated for another platform; fill in the
                # missing platform's copy on demand instead of failing.
                try:
                    expanded = pipeline.expand_draft(
                        org_id=org_id, actor_id=actor_id, trace_id=current.trace_id,
                        idempotency_key=f"expand:{key}:{platform}",
                        hotspot_id=hotspot_id, platforms=[platform],
                    )
                    draft = expanded.get("draft") or pipeline.candidates.latest_draft(
                        org_id=org_id, hotspot_id=hotspot_id) or draft
                    variants = draft.get("variants") or []
                    variant = next((row for row in variants if row.get("platform") == platform), None)
                except HotspotError:
                    variant = None
                if variant is None:
                    raise HotspotError(
                        "DRAFT_PLATFORM_MISSING",
                        f"当前草稿没有「{platform}」平台的文案；请用包含该平台的扫描重新生成草稿",
                    )
            video_record = None
            if platform == "抖音":
                video_record = _ensure_douyin_video(
                    org_id=org_id, hotspot_id=hotspot_id, platform=platform,
                    candidate=candidate, variant=variant, draft=draft,
                )
                if video_record is not None:
                    draft = pipeline.candidates.latest_draft(
                        org_id=org_id, hotspot_id=hotspot_id) or draft
            elif platform in _VIDEO_PLATFORMS and not (
                    draft.get("video_path") or draft.get("video_url")
                    or variant.get("video_path") or variant.get("video_url")):
                raise HotspotError(
                    "PUBLISH_VIDEO_REQUIRED",
                    f"{platform} 发布需要视频文件；当前草稿只有文字稿",
                )
            cover = None
            if platform in _IMAGE_NOTE_PLATFORMS:
                cover = cover_from_draft(draft, platform)
                if cover is None:
                    # No usable cover yet (old draft or only a flat placeholder):
                    # render a topic-related illustration and store it on the
                    # draft so the published note never ships a blank image.
                    from modules.hotspot.cover import generate_topic_cover
                    generated = generate_topic_cover(
                        candidate.get("title") or "",
                        candidate.get("category") or "other",
                        platform=platform,
                    )
                    pipeline.candidates.attach_draft_cover(
                        org_id=org_id, hotspot_id=hotspot_id, platform=platform,
                        data_uri=generated["data_uri"], source="auto_illustration",
                    )
                    draft = pipeline.candidates.latest_draft(org_id=org_id, hotspot_id=hotspot_id) or draft
                    cover = cover_from_draft(draft, platform)
                    if cover is None:
                        raise HotspotError(
                            "PUBLISH_COVER_REQUIRED",
                            f"{platform} 发布需要一张非纯色配图；自动主题配图生成失败",
                        )
            from apps.api.hotspot_draft import clean_published_body
            payload: dict[str, Any] = {
                # Hotspot drafts are not console workflow-state contents.  The
                # browser scripts validate `content_id` against that list when
                # the policy revision is non-zero, so leave it empty and carry
                # the hotspot draft id in its own field.
                "content_id": "",
                "hotspot_draft_id": draft["draft_id"],
                # Platform title limits: 小红书 rejects >20 characters, 抖音 >30.
                "title": _platform_title(platform, variant.get("title") or ""),
                # Old drafts may still carry the 专家观点 / 编辑部圆桌 appendix
                # and source footer; publish always ships the clean article.
                "body": clean_published_body(variant.get("body") or ""),
                # Topic search seeds, not final tags: the XHS browser picks
                # real topics from the platform's own suggestion list using
                # these seeds.  Derived from the candidate so old drafts are
                # fixed on publish too.
                "hashtags": list(topic_seeds(
                    candidate.get("title") or "", candidate.get("category") or "other",
                )),
                "media_assets": [cover] if cover else [],
                "content_mode": "image_note" if platform in _IMAGE_NOTE_PLATFORMS else "video",
            }
            if cover is not None:
                payload["cover_data_uri"] = cover.get("data_uri") or ""
            if video_record is not None:
                output_path = video_record.get("output_path") or ""
                payload["video_path"] = output_path
                payload["video"] = {
                    "video_path": output_path,
                    **{
                        key: video_record[key]
                        for key in ("output_path", "output_sha256", "media_object_id",
                                    "duration_seconds", "width", "height", "fps")
                        if video_record.get(key) is not None
                    },
                }
            response = launch(platform, account_key, payload)
            return pipeline.candidates.pipeline_command_save(
                org_id=org_id, actor_id=actor_id, trace_id=current.trace_id,
                idempotency_key=publish_key, digest=digest, response=response,
            )

        return call(start)

    @app.post("/internal/hotspots/accounts/{account_key}:open", include_in_schema=False)
    def open_account_window(account_key: str, command: dict[str, Any] | None = None,
                            idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        org_id, _, _ = context()
        require_key(idempotency_key)
        platform = (command or {}).get("platform", "小红书")
        if platform not in _PLATFORMS:
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_HOTSPOT_COMMAND",
                "message": "platform must be 小红书 or 抖音",
            })
        key = account_key.strip()
        if not key:
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_HOTSPOT_COMMAND", "message": "account_key is required",
            })
        return call(lambda: launch(platform, key, {}, target="home"))

    @app.post("/internal/hotspots/{hotspot_id}:expand", include_in_schema=False)
    def expand_draft(hotspot_id: str, command: dict[str, Any],
                     idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        org_id, actor_id, current = context()
        key = require_key(idempotency_key)
        platforms = command.get("platforms")
        if (not isinstance(platforms, list) or not platforms
                or any(not isinstance(item, str) or not item.strip() for item in platforms)):
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_HOTSPOT_COMMAND",
                "message": "platforms must be a nonempty list of strings",
            })
        return call(lambda: pipeline.expand_draft(
            org_id=org_id, actor_id=actor_id, trace_id=current.trace_id,
            idempotency_key=key, hotspot_id=hotspot_id, platforms=platforms,
        ))

    @app.post("/internal/hotspots/{hotspot_id}:cover", include_in_schema=False)
    def import_cover(hotspot_id: str, command: dict[str, Any],
                     idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        org_id, _, _ = context()
        require_key(idempotency_key)
        platform = command.get("platform")
        if platform not in _PLATFORMS:
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_HOTSPOT_COMMAND",
                "message": "platform must be 小红书 or 抖音",
            })
        return call(lambda: pipeline.candidates.attach_draft_cover(
            org_id=org_id, hotspot_id=hotspot_id, platform=platform,
            data_uri=command.get("data_uri"), source=command.get("source"),
        ))

    @app.post("/internal/hotspots/{hotspot_id}:reject", include_in_schema=False)
    def reject_hotspot(hotspot_id: str, command: dict[str, Any],
                       idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        org_id, actor_id, current = context()
        key = require_key(idempotency_key)
        reason = command.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_HOTSPOT_COMMAND",
                                        "message": "reason is required"})
        return call(lambda: pipeline.candidates.reject(
            org_id=org_id, actor_id=actor_id, trace_id=current.trace_id,
            idempotency_key=key, hotspot_id=hotspot_id, reason=reason,
        ))
