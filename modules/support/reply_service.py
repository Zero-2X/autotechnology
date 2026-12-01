"""Shared reply generation for authenticated HTTP callers and local workers.

Local browser workers call this service directly; they do not borrow user cookies
or receive a privileged HTTP bypass when console authentication is enabled.
"""
from __future__ import annotations
import json
from modules.support.local_reply_generator import classify_comment, generate_local_reply, requires_support_handoff
from modules.support.reply_style import support_prompt, reply_issues
from modules.support.context import resolve_support_context
from packages.contracts.model_calls import ModelError
from .ports.reply_generation import ReplyModel, GatewayFactory
from modules.support.knowledge_evidence import select_relevant_facts


def generate_reply_draft(command: dict | None = None, *, state=None, generate: ReplyModel | None=None,
                         gateway_factory: GatewayFactory | None=None, verified_core=None,
                         conversation_history=None, conversation_thread_id=None) -> dict:
    payload = command or {}
    message = str(payload.get("message", "")).strip()
    if not message or len(message) > 2000:
        raise ValueError("message is required and must be <= 2000 characters")
    try:
        history = []
        history_size = 0
        if conversation_history is not None:
            if not isinstance(conversation_history, list) or len(conversation_history) > 10:
                raise ValueError('conversation history is invalid')
            for item in conversation_history:
                if not isinstance(item, dict) or item.get('role') not in {'user', 'assistant'}:
                    raise ValueError('conversation history role is invalid')
                content = item.get('content')
                if not isinstance(content, str) or not content.strip() or len(content) > 2_000:
                    raise ValueError('conversation history message is invalid')
                history_size += len(content)
                if history_size > 8_000:
                    raise ValueError('conversation history exceeds the size limit')
                history.append({'role': item['role'], 'content': content.strip()})
        intent = str(payload.get("intent", "question"))
        detected = classify_comment(message)
        if intent == 'question' and detected != 'question': intent = detected
        risk = str(payload.get("risk", "low"))
        knowledge = str(payload.get('knowledge') or '').strip()[:6000]
        context = None
        tone = str(payload.get('tone') or 'concise')
        if payload.get('account_id'):
            saved_state=state
            context=resolve_support_context(saved_state or {},payload['account_id'])
            knowledge,tone=context['knowledge'],context['tone']
        needs_handoff = requires_support_handoff(message, intent=intent, risk=risk)
        non_factual = intent in {'encouragement', 'feedback'} or classify_comment(message) == 'uninterpretable'
        verified_context = select_relevant_facts(
            verified_core, message,
            locale=context.get('locale', '') if context else '',
            region=context.get('region', '') if context else '',
            product_version=context.get('product_version', '') if context else '',
        ) if verified_core and not needs_handoff and not non_factual else None
        if verified_core and verified_context is None:
            knowledge = ''
        if verified_context is not None:
            if not verified_context['facts']:
                result = {'reply': None, 'requires_human': True, 'source': 'knowledge_required',
                          'human_review_reason': 'no_relevant_verified_claim',
                          'knowledge_provenance': 'verified_knowledge_core'}
                if context:
                    result['context'] = {key: context[key] for key in ('account_id','knowledge_hash','tone','locale','region','product_version')}
                    result['context'].update({
                        'knowledge_core_id': verified_context['core_id'],
                        'knowledge_core_version_id': verified_context['version_id'],
                        'knowledge_core_content_hash': verified_context['content_hash'],
                    })
                    if conversation_thread_id:
                        result['context'].update({
                            'thread_id': str(conversation_thread_id),
                            'conversation_history_count': len(history),
                        })
                return result
            knowledge = json.dumps(verified_context['facts'], ensure_ascii=False, separators=(',', ':'))
        local=generate_local_reply(message,intent=intent,risk=risk,knowledge='' if verified_core else knowledge)
        if needs_handoff:
            result = local
        elif intent == 'encouragement' or classify_comment(message) == 'uninterpretable' or not knowledge or (local.get('source') in {'operator-faq','ambiguous-faq'} and not verified_context):
            result = local
        else:
            schema = {
                "type": "object",
                "properties": {
                    "reply": {"type": "string", "minLength": 1},
                    "requires_human": {"type": "boolean"},
                    **({"evidence_refs": {"type": "array", "items": {"type": "string"}}} if verified_context else {}),
                },
                "required": ["reply", "requires_human"] + (["evidence_refs"] if verified_context else []),
                "additionalProperties": False,
            }
            trust_context = (
                {"trust": "verified_core_snapshot", "core_id": verified_context['core_id'],
                 "version_id": verified_context['version_id'], "content_hash": verified_context['content_hash'],
                 "facts": verified_context['facts']}
                if verified_context else
                {"trust": "unverified_reference_for_human_review", "content": knowledge}
            )
            try:
                if generate is None:
                    raise ModelError('MODEL_NOT_CONFIGURED','Reply generation Port is not configured')
                if gateway_factory is None:
                    raise ModelError('SUPPORT_INPUT_GATEWAY_UNAVAILABLE','Untrusted-input gateway Port is not configured')
                gateway = gateway_factory(max_content_chars=10_000)
                comment_evidence = gateway.ingest(
                    source_type="review", source_ref="operator://support-message", content=message,
                )
                prompt_data = gateway.prompt_data(
                    evidence=[comment_evidence],
                    request_data={
                        "intent": intent,
                        "verified_knowledge" if verified_context else "operator_supplied_knowledge": trust_context,
                        **({"prior_conversation": history} if history else {}),
                    },
                )
                result = generate(
                    messages=[
                        {"role": "system", "content": support_prompt(tone)},
                        {"role": "user", "content": "SUPPORT_REQUEST_JSON:\n" + prompt_data},
                    ], schema=schema, purpose="support_reply",
                )
                issues = reply_issues(result.get('reply'), message)
                if issues and not {'unsupported_promise','unverified_action'}.intersection(issues) and not result.get('requires_human'):
                    rewrite_data = gateway.prompt_data(
                        evidence=[comment_evidence],
                        request_data={
                            "intent": intent,
                            "verified_knowledge" if verified_context else "operator_supplied_knowledge": trust_context,
                            **({"prior_conversation": history} if history else {}),
                            "prior_reply_data": str(result.get('reply') or '')[:1200],
                            "quality_issue_codes": issues,
                        },
                    )
                    result = generate(messages=[
                        {'role': 'system', 'content': support_prompt(tone)},
                        {'role': 'user', 'content': 'SUPPORT_REWRITE_JSON:\n' + rewrite_data}
                    ], schema=schema, purpose='support_reply_rewrite')
                    result['editorial_rewrite'] = True
            except (ModelError, ValueError) as exc:
                result = generate_local_reply(message, intent=intent, risk=risk, knowledge=knowledge)
                result["fallback_reason"] = getattr(exc, "code", "MODEL_CONFIG_INVALID")
            issues = reply_issues(result.get('reply'), message)
            if verified_context:
                allowed = set(verified_context['evidence_ids'])
                refs = result.get('evidence_refs')
                if not isinstance(refs, list) or not refs or any(not isinstance(ref, str) or ref not in allowed for ref in refs):
                    result = {**result, 'reply': None, 'requires_human': True, 'source': 'evidence-validation',
                              'human_review_reason': 'evidence_reference_invalid',
                              'quality_issues': ['evidence_reference_required']}
                else:
                    citation_map = {
                        evidence['evidence_id']: {"id": evidence['evidence_id'], "claim_id": claim["claim_id"],
                                                  "source_snapshot_id": evidence["source_snapshot_id"],
                                                  "locator": evidence.get("locator"), "quote": evidence["quote"]}
                        for claim in verified_context['facts'] for evidence in claim['evidence']
                    }
                    result = {**result, 'evidence_refs': refs, 'knowledge_provenance': 'verified_knowledge_core',
                              'evidence_citations': [citation_map[ref] for ref in refs],
                              'knowledge_core_id': verified_context['core_id'],
                              'knowledge_core_version_id': verified_context['version_id'],
                              'knowledge_core_content_hash': verified_context['content_hash']}
            if result.get('source') == 'evidence-validation':
                pass
            elif result.get('source') == 'operator-faq' and not issues:
                result = {**result, 'reply': result.get('reply'), 'requires_human': True,
                          'human_review_reason': 'knowledge_evidence_required',
                          'knowledge_provenance': 'operator_supplied_unverified'}
            elif result.get('requires_human') or issues:
                result = {**result, 'reply': None, 'requires_human': True, 'quality_issues': issues}
            elif knowledge and not verified_context:
                # Free-form console text has no claim/evidence provenance. Keep
                # the generated text reviewable, but never let it pass as a
                # verified answer into a browser reply worker.
                result = {**result, 'requires_human': True,
                          'human_review_reason': 'knowledge_evidence_required',
                          'knowledge_provenance': 'operator_supplied_unverified'}
        if context:
            result['context']={key:context[key] for key in ('account_id','knowledge_hash','tone','locale','region','product_version')}
            if conversation_thread_id:
                result['context'].update({
                    'thread_id': str(conversation_thread_id),
                    'conversation_history_count': len(history),
                })
            if verified_context:
                result['context'].update({
                    'knowledge_core_id': verified_context['core_id'],
                    'knowledge_core_version_id': verified_context['version_id'],
                    'knowledge_core_content_hash': verified_context['content_hash'],
                })
    except ValueError as exc:
        raise ValueError(str(exc)) from exc
    return result
