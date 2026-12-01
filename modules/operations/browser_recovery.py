"""Project existing browser jobs into recovery actions without starting work."""
from packages.local_state.processes import process_state
from packages.local_state.ports import ProcessProbe


class BrowserRecovery:
    def __init__(self, store, read_generic, read_xhs, *, process_status: ProcessProbe = process_state):
        self.store, self.read_generic, self.read_xhs = store, read_generic, read_xhs
        self.process_status = process_status

    def refresh(self):
        records = []
        for row in self.store.list_records():
            key = (row['content_id'], row['platform'], row['account_id'])
            result = row.get('result') or {}
            if row.get('job_id') and row['state'] != 'verified':
                try:
                    observed = self.read_xhs(row['job_id']) if row['platform'] == '小红书' else self.read_generic(row['platform'], row['job_id'])
                    if not isinstance(observed, dict) or observed.get('account_key') != row['account_id'] or observed.get('job_id') != row['job_id'] or observed.get('platform', row['platform']) != row['platform']:
                        raise ValueError('browser job identity mismatch')
                    result = observed
                except (OSError, ValueError):
                    result = {'status': 'submitted_unknown', 'requires_requery': True, 'error': '原任务记录不可用，请到平台核实结果'}
                self.store.record_status(row['job_id'], result)
                row = self.store.get(key)
                if row.get('result'):
                    result = row['result']
            retryable = self.store.can_retry(row)
            status = result.get('status') or ('launch_pending' if self.process_status(row.get('owner', {})) == 'running' else 'launch_unknown')
            if row['state'] == 'verified':
                result, status = row['result'], 'verified'
            records.append({**{k: row[k] for k in ('content_id', 'platform', 'account_id', 'job_id')},
                            'status': status, 'retryable': retryable,
                            'recovery_action': 'retry_pre_submit' if retryable else 'confirmed' if status == 'verified' else 'wait_existing_job' if status in {'browser_starting', 'command_queued', 'preparing', 'browser_running', 'visibility_prepared', 'launch_pending'} else 'check_previous_submission',
                            'verification_source': result.get('verification_source'), 'external_id': result.get('external_id'),
                            'confirmation': result.get('confirmation'), 'requires_requery': not retryable and status != 'verified',
                            # Full browser diagnostics and authenticated URLs do not belong in this projection.
                            'result': {k: result[k] for k in ('status', 'job_id', 'requires_requery', 'external_id', 'verification_source', 'confirmation') if k in result}})
        return records
