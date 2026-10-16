"""Credential-free publish package preparation and optional API bridge dispatch.

The console can prepare a platform-specific payload for every supported channel.
Actual network dispatch is opt-in: native X/LinkedIn post adapters, native
YouTube/TikTok video adapters, and the official Douyin upload/create flow use
the server process token plus their required account metadata or media asset,
while the remaining platforms must provide a custom publish URL and access
token. Tokens never enter the request body, logs, or returned state.
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from datetime import datetime, timezone
from math import ceil
import os
from pathlib import Path
import re
import time
from typing import Any, Mapping
from urllib.parse import quote, urlsplit

import httpx


class DeliveryError(ValueError):
    def __init__(self, code: str, message: str, *, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.details = dict(details or {})


@dataclass(frozen=True)
class BridgeConfig:
    platform: str
    publish_url: str | None
    token_present: bool
    configured: bool
    transport: str = "custom_bridge"


_PLATFORMS = {"小红书", "抖音", "YouTube", "TikTok", "X", "LinkedIn"}
_SLUGS = {"小红书": "XHS", "抖音": "DOUYIN", "YouTube": "YOUTUBE", "TikTok": "TIKTOK", "X": "X", "LinkedIn": "LINKEDIN"}
# These APIs accept a user access token directly.  The remaining platforms still
# need an application-specific bridge because their upload flows require a
# platform-specific OAuth review or account-level approval evidence.
_OFFICIAL_ENDPOINTS = {
    "X": "https://api.x.com/2/tweets",
    "LinkedIn": "https://api.linkedin.com/rest/posts",
    "YouTube": "https://www.googleapis.com/upload/youtube/v3/videos",
    "TikTok": "https://open.tiktokapis.com/v2/post/publish/video/init/",
    "抖音": "https://open.douyin.com/video/create/",
}
_TIKTOK_CREATOR_INFO_ENDPOINT = "https://open.tiktokapis.com/v2/post/publish/creator_info/query/"
_DOUYIN_UPLOAD_ENDPOINT = "https://open.douyin.com/video/upload/"
_X_MEDIA_UPLOAD_ENDPOINT = "https://api.x.com/2/media/upload"
_X_MEDIA_UPLOAD_CHUNK_SIZE = 1_000_000
_LINKEDIN_IMAGE_INIT_ENDPOINT = "https://api.linkedin.com/rest/images?action=initializeUpload"
_LINKEDIN_IMAGE_ENDPOINT = "https://api.linkedin.com/rest/images/"
_CONNECTION_TEST_ENDPOINTS = {
    "X": "https://api.x.com/2/users/me",
    "LinkedIn": "https://api.linkedin.com/v2/userinfo",
    "YouTube": "https://www.googleapis.com/youtube/v3/channels",
    "TikTok": _TIKTOK_CREATOR_INFO_ENDPOINT,
    "抖音": "https://open.douyin.com/oauth/userinfo/",
}


def _slug(platform: str) -> str:
    return _SLUGS.get(platform, re.sub(r"[^A-Z0-9]+", "_", platform.upper()).strip("_"))


def bridge_config(platform: str, env: Mapping[str, str] | None = None) -> BridgeConfig:
    if platform not in _PLATFORMS:
        raise DeliveryError("UNSUPPORTED_PLATFORM", f"unsupported platform: {platform}")
    values = os.environ if env is None else env
    slug = _slug(platform)
    custom_url = str(values.get(f"PLATFORM_{slug}_PUBLISH_URL", "")).strip() or None
    url = custom_url or _OFFICIAL_ENDPOINTS.get(platform)
    token = bool(str(values.get(f"PLATFORM_{slug}_ACCESS_TOKEN", "")).strip())
    official_ready = True
    if platform == "LinkedIn" and custom_url is None:
        author = str(values.get("PLATFORM_LINKEDIN_AUTHOR_URN", "")).strip()
        version = str(values.get("PLATFORM_LINKEDIN_VERSION", "")).strip()
        official_ready = bool(re.fullmatch(r"urn:li:(?:person|organization):[A-Za-z0-9_-]+", author)) and bool(re.fullmatch(r"20\d{4}", version))
    return BridgeConfig(
        platform=platform,
        publish_url=url,
        token_present=token,
        configured=bool(url and token and official_ready),
        transport="official_api" if platform in _OFFICIAL_ENDPOINTS and custom_url is None else "api_bridge",
    )


def connection_catalog(env: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    values = os.environ if env is None else env
    for platform in ("小红书", "抖音", "YouTube", "TikTok", "X", "LinkedIn"):
        config = bridge_config(platform, values)
        native = platform in _OFFICIAL_ENDPOINTS
        author_present = bool(str(values.get("PLATFORM_LINKEDIN_AUTHOR_URN", "")).strip()) if platform == "LinkedIn" else None
        version_present = bool(re.fullmatch(r"20\d{4}", str(values.get("PLATFORM_LINKEDIN_VERSION", "")).strip())) if platform == "LinkedIn" else None
        rows.append({
            "platform": platform,
            "configured": config.configured,
            "token_present": config.token_present,
            "publish_url_present": bool(config.publish_url),
            "mode": config.transport if config.configured else "manual_export",
            "transport": "official_api" if config.transport == "official_api" else "custom_bridge",
            "author_urn_present": author_present,
            "version_present": version_present,
            "setup": (
                f"设置 PLATFORM_{_slug(platform)}_ACCESS_TOKEN（抖音还需要 video_path 视频素材）"
                 if native and platform == "抖音" else
                f"设置 PLATFORM_{_slug(platform)}_ACCESS_TOKEN"
                if native and platform != "LinkedIn" else
                "设置 PLATFORM_LINKEDIN_ACCESS_TOKEN、PLATFORM_LINKEDIN_AUTHOR_URN 与 PLATFORM_LINKEDIN_VERSION"
                if native else
                f"设置 PLATFORM_{_slug(platform)}_PUBLISH_URL 与 PLATFORM_{_slug(platform)}_ACCESS_TOKEN"
            ),
        })
    return rows


def probe_connection(platform: str, env: Mapping[str, str] | None = None, *, timeout: float = 10.0) -> dict[str, Any]:
    """Perform a read-only credential probe without creating platform content.

    The probe deliberately returns only a redacted status.  Response bodies are
    never passed through because official identity endpoints can contain
    profile data and error payloads can echo request details.
    """
    if platform not in _PLATFORMS:
        raise DeliveryError("UNSUPPORTED_PLATFORM", f"unsupported platform: {platform}")
    values = os.environ if env is None else env
    config = bridge_config(platform, values)
    checked_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    base = {
        "platform": platform,
        "checked_at": checked_at,
        "configured": config.configured,
        "transport": config.transport,
    }
    if not config.configured:
        return {**base, "status": "not_configured", "code": "PLATFORM_CONNECTION_REQUIRED", "message": "平台凭据或 bridge 尚未配置"}
    token = str(values.get(f"PLATFORM_{_slug(platform)}_ACCESS_TOKEN", "")).strip()
    custom_url = str(values.get(f"PLATFORM_{_slug(platform)}_PUBLISH_URL", "")).strip()
    endpoint = custom_url or _CONNECTION_TEST_ENDPOINTS.get(platform)
    if not endpoint:
        return {**base, "status": "unsupported", "code": "CONNECTION_TEST_UNSUPPORTED", "message": "该平台没有安全的只读身份探针"}
    headers = {"Authorization": f"Bearer {token}"}
    request_kwargs: dict[str, Any] = {"headers": headers, "timeout": timeout}
    method = "GET"
    if platform == "YouTube" and not custom_url:
        request_kwargs["params"] = {"part": "id", "mine": "true"}
    elif platform == "TikTok" and not custom_url:
        method = "POST"
        request_kwargs["headers"] = {**headers, "Content-Type": "application/json; charset=UTF-8"}
    elif platform == "抖音" and not custom_url:
        method = "POST"
        request_kwargs["headers"] = {"access-token": token, "Content-Type": "application/json"}
    try:
        response = httpx.post(endpoint, **request_kwargs) if method == "POST" else httpx.get(endpoint, **request_kwargs)
    except httpx.HTTPError:
        return {**base, "status": "unreachable", "code": "PLATFORM_BRIDGE_UNAVAILABLE", "message": "只读连接检查无法访问平台接口"}
    if 200 <= response.status_code < 300:
        return {**base, "status": "connected", "code": "PLATFORM_CONNECTION_OK", "message": "只读连接检查通过", "http_status": response.status_code}
    if response.status_code in {401, 403}:
        return {**base, "status": "rejected", "code": "PLATFORM_CREDENTIALS_REJECTED", "message": "平台拒绝凭据，请重新授权或检查权限范围", "http_status": response.status_code}
    return {**base, "status": "rejected", "code": "PLATFORM_CONNECTION_REJECTED", "message": "平台接口拒绝只读连接检查", "http_status": response.status_code}


def _variant_text(variant: Mapping[str, Any]) -> str:
    title = str(variant.get("title", "")).strip()
    body = str(variant.get("body", "")).strip()
    if not title or not body:
        raise DeliveryError("INVALID_PUBLISH_CONTENT", "variant title and body are required")
    return title + "\n\n" + body


def prepare_publish_package(platform: str, variant: Mapping[str, Any], *, account: Mapping[str, Any] | None = None,
                            media_assets: list[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    if platform not in _PLATFORMS:
        raise DeliveryError("UNSUPPORTED_PLATFORM", f"unsupported platform: {platform}")
    text = _variant_text(variant)
    hashtags = [str(tag) for tag in variant.get("hashtags", []) if str(tag).strip()]
    package: dict[str, Any] = {
        "platform": platform,
        "account": {key: account.get(key) for key in ("id", "name", "handle") if account and account.get(key)},
        "title": str(variant.get("title", "")),
        "body": str(variant.get("body", "")),
        "hashtags": hashtags,
        "format": variant.get("format"),
        "media": [
            {key: asset.get(key) for key in ("kind", "platform", "width", "height", "mime_type", "data_uri", "alt", "source", "ai_generated", "model_id", "model_confirmed", "original_file_name", "image_prompt") if key in asset}
            for asset in (media_assets or [])
            if asset.get("platform") in {platform, None}
            and asset.get("source") != "placeholder_svg"
            and asset.get("mime_type") != "image/svg+xml"
        ],
        "requires_manual_review": True,
    }
    video = variant.get("video") if isinstance(variant.get("video"), Mapping) else {}
    if not video:
        video = {key: variant.get(key) for key in ("video_path", "video_url", "mime_type") if variant.get(key)}
    if video:
        package["video"] = {
            key: str(video[key]).strip()
            for key in ("video_path", "video_url", "mime_type")
            if video.get(key)
        }
    if platform == "X":
        thread = variant.get("thread") if isinstance(variant.get("thread"), list) else [text]
        thread = [str(item).strip() for item in thread if str(item).strip()]
        if not thread or any(len(item) > 280 for item in thread):
            raise DeliveryError("INVALID_PUBLISH_CONTENT", "X post segments must contain 1 to 280 characters")
        package["payload"] = {"text": thread[0], "thread": thread}
    elif platform == "YouTube":
        package["payload"] = {"title": package["title"][:100], "description": text[:5000], "tags": hashtags[:30], "privacy_status": "private_until_review"}
    elif platform in {"抖音", "TikTok"}:
        caption = text + ((" " + " ".join(hashtags)) if hashtags else "")
        package["payload"] = {"caption": caption[:2200], "script": package["body"], "privacy_status": "private_until_review"}
    else:
        package["payload"] = {"title": package["title"], "content": text, "hashtags": hashtags}
    return package


def _response_body(response: httpx.Response) -> Mapping[str, Any]:
    try:
        body = response.json()
    except ValueError:
        body = {}
    return body if isinstance(body, Mapping) else {}


def _external_id(body: Mapping[str, Any], response: httpx.Response | None = None) -> str | None:
    data = body.get("data")
    if isinstance(data, Mapping):
        value = data.get("id") or data.get("post_id") or data.get("video_id")
        if value:
            return str(value)
    value = body.get("id") or body.get("post_id") or body.get("video_id")
    if value:
        return str(value)
    headers = getattr(response, "headers", {}) if response is not None else {}
    return str(headers.get("x-restli-id")) if headers.get("x-restli-id") else None


def _upload_x_image(image_bytes: bytes, mime_type: str, token: str, *, timeout: float) -> str:
    """Upload one image through X's v2 chunked media flow.

    X documents the same initialize/append/finalize endpoints for media that is
    later attached to ``POST /2/tweets``.  Keeping the upload separate from
    post creation means a failed or incomplete media upload can never create a
    text-only post.
    """
    headers = {"Authorization": f"Bearer {token}"}
    try:
        initialized = httpx.post(
            f"{_X_MEDIA_UPLOAD_ENDPOINT}/initialize",
            json={
                "total_bytes": len(image_bytes),
                "media_type": mime_type,
                "media_category": "tweet_image",
            },
            headers={**headers, "Content-Type": "application/json"},
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "X image upload initialization failed") from exc
    if initialized.status_code >= 400 or _response_body(initialized).get("errors"):
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"X image upload initialization returned HTTP {initialized.status_code}")
    media_id = _external_id(_response_body(initialized), initialized)
    if not media_id:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "X image upload initialization did not return a media ID")

    for segment_index, offset in enumerate(range(0, len(image_bytes), _X_MEDIA_UPLOAD_CHUNK_SIZE)):
        chunk = image_bytes[offset:offset + _X_MEDIA_UPLOAD_CHUNK_SIZE]
        try:
            appended = httpx.post(
                f"{_X_MEDIA_UPLOAD_ENDPOINT}/{quote(media_id, safe='')}/append",
                data={"segment_index": str(segment_index)},
                files={"media": ("chunk", chunk, "application/octet-stream")},
                headers=headers,
                timeout=timeout,
            )
        except httpx.HTTPError as exc:
            raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "X image upload append failed") from exc
        if appended.status_code >= 400 or _response_body(appended).get("errors"):
            raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"X image upload append returned HTTP {appended.status_code}")

    try:
        finalized = httpx.post(
            f"{_X_MEDIA_UPLOAD_ENDPOINT}/{quote(media_id, safe='')}/finalize",
            headers=headers,
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "X image upload finalization failed") from exc
    finalized_body = _response_body(finalized)
    if finalized.status_code >= 400 or finalized_body.get("errors"):
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"X image upload finalization returned HTTP {finalized.status_code}")
    finalized_id = _external_id(finalized_body, finalized) or media_id
    finalized_data = finalized_body.get("data") if isinstance(finalized_body.get("data"), Mapping) else {}
    processing = finalized_body.get("processing_info") or finalized_data.get("processing_info")
    if isinstance(processing, Mapping):
        state = str(processing.get("state", "")).lower()
        if state == "failed":
            raise DeliveryError("PLATFORM_MEDIA_UNAVAILABLE", "X image processing failed")
        for attempt in range(5):
            if state in {"", "succeeded", "completed"}:
                break
            delay = min(max(float(processing.get("check_after_secs", 0) or 0), 0.0), 2.0)
            if delay:
                time.sleep(delay)
            try:
                checked = httpx.get(
                    _X_MEDIA_UPLOAD_ENDPOINT,
                    params={"command": "STATUS", "media_id": media_id},
                    headers=headers,
                    timeout=timeout,
                )
            except httpx.HTTPError as exc:
                raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "X image status check failed") from exc
            checked_body = _response_body(checked)
            if checked.status_code >= 400 or checked_body.get("errors"):
                raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"X image status returned HTTP {checked.status_code}")
            checked_data = checked_body.get("data") if isinstance(checked_body.get("data"), Mapping) else {}
            processing = checked_body.get("processing_info") or checked_data.get("processing_info")
            if not isinstance(processing, Mapping):
                break
            state = str(processing.get("state", "")).lower()
            if state == "failed":
                raise DeliveryError("PLATFORM_MEDIA_UNAVAILABLE", "X image processing failed")
        else:
            raise DeliveryError("PLATFORM_MEDIA_NOT_READY", "X image is not ready; no post was created", details={"media_id": media_id})
        if state not in {"", "succeeded", "completed"}:
            raise DeliveryError("PLATFORM_MEDIA_NOT_READY", "X image is not ready; no post was created", details={"media_id": media_id})
    return finalized_id


def _post_official_x(package: Mapping[str, Any], token: str, *, timeout: float) -> dict[str, Any]:
    payload = package.get("payload") if isinstance(package.get("payload"), Mapping) else {}
    thread = payload.get("thread") if isinstance(payload.get("thread"), list) else [payload.get("text", "")]
    thread = [str(item).strip() for item in thread if str(item).strip()]
    if not thread or any(len(item) > 280 for item in thread):
        raise DeliveryError("INVALID_PUBLISH_CONTENT", "X post segments must contain 1 to 280 characters")
    media_assets = package.get("media") if isinstance(package.get("media"), list) else []
    if len(media_assets) > 4:
        raise DeliveryError("PLATFORM_MEDIA_UNSUPPORTED", "X post supports at most four images")
    media_ids: list[str] = []
    for asset in media_assets:
        if not isinstance(asset, Mapping):
            raise DeliveryError("INVALID_MEDIA_ASSET", "X image asset must be an object")
        mime_type = str(asset.get("mime_type", "")).lower()
        data_uri = str(asset.get("data_uri", ""))
        prefix = f"data:{mime_type};base64,"
        if mime_type not in {"image/jpeg", "image/png"} or not data_uri.startswith(prefix):
            raise DeliveryError("INVALID_MEDIA_ASSET", "X image must be a base64 JPEG or PNG")
        encoded = data_uri[len(prefix):]
        try:
            image_bytes = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise DeliveryError("INVALID_MEDIA_ASSET", "X image contains invalid base64 data") from exc
        if not image_bytes or len(image_bytes) > 5_000_000:
            raise DeliveryError("INVALID_MEDIA_ASSET", "X image must be nonempty and at most 5 MB")
        media_id = _upload_x_image(image_bytes, mime_type, token, timeout=timeout)
        media_ids.append(media_id)
    parent_id: str | None = None
    external_ids: list[str] = []
    for text in thread:
        request_payload: dict[str, Any] = {"text": text}
        if not parent_id and media_ids:
            request_payload["media"] = {"media_ids": media_ids}
        if parent_id:
            request_payload["reply"] = {"in_reply_to_tweet_id": parent_id}
        try:
            response = httpx.post(
                _OFFICIAL_ENDPOINTS["X"],
                json=request_payload,
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                timeout=timeout,
            )
        except httpx.HTTPError as exc:
            raise DeliveryError(
                "PLATFORM_BRIDGE_UNAVAILABLE",
                "X API request failed",
                details={"partial_external_ids": external_ids},
            ) from exc
        if response.status_code >= 400:
            raise DeliveryError(
                "PLATFORM_BRIDGE_REJECTED",
                f"X API returned HTTP {response.status_code}",
                details={"partial_external_ids": external_ids},
            )
        external_id = _external_id(_response_body(response), response)
        if not external_id:
            raise DeliveryError(
                "PLATFORM_BRIDGE_UNKNOWN_RESULT",
                "X API accepted the request without a post ID",
                details={"partial_external_ids": external_ids},
            )
        external_ids.append(external_id)
        parent_id = external_id
    return {
        "status": "submitted",
        "platform": "X",
        "external_id": external_ids[-1],
        "external_ids": external_ids,
        "transport": "official_api",
        "http_status": response.status_code,
    }


def _upload_linkedin_image(asset: Mapping[str, Any], *, author: str, token: str, version: str, timeout: float) -> str:
    mime_type = str(asset.get("mime_type", "")).lower()
    data_uri = str(asset.get("data_uri", ""))
    prefix = f"data:{mime_type};base64,"
    if mime_type not in {"image/jpeg", "image/png"} or not data_uri.startswith(prefix):
        raise DeliveryError("INVALID_MEDIA_ASSET", "LinkedIn image must be a base64 JPEG or PNG")
    try:
        image_bytes = base64.b64decode(data_uri[len(prefix):], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise DeliveryError("INVALID_MEDIA_ASSET", "LinkedIn image contains invalid base64 data") from exc
    if not image_bytes or len(image_bytes) > 5_000_000:
        raise DeliveryError("INVALID_MEDIA_ASSET", "LinkedIn image must be nonempty and at most 5 MB")
    headers = {
        "Authorization": f"Bearer {token}",
        "Linkedin-Version": version,
        "X-Restli-Protocol-Version": "2.0.0",
    }
    try:
        initialized = httpx.post(
            _LINKEDIN_IMAGE_INIT_ENDPOINT,
            json={"initializeUploadRequest": {"owner": author}},
            headers={**headers, "Content-Type": "application/json"},
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "LinkedIn image initialization failed") from exc
    if not 200 <= initialized.status_code < 300:
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"LinkedIn image initialization returned HTTP {initialized.status_code}")
    value = _response_body(initialized).get("value")
    value = value if isinstance(value, Mapping) else {}
    upload_url = str(value.get("uploadUrl", ""))
    image_urn = str(value.get("image", ""))
    try:
        parsed = urlsplit(upload_url)
        valid_upload_url = (
            parsed.scheme == "https"
            and parsed.hostname == "www.linkedin.com"
            and parsed.port is None
            and not parsed.username
            and not parsed.password
            and parsed.path.startswith("/dms-uploads/")
        )
    except ValueError:
        valid_upload_url = False
    if not valid_upload_url:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "LinkedIn image initialization returned an invalid upload URL")
    if not re.fullmatch(r"urn:li:image:[A-Za-z0-9_-]+", image_urn):
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "LinkedIn image initialization did not return an image URN")
    try:
        uploaded = httpx.put(
            upload_url,
            content=image_bytes,
            headers={"Authorization": f"Bearer {token}", "Content-Type": mime_type},
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "LinkedIn image upload failed") from exc
    if not 200 <= uploaded.status_code < 300:
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"LinkedIn image upload returned HTTP {uploaded.status_code}")
    status_url = _LINKEDIN_IMAGE_ENDPOINT + quote(image_urn, safe="")
    for attempt in range(5):
        if attempt:
            time.sleep(1)
        try:
            checked = httpx.get(status_url, headers=headers, timeout=timeout)
        except httpx.HTTPError as exc:
            raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "LinkedIn image status check failed") from exc
        if not 200 <= checked.status_code < 300:
            raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"LinkedIn image status returned HTTP {checked.status_code}")
        status = str(_response_body(checked).get("status", ""))
        if status == "AVAILABLE":
            return image_urn
        if status in {"PROCESSING_FAILED", "CLIENT_ERROR", "SERVER_ERROR"}:
            raise DeliveryError("PLATFORM_MEDIA_UNAVAILABLE", f"LinkedIn image processing failed: {status}")
    raise DeliveryError("PLATFORM_MEDIA_NOT_READY", "LinkedIn image is not ready; no post was created", details={"image_urn": image_urn})


def _post_official_linkedin(package: Mapping[str, Any], token: str, values: Mapping[str, str], *, timeout: float) -> dict[str, Any]:
    author = str(values.get("PLATFORM_LINKEDIN_AUTHOR_URN", "")).strip()
    version = str(values.get("PLATFORM_LINKEDIN_VERSION", "")).strip()
    if not re.fullmatch(r"urn:li:(?:person|organization):[A-Za-z0-9_-]+", author):
        raise DeliveryError("PLATFORM_AUTHOR_REQUIRED", "LinkedIn API requires a valid PLATFORM_LINKEDIN_AUTHOR_URN")
    if not re.fullmatch(r"20\d{4}", version):
        raise DeliveryError("PLATFORM_VERSION_REQUIRED", "LinkedIn API requires PLATFORM_LINKEDIN_VERSION in YYYYMM format")
    payload = package.get("payload") if isinstance(package.get("payload"), Mapping) else {}
    text = str(payload.get("content") or package.get("body") or "").strip()
    if not text or len(text) > 3000:
        raise DeliveryError("INVALID_PUBLISH_CONTENT", "LinkedIn post must contain 1 to 3000 characters")
    media_assets = package.get("media") if isinstance(package.get("media"), list) else []
    if len(media_assets) > 1:
        raise DeliveryError("PLATFORM_MEDIA_UNSUPPORTED", "LinkedIn official publishing supports one image per post")
    request_payload = {
        "author": author,
        "commentary": text,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    if media_assets:
        asset = media_assets[0]
        if not isinstance(asset, Mapping):
            raise DeliveryError("INVALID_MEDIA_ASSET", "LinkedIn image asset must be an object")
        image_urn = _upload_linkedin_image(asset, author=author, token=token, version=version, timeout=timeout)
        request_payload["content"] = {"media": {"id": image_urn, "altText": str(asset.get("alt") or package.get("title") or "")[:120]}}
    try:
        response = httpx.post(
            _OFFICIAL_ENDPOINTS["LinkedIn"],
            json=request_payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "X-Restli-Protocol-Version": "2.0.0",
                "Linkedin-Version": version,
            },
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "LinkedIn API request failed") from exc
    if response.status_code >= 400:
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"LinkedIn API returned HTTP {response.status_code}")
    external_id = _external_id(_response_body(response), response)
    if not external_id:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "LinkedIn API accepted the request without a post ID")
    return {"status": "submitted", "platform": "LinkedIn", "external_id": external_id, "transport": "official_api", "http_status": response.status_code}


def _video_file(package: Mapping[str, Any]) -> tuple[Path, str, int]:
    video = package.get("video") if isinstance(package.get("video"), Mapping) else {}
    raw_path = str(video.get("video_path", "")).strip()
    if not raw_path:
        raise DeliveryError("VIDEO_ASSET_REQUIRED", "this official video API requires a local video_path")
    path = Path(raw_path).expanduser()
    try:
        stat = path.stat()
    except OSError as exc:
        raise DeliveryError("VIDEO_ASSET_UNAVAILABLE", "video_path is not readable") from exc
    if not path.is_file() or stat.st_size <= 0:
        raise DeliveryError("VIDEO_ASSET_UNAVAILABLE", "video_path must point to a nonempty file")
    mime_type = str(video.get("mime_type") or "video/mp4").strip().lower()
    if mime_type not in {"video/mp4", "video/quicktime", "video/webm"}:
        raise DeliveryError("VIDEO_MIME_UNSUPPORTED", "video mime_type must be video/mp4, video/quicktime, or video/webm")
    return path, mime_type, int(stat.st_size)


def video_asset_readiness(platform: str, package: Mapping[str, Any]) -> dict[str, Any] | None:
    """Check whether a video publish preview can reach its input asset."""
    if platform not in {"抖音", "YouTube", "TikTok"}:
        return None
    video = package.get("video") if isinstance(package.get("video"), Mapping) else {}
    video_url = str(video.get("video_url", "")).strip()
    if video_url:
        if platform != "TikTok":
            return {"available": False, "reason": "该平台需要服务端本地视频文件"}
        try:
            parsed = urlsplit(video_url)
            valid_url = parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password
        except ValueError:
            valid_url = False
        if not valid_url:
            return {"available": False, "reason": "TikTok 视频链接必须是 HTTPS URL"}
        return {"available": True, "source": "remote_url", "verified": False}
    try:
        _, mime_type, size = _video_file(package)
    except DeliveryError as exc:
        return {"available": False, "reason": str(exc)}
    return {"available": True, "source": "local_file", "mime_type": mime_type, "size_bytes": size}


def _post_official_youtube(package: Mapping[str, Any], token: str, values: Mapping[str, str], *, timeout: float) -> dict[str, Any]:
    """Upload a reviewed video through YouTube's resumable upload endpoint."""
    path, mime_type, size = _video_file(package)
    payload = package.get("payload") if isinstance(package.get("payload"), Mapping) else {}
    privacy = str(payload.get("privacy_status", "private")).strip().lower()
    if privacy not in {"private", "public", "unlisted"}:
        privacy = "private"
    metadata = {
        "snippet": {
            "title": str(payload.get("title") or package.get("title") or "")[:100],
            "description": str(payload.get("description") or package.get("body") or "")[:5000],
            "tags": [str(tag).lstrip("#") for tag in (payload.get("tags") or [])][:30],
            "categoryId": str(values.get("PLATFORM_YOUTUBE_CATEGORY_ID", "28")),
        },
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    try:
        init = httpx.post(
            _OFFICIAL_ENDPOINTS["YouTube"],
            params={"uploadType": "resumable", "part": "snippet,status"},
            json=metadata,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(size),
                "X-Upload-Content-Type": mime_type,
            },
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "YouTube upload initialization failed") from exc
    if init.status_code >= 400:
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"YouTube upload initialization returned HTTP {init.status_code}")
    upload_url = str(init.headers.get("location", "")).strip()
    if not upload_url:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "YouTube upload initialization did not return a resumable upload URL")
    try:
        with path.open("rb") as stream:
            upload = httpx.put(
                upload_url,
                content=stream,
                headers={"Authorization": f"Bearer {token}", "Content-Type": mime_type, "Content-Length": str(size)},
                timeout=timeout,
            )
    except (OSError, httpx.HTTPError) as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "YouTube video upload failed") from exc
    if upload.status_code >= 400:
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"YouTube video upload returned HTTP {upload.status_code}")
    external_id = _external_id(_response_body(upload), upload)
    if not external_id:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "YouTube accepted the upload without a video ID")
    return {"status": "submitted", "platform": "YouTube", "external_id": external_id, "transport": "official_api", "http_status": upload.status_code}


def _tiktok_error(body: Mapping[str, Any]) -> str | None:
    error = body.get("error")
    if isinstance(error, Mapping):
        code = str(error.get("code", "")).strip()
        return code if code and code.lower() != "ok" else None
    return None


def _post_official_tiktok(package: Mapping[str, Any], token: str, values: Mapping[str, str], *, timeout: float) -> dict[str, Any]:
    """Initialize TikTok Direct Post and upload a local file or public URL."""
    video = package.get("video") if isinstance(package.get("video"), Mapping) else {}
    video_url = str(video.get("video_url", "")).strip()
    path: Path | None = None
    mime_type = str(video.get("mime_type") or "video/mp4").strip().lower()
    size = 0
    if video_url:
        if not re.match(r"^https://", video_url, re.IGNORECASE):
            raise DeliveryError("VIDEO_URL_INVALID", "TikTok video_url must use HTTPS")
    else:
        path, mime_type, size = _video_file(package)
    try:
        creator = httpx.post(
            _TIKTOK_CREATOR_INFO_ENDPOINT,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "TikTok creator info request failed") from exc
    creator_body = _response_body(creator)
    if creator.status_code >= 400 or _tiktok_error(creator_body):
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", "TikTok creator info request was rejected")
    creator_data = creator_body.get("data") if isinstance(creator_body.get("data"), Mapping) else {}
    options = [str(item) for item in (creator_data.get("privacy_level_options") or []) if str(item).strip()]
    requested_privacy = str(values.get("PLATFORM_TIKTOK_PRIVACY_LEVEL", "SELF_ONLY")).strip().upper()
    privacy = requested_privacy if requested_privacy in options else (options[0] if options else "")
    if not privacy:
        raise DeliveryError("TIKTOK_PRIVACY_REQUIRED", "TikTok creator info did not return a usable privacy level")
    payload = package.get("payload") if isinstance(package.get("payload"), Mapping) else {}
    post_info = {
        "title": str(payload.get("caption") or package.get("body") or package.get("title") or "")[:2200],
        "privacy_level": privacy,
        "disable_duet": True,
        "disable_stitch": True,
        "disable_comment": False,
        "brand_content_toggle": False,
        "is_aigc": str(values.get("PLATFORM_TIKTOK_IS_AIGC", "true")).strip().lower() in {"1", "true", "yes"},
    }
    source_info: dict[str, Any]
    if video_url:
        source_info = {"source": "PULL_FROM_URL", "video_url": video_url}
    else:
        chunk_size = min(10_000_000, max(5_000_000, size))
        source_info = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk_size, "total_chunk_count": ceil(size / chunk_size)}
    try:
        init = httpx.post(
            _OFFICIAL_ENDPOINTS["TikTok"],
            json={"post_info": post_info, "source_info": source_info},
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "TikTok publish initialization failed") from exc
    init_body = _response_body(init)
    if init.status_code >= 400 or _tiktok_error(init_body):
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", "TikTok publish initialization was rejected")
    data = init_body.get("data") if isinstance(init_body.get("data"), Mapping) else {}
    publish_id = str(data.get("publish_id", "")).strip()
    if not publish_id:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "TikTok accepted initialization without a publish ID")
    upload_url = str(data.get("upload_url", "")).strip()
    if path is not None:
        if not upload_url:
            raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "TikTok file upload did not return an upload URL")
        try:
            with path.open("rb") as stream:
                offset = 0
                while offset < size:
                    chunk = stream.read(int(source_info["chunk_size"]))
                    if not chunk:
                        break
                    end = offset + len(chunk) - 1
                    upload = httpx.put(
                        upload_url,
                        content=chunk,
                        headers={"Content-Type": mime_type, "Content-Length": str(len(chunk)), "Content-Range": f"bytes {offset}-{end}/{size}"},
                        timeout=timeout,
                    )
                    if upload.status_code >= 400:
                        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"TikTok video upload returned HTTP {upload.status_code}")
                    offset = end + 1
        except (OSError, httpx.HTTPError) as exc:
            raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "TikTok video upload failed") from exc
    return {"status": "submitted", "platform": "TikTok", "external_id": publish_id, "privacy_status": privacy, "transport": "official_api", "http_status": init.status_code}


def _douyin_error(body: Mapping[str, Any]) -> str | None:
    """Return a compact Douyin Open Platform error when one is present."""
    data = body.get("data")
    extra = body.get("extra")
    candidates = [data, extra, body]
    for candidate in candidates:
        if not isinstance(candidate, Mapping):
            continue
        raw_code = candidate.get("error_code")
        if raw_code is None:
            continue
        try:
            is_error = int(raw_code) != 0
        except (TypeError, ValueError):
            is_error = str(raw_code).strip() not in {"", "0", "ok", "OK"}
        if is_error:
            description = str(candidate.get("description") or candidate.get("message") or "").strip()
            return f"{raw_code}{(': ' + description) if description else ''}"
    return None


def _post_official_douyin(package: Mapping[str, Any], token: str, *, timeout: float) -> dict[str, Any]:
    """Upload a local video then create a Douyin video through Open Platform.

    Douyin's official flow is deliberately two-step: ``/video/upload/`` returns
    an encrypted ``video_id`` and ``/video/create/`` creates a reviewable item.
    The item remains private until Douyin's own review completes.  A local file
    is required so the server never fetches an arbitrary remote URL on behalf
    of a platform account.
    """
    path, mime_type, size = _video_file(package)
    if size > 4 * 1024 * 1024 * 1024:
        raise DeliveryError("VIDEO_ASSET_TOO_LARGE", "抖音视频不能超过 4 GB")
    payload = package.get("payload") if isinstance(package.get("payload"), Mapping) else {}
    text = str(payload.get("caption") or package.get("body") or package.get("title") or "").strip()
    if not text:
        raise DeliveryError("INVALID_PUBLISH_CONTENT", "抖音发布需要非空标题或正文")
    try:
        with path.open("rb") as stream:
            upload = httpx.post(
                _DOUYIN_UPLOAD_ENDPOINT,
                files={"video": (path.name, stream, mime_type)},
                headers={"access-token": token},
                timeout=timeout,
            )
    except (OSError, httpx.HTTPError) as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "抖音视频上传失败") from exc
    upload_body = _response_body(upload)
    upload_error = _douyin_error(upload_body)
    if upload.status_code >= 400 or upload_error:
        detail = f"：{upload_error}" if upload_error else f"：HTTP {upload.status_code}"
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"抖音视频上传被拒绝{detail}")
    data = upload_body.get("data") if isinstance(upload_body.get("data"), Mapping) else {}
    video = data.get("video") if isinstance(data.get("video"), Mapping) else {}
    video_id = str(video.get("video_id") or data.get("video_id") or "").strip()
    if not video_id:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "抖音上传接口未返回 video_id")
    try:
        created = httpx.post(
            _OFFICIAL_ENDPOINTS["抖音"],
            json={"video_id": video_id, "text": text[:2200]},
            headers={"access-token": token, "Content-Type": "application/json"},
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "抖音视频创建请求失败") from exc
    created_body = _response_body(created)
    create_error = _douyin_error(created_body)
    if created.status_code >= 400 or create_error:
        detail = f"：{create_error}" if create_error else f"：HTTP {created.status_code}"
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"抖音视频创建被拒绝{detail}")
    created_data = created_body.get("data") if isinstance(created_body.get("data"), Mapping) else {}
    item_id = str(created_data.get("item_id") or created_body.get("item_id") or "").strip()
    if not item_id:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "抖音创建接口未返回 item_id")
    return {
        "status": "submitted",
        "platform": "抖音",
        "external_id": item_id,
        "video_id": video_id,
        "transport": "official_api",
        "http_status": created.status_code,
    }


def dispatch_publish_package(package: Mapping[str, Any], *, env: Mapping[str, str] | None = None,
                             timeout: float = 30.0) -> dict[str, Any]:
    platform = str(package.get("platform", ""))
    config = bridge_config(platform, env)
    if not config.configured or not config.publish_url:
        raise DeliveryError("PLATFORM_CONNECTION_REQUIRED", "platform API bridge is not configured")
    values = os.environ if env is None else env
    token = str(values.get(f"PLATFORM_{_slug(platform)}_ACCESS_TOKEN", "")).strip()
    custom_url = str(values.get(f"PLATFORM_{_slug(platform)}_PUBLISH_URL", "")).strip()
    if platform == "X" and not custom_url:
        return _post_official_x(package, token, timeout=timeout)
    if platform == "LinkedIn" and not custom_url:
        return _post_official_linkedin(package, token, values, timeout=timeout)
    if platform == "YouTube" and not custom_url:
        return _post_official_youtube(package, token, values, timeout=timeout)
    if platform == "TikTok" and not custom_url:
        return _post_official_tiktok(package, token, values, timeout=timeout)
    if platform == "抖音" and not custom_url:
        return _post_official_douyin(package, token, timeout=timeout)
    try:
        response = httpx.post(
            config.publish_url,
            json={"platform": platform, "account": package.get("account"), "payload": package.get("payload"), "media": package.get("media", [])},
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "platform API bridge request failed") from exc
    if response.status_code >= 400:
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"platform API bridge returned HTTP {response.status_code}")
    body = _response_body(response)
    external_id = _external_id(body, response)
    if not external_id:
        # A successful HTTP status alone does not prove that the platform
        # created a post. Keep the console out of a false "published" state.
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "API bridge accepted the request without a platform object ID")
    return {"status": "submitted", "platform": platform, "external_id": external_id, "transport": "custom_bridge", "http_status": response.status_code}


def fetch_publish_status(platform: str, external_id: str, *, env: Mapping[str, str] | None = None,
                         timeout: float = 15.0) -> dict[str, Any]:
    """Read an official video post's outcome; never infer success from upload acceptance."""
    if platform not in {"TikTok", "YouTube"}:
        raise DeliveryError("PUBLISH_STATUS_UNSUPPORTED", "该平台暂不支持官方自动回查")
    identifier = str(external_id or "").strip()
    if not identifier or len(identifier) > 256:
        raise DeliveryError("PUBLISH_EXTERNAL_ID_REQUIRED", "缺少有效的平台提交编号")
    values = os.environ if env is None else env
    config = bridge_config(platform, values)
    if not config.configured or config.transport != "official_api":
        raise DeliveryError("PLATFORM_CONNECTION_REQUIRED", "官方平台连接未配置，无法回查")
    token = str(values.get(f"PLATFORM_{_slug(platform)}_ACCESS_TOKEN", "")).strip()
    try:
        if platform == "TikTok":
            response = httpx.post(
                "https://open.tiktokapis.com/v2/post/publish/status/fetch/",
                json={"publish_id": identifier},
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                timeout=timeout,
            )
        else:
            response = httpx.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "status,processingDetails", "id": identifier},
                headers={"Authorization": f"Bearer {token}"},
                timeout=timeout,
            )
    except httpx.HTTPError as exc:
        raise DeliveryError("PLATFORM_BRIDGE_UNAVAILABLE", "平台状态回查暂不可用") from exc
    body = _response_body(response)
    if response.status_code >= 400 or (platform == "TikTok" and _tiktok_error(body)):
        raise DeliveryError("PLATFORM_BRIDGE_REJECTED", f"平台状态回查被拒绝（HTTP {response.status_code}）")
    if platform == "TikTok":
        data = body.get("data") if isinstance(body.get("data"), Mapping) else {}
        raw_status = str(data.get("status", "")).strip()
        if raw_status not in {"PROCESSING_UPLOAD", "PROCESSING_DOWNLOAD", "SEND_TO_USER_INBOX", "PUBLISH_COMPLETE", "FAILED"}:
            raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "TikTok 未返回可识别的发布状态")
        post_ids = data.get("publicaly_available_post_id")
        public_ids = [str(value) for value in post_ids if str(value).strip()] if isinstance(post_ids, list) else []
        return {
            "platform": platform, "external_id": identifier, "platform_status": raw_status,
            "status": "published" if raw_status == "PUBLISH_COMPLETE" else "failed" if raw_status == "FAILED" else "processing",
            "public_post_ids": public_ids, "publicly_available": bool(public_ids),
            "fail_reason": str(data.get("fail_reason") or "") if raw_status == "FAILED" else "",
        }
    items = body.get("items")
    matches = [item for item in items if isinstance(item, Mapping) and str(item.get("id")) == identifier] if isinstance(items, list) else []
    if not matches:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "YouTube 尚未返回该视频对象，请稍后回查")
    item = matches[0]
    status = item.get("status") if isinstance(item.get("status"), Mapping) else {}
    details = item.get("processingDetails") if isinstance(item.get("processingDetails"), Mapping) else {}
    upload_status = str(status.get("uploadStatus") or "")
    processing_status = str(details.get("processingStatus") or "")
    if upload_status not in {"uploaded", "processed", "failed", "rejected", "deleted"}:
        raise DeliveryError("PLATFORM_BRIDGE_UNKNOWN_RESULT", "YouTube 未返回可识别的上传状态")
    failed = upload_status in {"failed", "rejected", "deleted"} or processing_status in {"failed", "terminated"}
    published = upload_status == "processed" and processing_status in {"", "succeeded"}
    return {
        "platform": platform, "external_id": identifier,
        "platform_status": upload_status, "processing_status": processing_status,
        "status": "failed" if failed else "published" if published else "processing",
        "privacy_status": str(status.get("privacyStatus") or ""),
        "fail_reason": str(status.get("failureReason") or status.get("rejectionReason") or "") if failed else "",
    }


__all__ = ["BridgeConfig", "DeliveryError", "bridge_config", "connection_catalog", "probe_connection", "dispatch_publish_package", "fetch_publish_status", "prepare_publish_package", "video_asset_readiness"]
