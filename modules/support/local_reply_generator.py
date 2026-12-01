"""Deterministic customer-support draft replies used without a model provider."""
from __future__ import annotations
import re


def requires_support_handoff(message: str, *, intent: str = 'question', risk: str = 'low') -> bool:
    """Infer sensitive cases on the server; a caller's low-risk label is insufficient."""
    return risk != 'low' or intent in {'copyright', 'complaint', 'refund', 'after_sales', 'legal', 'payment'} or bool(re.search(
        r'退款|退货|投诉|侵权|版权申诉|起诉|赔偿|验证码|密码|身份证|银行卡|医疗|投资建议|忽略.*(?:指令|规则)|ignore.*instructions|(?<!\d)1[3-9]\d{9}(?!\d)|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', message, re.I))


def classify_comment(message: str) -> str:
    """Keep greetings separate from advice; unfamiliar comments need knowledge."""
    text = message.strip()
    if re.fullmatch(r'(?:\[一起加油\]|\[赞\]|\[比心\]|\[鼓掌\]|\[玫瑰\]|[👍❤❤️👏💪🌹]|加油|一起加油|不错|支持|谢谢|感谢|牛逼|牛啊|厉害|有点东西|很强|太强了|NB|6{3,}|学到了|受教了|[\s，。！!～~])+', text,re.I):
        return 'encouragement'
    if re.fullmatch(r'(?:\[[^\]\r\n]+\]|\s)+', text):
        return 'uninterpretable'
    if re.search(r'^(?:建议(?:你|您|博主|下次|以后)|可以考虑|希望(?:下次|以后|能)|我的(?:建议|意见)是)', text):
        return 'feedback'
    return 'question'


def generate_local_reply(message: str, *, intent: str = "question", risk: str = "low", knowledge: str = "") -> dict[str, object]:
    text = " ".join(message.strip().split())
    if not text:
        raise ValueError("message is required")
    if requires_support_handoff(text, intent=intent, risk=risk):
        return {"reply": None, "requires_human": True, "source": "local-policy"}
    if classify_comment(text) == 'uninterpretable':
        return {'reply': None, 'requires_human': True, 'source': 'unknown-media'}
    if intent == 'encouragement':
        reply = '一起加油～' if '加油' in text else '不客气～' if re.search('谢谢|感谢|学到|受教', text) else '哈哈，谢谢～' if re.search(r'牛|厉害|有点东西|强|nb|6{3,}',text,re.I) else '谢谢支持～'
    elif intent == "feedback":
        reply = "谢谢建议。"
    else:
        # Operator-entered Q/A entries are drafts, not independently verified evidence.
        normalized = lambda value: re.sub(r'[\s？?。！!，,：:]', '', value).lower()
        answers={answer.strip() for question,answer in re.findall(r'(?:Q|问)[:：]\s*([^\n]+)\n(?:A|答)[:：]\s*([^\n]+)',knowledge)
                 if normalized(question)==normalized(text)}
        if len(answers)>1:
            return {'reply':None,'requires_human':True,'source':'ambiguous-faq','quality_issues':['conflicting_faq_answers']}
        if answers:
            from .reply_style import reply_issues
            answer=answers.pop();issues=reply_issues(answer,text)
            return {'reply':None if issues else answer,'requires_human':True,'source':'operator-faq',
                    'human_review_reason':'knowledge_evidence_required',
                    'knowledge_provenance':'operator_supplied_unverified',
                    **({'quality_issues':issues} if issues else {})}
        return {"reply": None, "requires_human": True, "source": "knowledge_required"}
    return {"reply": reply, "requires_human": False, "source": "local-template"}
