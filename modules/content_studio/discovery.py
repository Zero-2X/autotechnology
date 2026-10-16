"""Inspectable discovery signals, not predictions of ranking or platform reach."""
from urllib.parse import urlsplit


def discovery_report(content):
    source=content.get('sourceRecord') or content.get('source') or {}
    if not isinstance(source,dict):source={}
    variants=content.get('variants') or []
    entity=(content.get('geo') or {}).get('entity') or content.get('title') or (content.get('canonical') or {}).get('title') or ''
    url=source.get('source_url') or ''
    valid_url=urlsplit(url).scheme in {'http','https'} and bool(urlsplit(url).netloc)
    rows=[]
    for variant in variants:
        body=variant.get('body') or ''
        checks=[{'key':'source','label':'有可追溯来源和摘录','passed':bool(valid_url and source.get('excerpt'))},
            {'key':'citation','label':'发布文案保留来源链接','passed':bool(valid_url and url in body)},
            {'key':'entity','label':'标题与正文保留准确主题名称','passed':bool(entity and entity in (variant.get('title') or '') and entity in body)},
            {'key':'readable','label':'有可独立阅读的解释正文','passed':len(body.strip())>=80}]
        rows.append({'platform':variant.get('platform'),'checks':checks})
    return {'entity':entity,'source_url':url,'platforms':rows,
        'note':'这些检查帮助读者与搜索系统理解和回查内容；不代表事实已获验证，也不能预测推荐流量、收录或 AI 引用。',
        'guidance_url':'https://developers.google.com/search/docs/fundamentals/creating-helpful-content'}
