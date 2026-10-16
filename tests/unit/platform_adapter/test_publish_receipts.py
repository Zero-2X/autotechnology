from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from modules.platforms.receipts import PublishReceiptStore
from modules.platforms.reconciliation import reconcile_pending_receipts


def test_only_one_concurrent_request_can_claim_a_publish(tmp_path):
    store = PublishReceiptStore(tmp_path / "publish-receipts.sqlite3")
    key = ("CNT-1", "TikTok", "account-1", "review-1")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: store.reserve(key)[0], range(4)))
    assert results.count(True) == 1
    assert store.get(key)["state"] == "dispatching"
    store.finish(key, {"status": "submitted", "external_id": "publish-1"})
    assert PublishReceiptStore(store.path).get(key)["result"]["external_id"] == "publish-1"


def test_background_reconciliation_waits_then_verifies_without_resubmitting(tmp_path):
    store = PublishReceiptStore(tmp_path / "publish-receipts.sqlite3")
    key = ("CNT-1", "TikTok", "account-1", "review-1")
    store.reserve(key)
    store.finish(key, {"status": "submitted", "external_id": "publish-1"})
    calls = []
    statuses = iter([
        {"status": "processing", "platform_status": "PROCESSING_UPLOAD", "external_id": "publish-1"},
        {"status": "published", "platform_status": "PUBLISH_COMPLETE", "external_id": "publish-1", "publicly_available": False},
    ])
    def fake_fetch(platform, identifier):
        calls.append((platform, identifier))
        return next(statuses)
    now = datetime(2026, 9, 29, tzinfo=timezone.utc)
    env = {"PLATFORM_TIKTOK_ACCESS_TOKEN": "test-token"}
    first = reconcile_pending_receipts(store, {key}, env=env, fetch=fake_fetch, now=now)
    assert first[0]["status"] == "processing"
    assert store.get(key)["state"] == "submitted"
    assert reconcile_pending_receipts(store, {key}, env=env, fetch=fake_fetch, now=now + timedelta(seconds=10)) == []
    final = reconcile_pending_receipts(store, {key}, env=env, fetch=fake_fetch, now=now + timedelta(seconds=31))
    assert final[0]["status"] == "published"
    assert store.get(key)["state"] == "verified"
    assert store.get(key)["result"]["verification"]["publicly_available"] is False
    assert calls == [("TikTok", "publish-1"), ("TikTok", "publish-1")]


def test_background_reconciliation_checks_one_receipt_per_account(tmp_path):
    store = PublishReceiptStore(tmp_path / "publish-receipts.sqlite3")
    keys = {(f"CNT-{number}", "YouTube", "account-1", f"review-{number}") for number in range(2)}
    for key in keys:
        store.reserve(key)
        store.finish(key, {"status": "submitted", "external_id": key[0]})
    calls = []
    def fake_fetch(platform, identifier):
        calls.append(identifier)
        return {"status": "failed", "platform_status": "rejected", "external_id": identifier}
    env = {"PLATFORM_YOUTUBE_ACCESS_TOKEN": "test-token"}
    outcomes = reconcile_pending_receipts(store, keys, env=env, fetch=fake_fetch)
    assert len(outcomes) == len(calls) == 1
    assert sorted(store.get(key)["state"] for key in keys) == ["failed", "submitted"]
    assert reconcile_pending_receipts(store, set(), env=env, fetch=fake_fetch) == []
    assert len(calls) == 1


def test_background_reconciliation_skips_unconfigured_connection(tmp_path):
    store = PublishReceiptStore(tmp_path / "publish-receipts.sqlite3")
    key = ("CNT-1", "TikTok", "account-1", "review-1")
    store.reserve(key)
    store.finish(key, {"status": "submitted", "external_id": "publish-1"})
    assert reconcile_pending_receipts(
        store, {key}, env={}, fetch=lambda *_: (_ for _ in ()).throw(AssertionError("unexpected external call"))
    ) == []
    assert store.get(key)["state"] == "submitted"
