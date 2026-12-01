"""Process-local, short-lived grants for the authenticated media download route."""
import hmac
import json
import re
import secrets
import time


DOWNLOAD_TICKET_SECONDS = 60
_TICKET = re.compile(r'([0-9]{1,16})\.([0-9a-f]{64})')


class MediaDownloadTickets:
    def __init__(self, *, clock=time.monotonic):
        self._secret = secrets.token_bytes(32)
        self._clock = clock

    def _signature(self, expires, ticket_id, record, actor, session_hash):
        claims = [expires, ticket_id, actor, session_hash, *(record[key] for key in (
            'org_id', 'id', 'object_ref', 'created_at', 'content_hash', 'size_bytes', 'content_type', 'lifecycle_revision',
        ))]
        return hmac.digest(self._secret, json.dumps(claims, separators=(',', ':')).encode(), 'sha256').hex()

    def issue(self, ticket_id, record, *, actor, session_hash):
        expires = int(self._clock()) + DOWNLOAD_TICKET_SECONDS
        return f'{expires}.{self._signature(expires, ticket_id, record, actor, session_hash)}'

    def permits(self, token, ticket_id, record, *, actor, session_hash):
        match = _TICKET.fullmatch(token) if isinstance(token, str) else None
        if match is None:
            return False
        expires = int(match[1])
        return self._clock() < expires and hmac.compare_digest(
            match[2], self._signature(expires, ticket_id, record, actor, session_hash),
        )
