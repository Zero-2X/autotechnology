import httpx

from modules.platforms import delivery
from modules.platforms.delivery import DeliveryError, bridge_config, connection_catalog, dispatch_publish_package, prepare_publish_package, probe_connection, video_asset_readiness


def test_prepare_package_is_platform_specific_without_credentials():
    package = prepare_publish_package("X", {"title": "A title", "body": "A post", "hashtags": ["#build"]})
    assert package["payload"]["text"] == "A title\n\nA post"
    assert package["requires_manual_review"] is True
    assert bridge_config("X", {}).configured is False


def test_video_preview_checks_server_file_and_platform_url_rules(tmp_path):
    missing = prepare_publish_package("YouTube", {"title": "Demo", "body": "Body", "video_path": str(tmp_path / "missing.mp4")})
    assert video_asset_readiness("YouTube", missing)["available"] is False
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"video")
    ready = prepare_publish_package("YouTube", {"title": "Demo", "body": "Body", "video_path": str(clip)})
    assert video_asset_readiness("YouTube", ready)["size_bytes"] == 5
    remote = prepare_publish_package("TikTok", {"title": "Demo", "body": "Body", "video_url": "https://cdn.example.test/clip.mp4"})
    assert video_asset_readiness("TikTok", remote) == {"available": True, "source": "remote_url", "verified": False}
    assert video_asset_readiness("YouTube", remote)["available"] is False


def test_prepare_package_excludes_svg_placeholder_and_keeps_imported_image():
    package = prepare_publish_package("小红书", {"title": "A title", "body": "A post"}, media_assets=[
        {"platform": "小红书", "mime_type": "image/svg+xml", "data_uri": "data:image/svg+xml,placeholder", "source": "placeholder_svg"},
        {"platform": "小红书", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,abc", "source": "operator_import", "model_confirmed": False, "image_prompt": "RAG diagram"},
    ])
    assert package["media"] == [{"platform": "小红书", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,abc", "source": "operator_import", "model_confirmed": False, "image_prompt": "RAG diagram"}]


def test_prepare_package_keeps_only_target_platform_image():
    assets = [
        {"platform": "小红书", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,xhs"},
        {"platform": "X", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,x"},
    ]
    package = prepare_publish_package("X", {"title": "A title", "body": "A post"}, media_assets=assets)
    assert [asset["data_uri"] for asset in package["media"]] == ["data:image/jpeg;base64,x"]


def test_linkedin_official_adapter_rejects_multiple_images():
    package = prepare_publish_package("LinkedIn", {"title": "A title", "body": "A post"}, media_assets=[
        {"platform": "LinkedIn", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,abc"},
        {"platform": "LinkedIn", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,def"},
    ])
    try:
        dispatch_publish_package(package, env={"PLATFORM_LINKEDIN_ACCESS_TOKEN": "test-token", "PLATFORM_LINKEDIN_AUTHOR_URN": "urn:li:person:123", "PLATFORM_LINKEDIN_VERSION": "202609"})
    except DeliveryError as exc:
        assert exc.code == "PLATFORM_MEDIA_UNSUPPORTED"
    else:
        raise AssertionError("LinkedIn official adapter must not silently drop extra images")


def test_linkedin_uploads_image_and_waits_for_availability_before_post(monkeypatch):
    calls = []
    upload_url = "https://www.linkedin.com/dms-uploads/image-1/uploaded-image/0?token=signed"

    def fake_post(url, **kwargs):
        calls.append(("post", url, kwargs))
        if url.endswith("images?action=initializeUpload"):
            return httpx.Response(200, json={"value": {"uploadUrl": upload_url, "image": "urn:li:image:image-1"}})
        return httpx.Response(201, headers={"x-restli-id": "urn:li:share:123"})

    def fake_put(url, **kwargs):
        calls.append(("put", url, kwargs))
        return httpx.Response(201)

    def fake_get(url, **kwargs):
        calls.append(("get", url, kwargs))
        return httpx.Response(200, json={"status": "AVAILABLE"})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    monkeypatch.setattr(delivery.httpx, "put", fake_put)
    monkeypatch.setattr(delivery.httpx, "get", fake_get)
    package = prepare_publish_package("LinkedIn", {"title": "A title", "body": "A post"}, media_assets=[
        {"platform": "LinkedIn", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,/9j/", "alt": "RAG diagram"},
    ])
    result = dispatch_publish_package(package, env={
        "PLATFORM_LINKEDIN_ACCESS_TOKEN": "secret",
        "PLATFORM_LINKEDIN_AUTHOR_URN": "urn:li:person:abc123",
        "PLATFORM_LINKEDIN_VERSION": "202609",
    })
    assert result["external_id"] == "urn:li:share:123"
    assert [call[0] for call in calls] == ["post", "put", "get", "post"]
    assert calls[0][2]["json"] == {"initializeUploadRequest": {"owner": "urn:li:person:abc123"}}
    assert calls[1][1] == upload_url
    assert calls[1][2]["content"] == b"\xff\xd8\xff"
    assert calls[2][1] == "https://api.linkedin.com/rest/images/urn%3Ali%3Aimage%3Aimage-1"
    assert calls[3][2]["json"]["content"]["media"] == {"id": "urn:li:image:image-1", "altText": "RAG diagram"}


def test_linkedin_upload_failure_stops_post_creation(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append(url)
        return httpx.Response(200, json={"value": {
            "uploadUrl": "https://www.linkedin.com/dms-uploads/image-1/uploaded-image/0",
            "image": "urn:li:image:image-1",
        }})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    monkeypatch.setattr(delivery.httpx, "put", lambda url, **kwargs: httpx.Response(400))
    package = prepare_publish_package("LinkedIn", {"title": "A title", "body": "A post"}, media_assets=[
        {"platform": "LinkedIn", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,/9j/"},
    ])
    try:
        dispatch_publish_package(package, env={
            "PLATFORM_LINKEDIN_ACCESS_TOKEN": "secret",
            "PLATFORM_LINKEDIN_AUTHOR_URN": "urn:li:person:abc123",
            "PLATFORM_LINKEDIN_VERSION": "202609",
        })
    except DeliveryError as exc:
        assert exc.code == "PLATFORM_BRIDGE_REJECTED"
    else:
        raise AssertionError("LinkedIn post must not be created after image upload failure")
    assert calls == ["https://api.linkedin.com/rest/images?action=initializeUpload"]


def test_linkedin_rejects_external_upload_url_before_sending_token(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append(url)
        return httpx.Response(200, json={"value": {
            "uploadUrl": "https://uploads.example/dms-uploads/image-1",
            "image": "urn:li:image:image-1",
        }})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    monkeypatch.setattr(delivery.httpx, "put", lambda url, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected upload")))
    package = prepare_publish_package("LinkedIn", {"title": "A title", "body": "A post"}, media_assets=[
        {"platform": "LinkedIn", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,/9j/"},
    ])
    try:
        dispatch_publish_package(package, env={
            "PLATFORM_LINKEDIN_ACCESS_TOKEN": "secret",
            "PLATFORM_LINKEDIN_AUTHOR_URN": "urn:li:person:abc123",
            "PLATFORM_LINKEDIN_VERSION": "202609",
        })
    except DeliveryError as exc:
        assert exc.code == "PLATFORM_BRIDGE_UNKNOWN_RESULT"
    else:
        raise AssertionError("LinkedIn upload must reject an external host")
    assert calls == ["https://api.linkedin.com/rest/images?action=initializeUpload"]


def test_x_official_uploads_image_before_creating_post(monkeypatch):
    calls = []
    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        if url.endswith('/media/upload/initialize'):
            return httpx.Response(200, json={"data": {"id": "media-1"}})
        if url.endswith('/media-1/append'):
            return httpx.Response(204)
        if url.endswith('/media-1/finalize'):
            return httpx.Response(200, json={"data": {"id": "media-1"}})
        return httpx.Response(201, json={"data": {"id": "post-1"}})
    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    package = prepare_publish_package("X", {"title": "A title", "body": "A post", "thread": ["A post"]}, media_assets=[
        {"platform": "X", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,/9j/", "source": "codex_builtin_imagegen"},
    ])
    result = dispatch_publish_package(package, env={"PLATFORM_X_ACCESS_TOKEN": "test-token"})
    assert result["external_id"] == "post-1"
    assert [call[0] for call in calls] == [
        "https://api.x.com/2/media/upload/initialize",
        "https://api.x.com/2/media/upload/media-1/append",
        "https://api.x.com/2/media/upload/media-1/finalize",
        "https://api.x.com/2/tweets",
    ]
    assert calls[0][1]["json"] == {"total_bytes": 3, "media_type": "image/jpeg", "media_category": "tweet_image"}
    assert calls[1][1]["data"] == {"segment_index": "0"}
    assert calls[1][1]["files"]["media"][1] == b"\xff\xd8\xff"
    assert calls[3][1]["json"]["media"] == {"media_ids": ["media-1"]}
    assert "made_with_ai" not in calls[3][1]["json"]


def test_x_does_not_publish_text_when_image_upload_fails(monkeypatch):
    calls = []
    def fake_post(url, **kwargs):
        calls.append(url)
        return httpx.Response(400, json={"errors": [{"detail": "invalid image"}]})
    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    package = prepare_publish_package("X", {"title": "A title", "body": "A post"}, media_assets=[
        {"platform": "X", "mime_type": "image/png", "data_uri": "data:image/png;base64,iVBORw0KGgo="},
    ])
    try:
        dispatch_publish_package(package, env={"PLATFORM_X_ACCESS_TOKEN": "test-token"})
    except DeliveryError as exc:
        assert exc.code == "PLATFORM_BRIDGE_REJECTED"
    else:
        raise AssertionError("X image upload failure must stop post creation")
    assert calls == ["https://api.x.com/2/media/upload/initialize"]


def test_x_waits_for_nested_media_processing_before_creating_post(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append(("post", url, kwargs))
        if url.endswith("/initialize"):
            return httpx.Response(200, json={"data": {"id": "media-1"}})
        if url.endswith("/append"):
            return httpx.Response(204)
        if url.endswith("/finalize"):
            return httpx.Response(200, json={"data": {"id": "media-1", "processing_info": {"state": "pending", "check_after_secs": 0}}})
        return httpx.Response(201, json={"data": {"id": "post-1"}})

    def fake_get(url, **kwargs):
        calls.append(("get", url, kwargs))
        return httpx.Response(200, json={"data": {"id": "media-1", "processing_info": {"state": "succeeded"}}})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    monkeypatch.setattr(delivery.httpx, "get", fake_get)
    package = prepare_publish_package("X", {"title": "A title", "body": "A post"}, media_assets=[
        {"platform": "X", "mime_type": "image/jpeg", "data_uri": "data:image/jpeg;base64,/9j/"},
    ])
    result = dispatch_publish_package(package, env={"PLATFORM_X_ACCESS_TOKEN": "test-token"})
    assert result["external_id"] == "post-1"
    assert [kind for kind, _, _ in calls] == ["post", "post", "post", "get", "post"]
    assert calls[3][1] == "https://api.x.com/2/media/upload"
    assert calls[3][2]["params"] == {"command": "STATUS", "media_id": "media-1"}


def test_bridge_uses_redacted_connection_state():
    config = bridge_config("YouTube", {
        "PLATFORM_YOUTUBE_PUBLISH_URL": "http://127.0.0.1:9999/publish",
        "PLATFORM_YOUTUBE_ACCESS_TOKEN": "secret",
    })
    assert config.configured is True
    assert config.token_present is True
    assert config.publish_url.endswith("/publish")


def test_connection_probe_short_circuits_unconfigured_without_network(monkeypatch):
    monkeypatch.setattr(delivery.httpx, "get", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not call network")))
    result = probe_connection("X", {})
    assert result["status"] == "not_configured"
    assert result["code"] == "PLATFORM_CONNECTION_REQUIRED"


def test_connection_probe_uses_read_only_official_identity_endpoint(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, json={"data": {"id": "user-1"}})

    monkeypatch.setattr(delivery.httpx, "get", fake_get)
    result = probe_connection("X", {"PLATFORM_X_ACCESS_TOKEN": "secret"})
    assert result["status"] == "connected"
    assert calls[0][0] == "https://api.x.com/2/users/me"
    assert calls[0][1]["headers"]["Authorization"] == "Bearer secret"
    assert "secret" not in str(result)


def test_connection_probe_reports_rejected_without_returning_response_body(monkeypatch):
    monkeypatch.setattr(delivery.httpx, "get", lambda *args, **kwargs: httpx.Response(401, json={"error": "secret-token-echo"}))
    result = probe_connection("LinkedIn", {
        "PLATFORM_LINKEDIN_ACCESS_TOKEN": "secret",
        "PLATFORM_LINKEDIN_AUTHOR_URN": "urn:li:person:abc123",
        "PLATFORM_LINKEDIN_VERSION": "202609",
    })
    assert result["status"] == "rejected"
    assert result["code"] == "PLATFORM_CREDENTIALS_REJECTED"
    assert "secret-token-echo" not in str(result)


def test_x_uses_official_endpoint_when_only_user_token_is_configured(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(201, json={"data": {"id": "tweet-1"}})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    package = prepare_publish_package("X", {"title": "A title", "body": "A post"})
    result = dispatch_publish_package(package, env={"PLATFORM_X_ACCESS_TOKEN": "secret"})
    assert result["external_id"] == "tweet-1"
    assert result["transport"] == "official_api"
    assert calls[0][0] == "https://api.x.com/2/tweets"
    assert calls[0][1]["headers"]["Authorization"] == "Bearer secret"


def test_x_thread_failure_preserves_partial_object_ids(monkeypatch):
    responses = iter([
        httpx.Response(201, json={"data": {"id": "tweet-1"}}),
        httpx.Response(429, json={"title": "rate limit"}),
    ])

    monkeypatch.setattr(delivery.httpx, "post", lambda url, **kwargs: next(responses))
    package = prepare_publish_package("X", {
        "title": "Thread", "body": "first", "thread": ["first", "second"],
    })
    try:
        dispatch_publish_package(package, env={"PLATFORM_X_ACCESS_TOKEN": "secret"})
    except DeliveryError as exc:
        assert exc.code == "PLATFORM_BRIDGE_REJECTED"
        assert exc.details["partial_external_ids"] == ["tweet-1"]
    else:
        raise AssertionError("thread failure should preserve the ID already created")


def test_youtube_official_resumable_upload_requires_and_uses_video_asset(monkeypatch, tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"fake-video")
    calls = []

    def fake_post(url, **kwargs):
        calls.append(("post", url, kwargs))
        return httpx.Response(200, headers={"location": "https://upload.youtube.test/session"})

    def fake_put(url, **kwargs):
        calls.append(("put", url, kwargs))
        return httpx.Response(200, json={"id": "youtube-1"})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    monkeypatch.setattr(delivery.httpx, "put", fake_put)
    package = prepare_publish_package("YouTube", {
        "title": "A walkthrough", "body": "A practical post", "video_path": str(video),
    })
    result = dispatch_publish_package(package, env={"PLATFORM_YOUTUBE_ACCESS_TOKEN": "secret"})
    assert result["external_id"] == "youtube-1"
    assert result["transport"] == "official_api"
    assert calls[0][1] == "https://www.googleapis.com/upload/youtube/v3/videos"
    assert calls[0][2]["params"]["uploadType"] == "resumable"
    assert calls[1][1] == "https://upload.youtube.test/session"


def test_tiktok_direct_post_uses_creator_privacy_and_public_video_url(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        if url.endswith("creator_info/query/"):
            return httpx.Response(200, json={"data": {"privacy_level_options": ["SELF_ONLY"]}, "error": {"code": "ok"}})
        return httpx.Response(200, json={"data": {"publish_id": "tiktok-1"}, "error": {"code": "ok"}})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    package = prepare_publish_package("TikTok", {
        "title": "A short", "body": "A practical script", "video_url": "https://cdn.example.test/video.mp4",
    })
    result = dispatch_publish_package(package, env={
        "PLATFORM_TIKTOK_ACCESS_TOKEN": "secret", "PLATFORM_TIKTOK_PRIVACY_LEVEL": "SELF_ONLY",
    })
    assert result["external_id"] == "tiktok-1"
    assert result["transport"] == "official_api"
    assert calls[1][0] == "https://open.tiktokapis.com/v2/post/publish/video/init/"
    assert calls[1][1]["json"]["post_info"]["privacy_level"] == "SELF_ONLY"
    assert calls[1][1]["json"]["source_info"] == {"source": "PULL_FROM_URL", "video_url": "https://cdn.example.test/video.mp4"}


def test_douyin_official_upload_then_create_uses_user_token_and_video_id(monkeypatch, tmp_path):
    video = tmp_path / "douyin.mp4"
    video.write_bytes(b"fake-video")
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        if url.endswith("/video/upload/"):
            return httpx.Response(200, json={"data": {"video": {"video_id": "v-dy-1"}}, "extra": {"error_code": 0}})
        return httpx.Response(200, json={"data": {"item_id": "item-dy-1"}, "extra": {"error_code": 0}})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    package = prepare_publish_package("抖音", {
        "title": "一个工程笔记", "body": "展示输入和失败边界", "video_path": str(video),
    })
    result = dispatch_publish_package(package, env={"PLATFORM_DOUYIN_ACCESS_TOKEN": "secret"})
    assert result["external_id"] == "item-dy-1"
    assert result["video_id"] == "v-dy-1"
    assert result["transport"] == "official_api"
    assert calls[0][0] == "https://open.douyin.com/video/upload/"
    assert calls[0][1]["headers"]["access-token"] == "secret"
    assert calls[1][0] == "https://open.douyin.com/video/create/"
    assert calls[1][1]["json"] == {"video_id": "v-dy-1", "text": "一个工程笔记\n\n展示输入和失败边界"}


def test_official_video_adapter_stops_without_a_video_asset():
    package = prepare_publish_package("YouTube", {"title": "A title", "body": "A post"})
    try:
        dispatch_publish_package(package, env={"PLATFORM_YOUTUBE_ACCESS_TOKEN": "secret"})
    except DeliveryError as exc:
        assert exc.code == "VIDEO_ASSET_REQUIRED"
    else:
        raise AssertionError("YouTube must not treat text-only content as an uploaded video")


def test_linkedin_official_endpoint_requires_author_urn(monkeypatch):
    package = prepare_publish_package("LinkedIn", {"title": "A title", "body": "A post"})
    config = bridge_config("LinkedIn", {"PLATFORM_LINKEDIN_ACCESS_TOKEN": "secret"})
    assert config.configured is False
    try:
        dispatch_publish_package(package, env={"PLATFORM_LINKEDIN_ACCESS_TOKEN": "secret"})
    except DeliveryError as exc:
        assert exc.code == "PLATFORM_CONNECTION_REQUIRED"
    else:
        raise AssertionError("LinkedIn author URN and version should be required")


def test_linkedin_uses_versioned_posts_api(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(201, headers={"x-restli-id": "urn:li:share:123"})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    package = prepare_publish_package("LinkedIn", {"title": "A title", "body": "A post"})
    result = dispatch_publish_package(package, env={
        "PLATFORM_LINKEDIN_ACCESS_TOKEN": "secret",
        "PLATFORM_LINKEDIN_AUTHOR_URN": "urn:li:person:abc123",
        "PLATFORM_LINKEDIN_VERSION": "202603",
    })
    assert result["external_id"] == "urn:li:share:123"
    assert calls[0][0] == "https://api.linkedin.com/rest/posts"
    assert calls[0][1]["headers"]["Linkedin-Version"] == "202603"
    assert calls[0][1]["json"]["commentary"] == "A title\n\nA post"


def test_connection_catalog_distinguishes_native_and_custom_paths():
    rows = {row["platform"]: row for row in connection_catalog({
        "PLATFORM_X_ACCESS_TOKEN": "token",
        "PLATFORM_YOUTUBE_PUBLISH_URL": "http://bridge.test/publish",
        "PLATFORM_YOUTUBE_ACCESS_TOKEN": "token",
    })}
    assert rows["X"]["mode"] == "official_api"
    assert rows["X"]["transport"] == "official_api"
    assert rows["YouTube"]["mode"] == "api_bridge"
    assert rows["YouTube"]["transport"] == "custom_bridge"


def test_custom_bridge_requires_a_platform_object_id(monkeypatch):
    def fake_post(url, **kwargs):
        return httpx.Response(202, json={"accepted": True})

    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    package = prepare_publish_package("YouTube", {"title": "A title", "body": "A post"})
    try:
        dispatch_publish_package(package, env={
            "PLATFORM_YOUTUBE_PUBLISH_URL": "http://bridge.test/publish",
            "PLATFORM_YOUTUBE_ACCESS_TOKEN": "secret",
        })
    except DeliveryError as exc:
        assert exc.code == "PLATFORM_BRIDGE_UNKNOWN_RESULT"
    else:
        raise AssertionError("a bridge response without an object ID must remain unconfirmed")


def test_unknown_platform_is_rejected():
    try:
        bridge_config("unknown", {})
    except DeliveryError as exc:
        assert exc.code == "UNSUPPORTED_PLATFORM"
    else:
        raise AssertionError("unknown platform should be rejected")


def test_tiktok_status_query_distinguishes_submission_from_public_post(monkeypatch):
    calls = []
    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, json={"data": {"status": "PUBLISH_COMPLETE", "publicaly_available_post_id": []}, "error": {"code": "ok"}})
    monkeypatch.setattr(delivery.httpx, "post", fake_post)
    result = delivery.fetch_publish_status("TikTok", "publish-1", env={"PLATFORM_TIKTOK_ACCESS_TOKEN": "secret"})
    assert result["status"] == "published"
    assert result["publicly_available"] is False
    assert result["external_id"] == "publish-1"
    assert calls[0][0].endswith("/post/publish/status/fetch/")
    assert calls[0][1]["json"] == {"publish_id": "publish-1"}


def test_youtube_status_query_waits_until_processed(monkeypatch):
    responses = iter([
        httpx.Response(200, json={"items": [{"id": "video-1", "status": {"uploadStatus": "uploaded", "privacyStatus": "private"}, "processingDetails": {"processingStatus": "processing"}}]}),
        httpx.Response(200, json={"items": [{"id": "video-1", "status": {"uploadStatus": "processed", "privacyStatus": "private"}, "processingDetails": {"processingStatus": "succeeded"}}]}),
    ])
    monkeypatch.setattr(delivery.httpx, "get", lambda *args, **kwargs: next(responses))
    env = {"PLATFORM_YOUTUBE_ACCESS_TOKEN": "secret"}
    assert delivery.fetch_publish_status("YouTube", "video-1", env=env)["status"] == "processing"
    completed = delivery.fetch_publish_status("YouTube", "video-1", env=env)
    assert completed["status"] == "published"
    assert completed["privacy_status"] == "private"
