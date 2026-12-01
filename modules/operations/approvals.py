"""The existing console approval requirements, shared with browser workers."""
from collections.abc import Mapping


def require_publish_approval(record: Mapping | None, platform: str) -> None:
    approval = record.get('approval') if isinstance(record, Mapping) else None
    if (
        not isinstance(record, Mapping) or record.get('status') != 'ready'
        or not isinstance(approval, Mapping)
        or not str(approval.get('reviewedAt', '')).strip()
        or not all(approval.get(key) is True for key in ('facts_checked', 'style_checked', 'rights_checked', 'media_checked'))
        or platform not in (approval.get('platforms') if isinstance(approval.get('platforms'), list) else [])
    ):
        raise ValueError('内容缺少当前平台的人工复核记录，请重新审批')
