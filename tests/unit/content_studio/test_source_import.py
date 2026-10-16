import httpx

from modules.content_studio.source_import import MAX_SOURCE_BYTES, SourceImportError, fetch_source_snapshot


def test_source_snapshot_extracts_readable_html_without_scripts():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html; charset=utf-8"},
            text="<html><title>RAG notes</title><script>ignore()</script><main>Keep this field note.</main></html>",
        )

    source = fetch_source_snapshot("https://93.184.216.34/article", transport=httpx.MockTransport(handler))
    assert source["title"] == "RAG notes"
    assert source["excerpt"] == "RAG notes Keep this field note."
    assert source["rights_status"] == "review_required"
    assert len(source["content_hash"]) == 64


def test_source_snapshot_prefers_article_content_over_page_chrome():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html; charset=utf-8"},
            text="<html><title>Field note</title><nav>Sign in Pricing</nav><main><h1>Failure boundary</h1><p>Keep this experiment.</p></main><footer>Terms</footer></html>",
        )

    source = fetch_source_snapshot("https://93.184.216.34/article", transport=httpx.MockTransport(handler))
    assert source["excerpt"] == "Field note Failure boundary Keep this experiment."
    assert "Sign in" not in source["excerpt"]
    assert "Terms" not in source["excerpt"]


def test_source_snapshot_rejects_private_hosts():
    try:
        fetch_source_snapshot("http://127.0.0.1/private")
    except SourceImportError as exc:
        assert exc.code == "SOURCE_PRIVATE_NETWORK_BLOCKED"
    else:
        raise AssertionError("private source host should be rejected")


def test_source_snapshot_requires_review_for_redirects():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://93.184.216.34/next"})

    try:
        fetch_source_snapshot("https://93.184.216.34/redirect", transport=httpx.MockTransport(handler))
    except SourceImportError as exc:
        assert exc.code == "SOURCE_REDIRECT_REQUIRES_REVIEW"
    else:
        raise AssertionError("redirect should not be followed silently")


def test_source_snapshot_rejects_oversized_response_before_reading_body():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/plain", "content-length": str(MAX_SOURCE_BYTES + 1)},
            content=b"ignored",
        )

    try:
        fetch_source_snapshot("https://93.184.216.34/large", transport=httpx.MockTransport(handler))
    except SourceImportError as exc:
        assert exc.code == "SOURCE_TOO_LARGE"
    else:
        raise AssertionError("oversized source should be rejected before body processing")
