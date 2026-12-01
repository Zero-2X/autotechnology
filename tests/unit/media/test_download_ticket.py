from modules.media.download_ticket import DOWNLOAD_TICKET_SECONDS, MediaDownloadTickets


def test_ticket_expires_and_cannot_move_between_assets_or_tenants():
    now = [100.0]
    tickets = MediaDownloadTickets(clock=lambda: now[0])
    record = {'org_id': 'org', 'id': 'asset', 'object_ref': 'private://org/asset',
              'created_at': 'v1', 'content_hash': 'a' * 64, 'size_bytes': 4, 'content_type': 'image/png',
              'lifecycle_revision': 0}
    subject = {'actor': 'user', 'session_hash': 'session'}
    ticket_id = 'a' * 32
    token = tickets.issue(ticket_id, record, **subject)
    assert tickets.permits(token, ticket_id, record, **subject)
    assert not tickets.permits(token, ticket_id, {**record, 'id': 'different'}, **subject)
    assert not tickets.permits(token, ticket_id, {**record, 'org_id': 'different'}, **subject)
    assert not tickets.permits(token, ticket_id, {**record, 'content_hash': 'b' * 64}, **subject)
    assert not tickets.permits(token, ticket_id, {**record, 'lifecycle_revision': 1}, **subject)
    now[0] += DOWNLOAD_TICKET_SECONDS
    assert not tickets.permits(token, ticket_id, record, **subject)
