"""Browser projections over shared state and local process primitives."""
from __future__ import annotations

from infra.foundation.local_json import state_lock as state_lock, update_json as update_json
from packages.local_state.json_records import os as os
from packages.contracts.browser_state import POST_SUBMIT as POST_SUBMIT, ACTIVE as ACTIVE, merge_job as merge_job, merge_session as merge_session
from packages.local_state.processes import runtime_identity as runtime_identity, process_state as process_state, psutil as psutil


def recover_job(record: dict) -> dict:
    runtime = process_state(record)
    if runtime != 'stopped':
        return record
    status = record.get('status')
    if status in {'submitting_publish', 'verification_required', 'draft_prepared'}:
        return {**record, 'status':'submitted_unknown', 'runtime_state':runtime, 'requires_requery':True,
                'recovery_action':'check_previous_submission', 'error':'会话进程已停止，原任务可能已提交，请先核实平台结果'}
    if status in ACTIVE:
        return {**record, 'status':'failed', 'runtime_state':runtime, 'recovery_action':'reopen_session',
                'error':'会话进程已停止，任务尚未进入自动提交阶段；请确认旧窗口已关闭，再重新打开账号重试'}
    return record


def session_runtime(record: dict) -> dict:
    runtime = process_state(record)
    result = {**record, 'runtime_state':runtime}
    if runtime == 'stopped':
        result['browser_running'] = False
        result['message'] = '本机登录记录已保存；会话进程已停止，请确认旧窗口已关闭，下次打开时重新检查登录'
        result['recovery_action'] = 'reopen_session'
        if result.get('status') == 'browser_running':
            result['status'] = 'pending'
    if result.get('status') == 'login_required':
        result.update(message='需要在该账号的独立浏览器中重新登录', recovery_action='login')
    if result.get('last_publish_status') in POST_SUBMIT:
        result['recovery_action'] = 'check_previous_submission'
        result['message'] = (result.get('message') or '本机登录记录已保存') + '；最近一次提交须先核实，重新登录不会重新发布'
    return result
