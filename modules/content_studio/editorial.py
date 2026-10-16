"""Bounded editorial checks. Signals for revision, never proof of truth or reach."""
import re

VERSION = 'editorial-signals-v2'


def editorial_issues(output, command):
    source = str(command.get('source_text') or '')
    audience = command.get('audience_type') or 'general'
    issues = []
    openings = {}
    variants = output.get('variants') or []
    for item in variants:
        if not isinstance(item, dict): continue
        platform = str(item.get('platform') or '')
        fields = {'title':str(item.get('title') or ''), 'body': str(item.get('body') or '')}
        for index,scene in enumerate(item.get('storyboard') or []):
            if not isinstance(scene,dict): continue
            for key in ('voiceover','on_screen','subtitle'):
                fields[f'storyboard.{index}.{key}']=str(scene.get(key) or '')
            fields[f'storyboard.{index}.motion_items']=' / '.join(str(v) for v in scene.get('motion_items',[]))
        def add(code,field,excerpt):
            issues.append({'platform':platform,'field':field,'code':code,'excerpt':excerpt[:160]})
        for field,text in fields.items():
            if field in {'title','body'}:
                if re.search(r'^(?:本文|这篇文章|今天我们|在本文中)(?:将|会|带你|为你)', text.strip()):
                    add('generic_ai_opening',field,text)
                if re.search(r'(?:首先|其次|最后|综上所述|总的来说|值得注意的是|需要强调的是)', text) and text.count('。') < 5:
                    add('formulaic_structure',field,text)
                if re.search(r'赋能|闭环|抓手|沉淀|矩阵|颗粒度|方法论|赛道|链路', text) and audience == 'general':
                    add('jargon_heavy',field,text)
                if len(re.findall(r'[，,]', text)) >= 8 and len(re.findall(r'[。！？!?]', text)) <= 2:
                    add('run_on_sentence',field,text[:160])
            for match in re.finditer(r'(?:官方|原文|介绍|文档|来源).{0,20}(?:没有|未提供|未给出).{0,16}(?:数字|实测|数据|准确率|速度|价格|费用)',text):
                if match.group() not in source: add('source_absence_claim',field,match.group())
            if source and command.get('rights_basis')!='own' and re.search(r'我(?:们)?(?:亲测|实测|测了|试了|用了[一二三四五六七八九十\d]+[天周月])',text):
                add('unverified_experience',field,text)
            for match in re.finditer(r'(?:准确率|正确率|延迟|响应时间|accuracy|latency)[^。！？!?\n]{0,16}?([0-9]+(?:\.[0-9]+)?)\s*(%|ms|毫秒)',text,re.I):
                prefix=re.split(r'[。！？!?\n]',text[:match.start()])[-1]
                source_compact=re.sub(r'\s+','',source).lower()
                units=('ms','毫秒') if match.group(2).lower() in {'ms','毫秒'} else ('%',)
                if not any(match.group(1)+unit in source_compact for unit in units) and not re.search(r'假设|示意|例如|hypothetical|suppose',prefix,re.I):
                    add('performance_number_without_source',field,match.group())
            affirmative=re.sub(r'(?:不能|无法|并不|不)保证(?:正确|涨粉|流量)|(?:并非|不是|不)绝对不会(?:选错|出错)','',text)
            if re.search(r'亲测封神|闭眼入|绝对不会(?:选错|出错)|保证(?:正确|涨粉|流量)|一文看懂|颠覆一切',affirmative):
                add('unsupported_hype',field,text)
            if re.search(r'综上所述|赋能|闭环|值得注意的是|in conclusion|unlock the power',text,re.I):
                add('template_tone',field,text)
            if audience=='general' and sum(text.count(term) for term in ('适用边界','业务判断','结构化决策','输出约束','前提条件'))>=5:
                add('dense_terminology',field,text)
        body=fields['body'].strip()
        opening_text=next((str(s.get('voiceover') or s.get('on_screen') or '') for s in item.get('storyboard',[]) if isinstance(s,dict) and (s.get('voiceover') or s.get('on_screen'))),body)
        opening=re.sub(r'[^\w\u4e00-\u9fff]','',re.split(r'[。！？!?\n]',opening_text)[0]).lower()
        if len(opening)>=18:
            if opening in openings:add('repeated_opening','body',body[:100])
            else:openings[opening]=platform
        # Old variants without a production plan remain compatible.
        if 'storyboard' in item and platform in {'抖音','YouTube','TikTok'} and len(item.get('storyboard') or [])<3:
            add('missing_storyboard','storyboard','视频平台至少需要三个有内容的镜头')
        if item.get('storyboard') and platform in {'抖音','YouTube','TikTok'} and command.get('video_duration'):
            actual=sum(s.get('duration_seconds',0) for s in item['storyboard'] if isinstance(s,dict))
            if abs(actual-command['video_duration'])>2:
                add('video_duration_mismatch','storyboard',f"目标 {command['video_duration']} 秒，分镜合计 {actual} 秒")
        if command.get('video_style')=='motion_graphics':
            layouts=[s.get('motion_layout') for s in item.get('storyboard',[]) if isinstance(s,dict)]
            if any(layouts[i] and layouts[i]==layouts[i+1]==layouts[i+2] for i in range(len(layouts)-2)):
                add('repetitive_motion_layout','storyboard','连续三个镜头使用相同布局，请根据内容改变构图')
    return issues[:30]


def attach_editorial_quality(result, command):
    issues=editorial_issues(result,command)
    quality=result['quality']
    quality['editorial_check_version']=VERSION
    quality['editorial_issues']=issues
    quality['source_excerpt_available']=bool(command.get('source_text'))
    human_codes={'generic_ai_opening','formulaic_structure','jargon_heavy','run_on_sentence','template_tone','dense_terminology'}
    human_issues=[item for item in issues if item.get('code') in human_codes]
    quality['reader_interest']={
        'score': max(0, 100 - min(80, len(human_issues)*18)),
        'issues': human_issues[:12],
        'style': command.get('writing_style') or 'natural',
        'status': 'needs_rewrite' if human_issues else 'ready',
    }
    if issues:
        quality['risk_flags'].append('editorial_issues_pending')
        quality['editorial_score']=min(quality['editorial_score'],64)
        quality['readiness_score']=min(quality['readiness_score'],64)
        quality['score']=min(quality['score'],64)
        quality['editorial_score_band']=quality['score_band']='blocked'
    return result
