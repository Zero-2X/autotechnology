"""Poll official video status for submissions already accepted by a platform."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from .delivery import BridgeConfig, DeliveryError, bridge_config, fetch_publish_status
from .receipts import PublishReceiptStore


def reconcile_pending_receipts(
    store: PublishReceiptStore,
    active_keys: set[tuple[str, str, str, str]],
    *,
    env: Mapping[str, str] | None = None,
    fetch: Callable[[str, str], dict[str, Any]] = fetch_publish_status,
    now: datetime | None = None,
) -> list[dict[str, str]]:
    """Check at most one submission per account per 30-second cycle."""
    instant = now or datetime.now(timezone.utc)
    candidates = []
    for receipt in store.list_receipts():
        key = (receipt["content_id"], receipt["platform"], receipt["account_id"], receipt["approval_revision"])
        if key not in active_keys or receipt["state"] != "submitted" or receipt["platform"] not in {"TikTok", "YouTube"}:
            continue
        result = receipt.get("result") or {}
        identifier = str(result.get("external_id") or "")
        if not identifier:
            continue
        checked_at = str((result.get("verification") or {}).get("checked_at") or "")
        try:
            last_checked = datetime.fromisoformat(checked_at) if checked_at else None
            if last_checked and last_checked.tzinfo and (instant - last_checked).total_seconds() < 30:
                continue
        except ValueError:
            pass
        candidates.append((checked_at, receipt, key, identifier))
    candidates.sort(key=lambda item: item[0])
    selected_accounts: set[str] = set()
    outcomes: list[dict[str, str]] = []
    for _, receipt, key, identifier in candidates:
        account_id = receipt["account_id"]
        if account_id in selected_accounts:
            continue
        selected_accounts.add(account_id)
        config: BridgeConfig = bridge_config(receipt["platform"], env)
        if not config.configured or config.transport != "official_api":
            continue
        try:
            verification = fetch(receipt["platform"], identifier)
        except DeliveryError as exc:
            verification = {"status": "processing", "error_code": exc.code}
        verification = {**verification, "checked_at": instant.isoformat()}
        store.record_verification(key, verification)
        outcomes.append({"content_id": receipt["content_id"], "platform": receipt["platform"], "status": verification["status"]})
    return outcomes


__all__ = ["reconcile_pending_receipts"]
