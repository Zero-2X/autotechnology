import httpx
import pytest

from packages.source_fetch.public_fetch import (
    PublicFetchError,
    fetch_public_snapshot,
    validate_public_url,
)


def test_rejects_private_and_loopback_hosts():
    for url in (
        "http://127.0.0.1/x",
        "http://localhost/x",
        "http://10.0.0.5/x",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/x",
    ):
        with pytest.raises(PublicFetchError) as info:
            validate_public_url(url)
        assert info.value.code in {
            "INVALID_SOURCE_URL",
            "SOURCE_PRIVATE_NETWORK_BLOCKED",
            "SOURCE_HOST_UNRESOLVED",
        }


def test_rejects_credentials_and_non_http_schemes():
    for url in ("ftp://example.com/x", "https://user:pw@example.com/x"):
        with pytest.raises(PublicFetchError):
            validate_public_url(url)


def test_host_only_resolution_does_not_add_default_ports():
    # explicit IP literal keeps this test offline and deterministic
    assert validate_public_url("https://93.184.216.34/article") == "93.184.216.34"


def test_fetch_returns_readable_text_and_hash():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html; charset=utf-8"},
            text="<html><title>Hot news</title><main><p>Model X released.</p></main></html>",
        )

    snapshot = fetch_public_snapshot(
        "https://93.184.216.34/article",
        transport=httpx.MockTransport(handler),
    )
    assert snapshot["title"] == "Hot news"
    assert "Model X released." in snapshot["excerpt"]
    assert snapshot["http_status"] == 200
    assert len(snapshot["content_hash"]) == 64
    assert snapshot["url"] == "https://93.184.216.34/article"


def test_fetch_fails_closed_on_redirect_and_error():
    def redirect(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://elsewhere.test/"})

    with pytest.raises(PublicFetchError) as info:
        fetch_public_snapshot("https://93.184.216.34/a", transport=httpx.MockTransport(redirect))
    assert info.value.code == "SOURCE_REDIRECT_REQUIRES_REVIEW"

    def failure(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with pytest.raises(PublicFetchError) as info:
        fetch_public_snapshot("https://93.184.216.34/b", transport=httpx.MockTransport(failure))
    assert info.value.code == "SOURCE_FETCH_FAILED"
