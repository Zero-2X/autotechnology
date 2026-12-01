"""One bounded scan and at most one verified reply on selected owned videos."""
from __future__ import annotations
import argparse
import asyncio
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playwright.async_api import async_playwright
from adapters.douyin.inbox import CommentBindingError, DouyinCommentOperator
from adapters.douyin.comment_jobs import read_state, store_for, targets_for, worker_error_summary
from adapters.platform_browser.operator import claim_session_dir
from modules.operations import LOCAL_ORG_ID, OperationsPolicyStore
from modules.operations.account_health import OperationBlocked, ensure_browser_action, observe_browser_health, platform_risk_notice
from modules.support.local_reply_generator import classify_comment, generate_local_reply, requires_support_handoff
from modules.support.context import resolve_support_context, support_context_matches
from modules.support.knowledge_evidence import load_bound_core
from modules.support.reply_service import generate_reply_draft
from modules.model_gateway.console_provider import generate_structured
from modules.agent.tools import ToolGateway
from modules.knowledge import KnowledgeCoreService, KnowledgeError
from apps.workspace_services import create_source_library as ContentSourceLibrary

spec = importlib.util.spec_from_file_location('platform_runner', ROOT / 'scripts/open-platform-session.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def generate_reply(command, state, comment):
    intent = classify_comment(comment['text'])
    context=resolve_support_context(state,command['account_id'])
    if requires_support_handoff(comment['text']) or intent in {'encouragement', 'uninterpretable'}:
        return generate_local_reply(comment['text'], intent=intent)
    binding=(state.get('settings',{}).get('supportKnowledgeCore') or {}).get(command['account_id'])
    if binding:
        library=ContentSourceLibrary(ROOT/'.local/source-library.sqlite3')
        try:
            core_service=KnowledgeCoreService(connection=library.connection, transaction_lock=library.lock)
            verified_core=load_bound_core(state,command['account_id'],core_service,org_id=str(LOCAL_ORG_ID))
            if verified_core is None:
                raise KnowledgeError('SUPPORT_CORE_BINDING_INVALID','account core binding is missing')
            return generate_reply_draft({'account_id': command['account_id'], 'message': comment['text'],
                'intent': intent, 'risk': 'low'}, state=state, generate=generate_structured, gateway_factory=ToolGateway, verified_core=verified_core)
        except KnowledgeError as exc:
            return {'reply':None,'requires_human':True,'source':'knowledge_required',
                    'human_review_reason':exc.code,
                    'context':{key:context[key] for key in ('account_id','knowledge_hash','tone')}}
        finally:
            library.close()
    try:
        return generate_reply_draft({'account_id': command['account_id'], 'message': comment['text'], 'intent': intent, 'risk': 'low'}, state=state, generate=generate_structured, gateway_factory=ToolGateway)
    except Exception:
        result=generate_local_reply(comment['text'], intent=intent)
        result['context']={key:context[key] for key in ('account_id','knowledge_hash','tone')}
        return result


def reply_context_current(result, account_id):
    """Re-read the durable binding and evidence; any read failure stops sending."""
    try:
        state=read_state(ROOT)
        accounts=[row for row in state.get('accounts',[]) if row.get('id')==account_id and row.get('status')!='demo']
        if len(accounts)!=1 or accounts[0].get('platform')!='抖音':return False
        if not (result.get('context') or {}).get('knowledge_core_id'):
            return support_context_matches(result,state,account_id)
        library=ContentSourceLibrary(ROOT/'.local/source-library.sqlite3')
        try:
            return support_context_matches(result,state,account_id,
                knowledge_core_service=KnowledgeCoreService(connection=library.connection, transaction_lock=library.lock),org_id=LOCAL_ORG_ID)
        finally:
            library.close()
    except Exception:
        return False


async def execute(command):
    store = store_for(ROOT)
    job_id, account_id = command['job_id'], command['account_id']
    out = ROOT / '.local/support-browser' / job_id
    sent_count, scanned = 0, 0
    generated_count = 0
    active_claim = None
    ctx = None
    page = None
    phase = 'validate_targets'
    policy_path = ROOT / '.local/operations-policy.json'
    async def risk_pause():
        # Do not mistake a visitor quoting a warning for a platform warning.
        if not await platform_risk_notice(page):
            return False
        policy_store = OperationsPolicyStore(policy_path)
        policy_store.observe_health(account_id,'restricted',reason='平台页面出现风险提示，已暂停账号自动动作')
        store.update_job(job_id, 'risk_paused', {'reason': '平台出现账号风险提示，自动发布和回复已暂停'})
        return True
    try:
        ensure_browser_action(ROOT,account_id,'scan',minimum_revision=command.get('operations_policy_revision',0))
        # Re-resolve server-controlled targets, never trust the queued title/ID.
        policy = OperationsPolicyStore(policy_path).get()
        account, targets = targets_for(read_state(ROOT), policy, account_id)
        if targets != command['targets']: raise CommentBindingError('WATCH_TARGETS_CHANGED')
        async with async_playwright() as runtime:
            try:
                phase = 'browser_launch'
                ctx = await runtime.chromium.launch_persistent_context(str(claim_session_dir('抖音', account_id, ROOT)),
                    headless=False, executable_path=runner._installed_chromium(), viewport={'width': 1440, 'height': 960})
                for target in targets:
                    current_state = read_state(ROOT)
                    guard = OperationsPolicyStore(policy_path).guard(action='reply', account_key=account_id, state=current_state, content_id=target['content_id'])
                    if not guard['allowed']:
                        store.update_job(job_id, 'policy_paused', {'reason': '；'.join(guard['reasons'])}); return
                    operator = DouyinCommentOperator(target['video_id'])
                    page = await ctx.new_page()
                    operator.attach(page)
                    # Navigate to management and follow its actual comment link.
                    phase = 'home_navigation'
                    await page.goto(runner.profile_for('抖音').home_url, wait_until='domcontentloaded')
                    phase = 'login_check'
                    if not await runner._wait_for_login(page, runner.profile_for('抖音'), seconds=15):
                        store.update_job(job_id, 'login_required', {'reason': '请在专用抖音窗口重新登录'}); return
                    phase = 'content_navigation'
                    await runner._click_first(page, ('text=内容管理',))
                    cards = page.locator('[class*="video-card-new-"]').filter(has_text=target['title'])
                    await cards.first.wait_for(state='visible', timeout=60000)
                    if await cards.count() != 1: raise CommentBindingError('VIDEO_CARD_NOT_UNIQUE')
                    phase = 'comment_navigation'
                    async with ctx.expect_page() as new_page:
                        await cards.locator('[data-comment-entry-guide-target="true"]').click()
                    comment_page = await new_page.value
                    operator.attach(comment_page)
                    page = comment_page
                    await page.wait_for_load_state('domcontentloaded')
                    phase = 'comment_scan'
                    comments = await operator.roots(page)
                    # Listener may attach after the new tab's initial request.
                    if not comments:
                        await page.reload(wait_until='domcontentloaded')
                        comments = await operator.roots(page)
                    operator.validate_page(page)
                    if await risk_pause(): return
                    await runner._write_page_diagnostics(page, out, stage='scan-' + target['video_id'])
                    for comment in comments[:100]:
                        store.ingest(account_id, target['content_id'], comment)
                    scanned += len(comments[:100])
                    receipts = {c['comment_id']: c for c in store.comments(account_id)}
                    for comment in comments[:100]:
                        receipt = receipts[comment['id']]
                        if receipt['status'] in {'dispatching', 'outcome_unknown'} and receipt.get('reply'):
                            verified = await operator.verify_reply(page, comment, receipt['reply'])
                            if verified:
                                store.update(account_id, comment['id'], 'verified', reply_id=verified['id'], reason='刷新官方评论页已确认回复')
                            continue
                        if receipt['status'] not in {'pending', 'deferred'}: continue
                        if comment['reply_count']:
                            store.update(account_id, comment['id'], 'already_replied', reason='已有回复，保留现有对话'); continue
                        if sent_count or generated_count >= 3: continue
                        current_state = read_state(ROOT)
                        phase = 'reply_generation'
                        result = await asyncio.to_thread(generate_reply, command, current_state, comment)
                        generated_count += 1
                        reply = str(result.get('reply') or '').strip()
                        if result.get('requires_human') or not reply:
                            store.update(account_id, comment['id'], 'escalated', reason='敏感问题或缺少已核实知识'); continue
                        try:
                            phase = 'reply_prepare'
                            send = await operator.prepare_reply(page, comment, reply)
                        except CommentBindingError as exc:
                            store.update(account_id, comment['id'], 'escalated', reason=str(exc)); continue
                        if await risk_pause(): return
                        # Re-read pause/account settings immediately before any click.
                        fresh_policy_store = OperationsPolicyStore(policy_path)
                        guard = fresh_policy_store.guard(action='reply', account_key=account_id, state=read_state(ROOT), content_id=target['content_id'])
                        if not guard['allowed']:
                            store.update_job(job_id, 'policy_paused', {'reason': '；'.join(guard['reasons'])}); return
                        if not reply_context_current(result,account_id):
                            store.update(account_id,comment['id'],'deferred',reason='账号知识或回复口吻已更新，下一轮重新生成');continue
                        policy = fresh_policy_store.get()
                        controls = policy['reply_controls']
                        claimed, reason = store.claim(account_id, comment['id'], reply, daily_limit=controls['daily_reply'],
                            interval=controls['min_reply_interval_seconds'], timezone_name=policy['timezone'])
                        if not claimed:
                            if reason != 'already_handled': store.update(account_id, comment['id'], 'deferred', reason=reason)
                            continue
                        active_claim = comment['id']
                        await runner._write_page_diagnostics(page, out, stage='reply-prepared')
                        phase = 'reply_send'
                        try:
                            ensure_browser_action(ROOT,account_id,'reply',content_id=target['content_id'],minimum_revision=command.get('operations_policy_revision',0))
                        except OperationBlocked as exc:
                            store.release_unattempted(account_id,comment['id'])
                            active_claim=None
                            store.update_job(job_id,'policy_paused',{'reason':str(exc)})
                            return
                        # Preparation/diagnostics may await long enough for a
                        # binding or evidence change after the earlier check.
                        if not reply_context_current(result,account_id):
                            store.release_unattempted(account_id,comment['id'])
                            active_claim=None
                            store.update(account_id,comment['id'],'deferred',reason='发送前知识、证据或账号绑定已变化，请重新核对')
                            continue
                        await send.click()
                        sent_count += 1
                        # Once clicked, every error is an unknown outcome, never a retry.
                        store.update(account_id, comment['id'], 'outcome_unknown', reason='已点击发送，等待刷新回查')
                        if await risk_pause(): return
                        phase = 'reply_verify'
                        verified = await operator.verify_reply(page, comment, reply)
                        await runner._write_page_diagnostics(page, out, stage='reply-verified' if verified else 'reply-unconfirmed')
                        if verified:
                            store.update(account_id, comment['id'], 'verified', reply_id=verified['id'], reason='刷新官方评论页已确认回复')
                        active_claim = None
                        # One send per cycle, even when more incoming comments exist.
                        break
                    await page.close()
                store.update_job(job_id, 'completed', {'scanned': scanned, 'send_clicks': sent_count})
            finally:
                if ctx: await ctx.close()
    except Exception as exc:
        if active_claim: store.update(account_id, active_claim, 'outcome_unknown', reason='发送期间中断，需要回查；禁止自动重发')
        # Avoid persisting Playwright exceptions which can contain authenticated URLs.
        status = 'binding_failed' if isinstance(exc, CommentBindingError) else 'failed'
        diagnostic={'reason':str(exc),'phase':phase} if isinstance(exc,CommentBindingError) else worker_error_summary(exc,phase)
        store.update_job(job_id, status, {**diagnostic, 'scanned': scanned, 'send_clicks': sent_count})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--job', required=True)
    args = parser.parse_args()
    asyncio.run(execute(json.loads(Path(args.job).read_text(encoding='utf-8'))))
