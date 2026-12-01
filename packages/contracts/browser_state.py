"""Pure browser delivery state contract. Owner: team/distribution. No I/O."""
POST_SUBMIT = frozenset({'submitting_publish', 'publish_submitted', 'submitted_unknown', 'verification_required'})
ACTIVE = frozenset({'browser_starting', 'command_queued', 'browser_running', 'preparing', 'retrying_publish_surface', 'visibility_prepared'})


def merge_job(old: dict, changes: dict) -> dict:
    result = {**old, **changes}
    if changes.get('status') in ACTIVE | POST_SUBMIT | {'draft_prepared'}:
        result.pop('launch_not_started', None)
    before, after = old.get('status'), result.get('status')
    if before == 'verified':
        result.update({key: old[key] for key in ('external_id', 'verification_source', 'confirmation') if key in old})
        result.update(status='verified', requires_requery=False)
    elif before == 'publish_submitted' and after != 'publish_submitted':
        result.update(status='publish_submitted', requires_requery=True)
    elif before in POST_SUBMIT and after not in POST_SUBMIT:
        # The current runner can positively report that no submit button was
        # found. This exception cannot clear a previously unknown outcome.
        if not (before == 'submitting_publish' and changes.get('submission_not_attempted') is True):
            result.update(status='submitted_unknown', requires_requery=True)
    elif before == 'draft_prepared' and after in {'failed', 'login_required', 'browser_closed'}:
        result.update(status='submitted_unknown', requires_requery=True)
    if result.get('requires_requery') and result.get('status') in {'failed', 'login_required', 'operator_action_required'}:
        result['status'] = 'submitted_unknown'
    if result.get('status') in {'submitted_unknown', 'verification_required', 'publish_submitted'}:
        result['requires_requery'] = True
    return result


def merge_session(old: dict, changes: dict) -> dict:
    changes = dict(changes)
    before, after = old.get('last_publish_status'), changes.get('last_publish_status')
    if before in POST_SUBMIT and after is not None:
        if after not in POST_SUBMIT:
            for field in ('last_publish_job_id', 'last_publish_status', 'last_publish_at', 'publish_performed'):
                changes.pop(field, None)
        elif old.get('last_publish_job_id') == changes.get('last_publish_job_id'):
            changes['last_publish_status'] = merge_job({'status': before}, {'status': after})['status']
            if before == 'publish_submitted' and after != 'publish_submitted':
                changes.pop('publish_performed', None)
    return {**old, **changes}
