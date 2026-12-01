"""Editorial choices and production plans, independent of image generation."""
from .shot_library import SHOT_LIBRARY, shot_guidance, infer_shot_type, validate_shot_sequence
AUDIENCES = {
    'general': ('普通读者', '从日常可代入的场景讲起；每次只解释一个术语，不讲接口细节。'),
    'developer': ('开发者', '给出输入、输出约束、错误样本和验证动作；示例明确标为假设，不虚构接口和性能。'),
    'buyer': ('企业客户', '说明适用业务、接入前提、责任边界和评估成本；不编造报价、ROI、客户案例或销售承诺。'),
}
WRITING_STYLES = {
    'natural': ('自然口语', '像真实作者发帖：先说人话，再补必要信息；句子长短有变化，允许有个人判断和具体细节。'),
    'playful': ('轻松俏皮', '可以有轻微调侃、反问和生活化比喻，但不油腻、不夸大、不牺牲事实准确性。'),
    'sharp': ('利落直接', '开头先给结论或冲突，少铺垫，短句为主；每个判断都配一个具体依据。'),
    'professional': ('克制专业', '适合严肃主题：表达清楚、少套话，保留人的判断和边界，不写成公文。'),
}

def infer_writing_style(command):
    """Choose a reader-facing voice from the brief; explicit enum is an override."""
    explicit = command.get('writing_style')
    if explicit in WRITING_STYLES:
        return explicit, '用户指定'
    topic = f"{command.get('topic','')} {command.get('source_text','')}".lower()
    audience = command.get('audience_type') or 'general'
    form = command.get('content_form') or 'scene'
    platforms = set(command.get('platforms') or [])
    if audience == 'buyer' or any(word in topic for word in ('合规','采购','成本','风险','政策','安全')):
        return 'professional', '主题涉及决策、风险或合规'
    if audience == 'developer' or form in {'comparison','myth_check','deep_demo'}:
        return 'sharp', '主题需要先给结论再展示证据'
    if any(platform in platforms for platform in ('抖音','TikTok','小红书')) or any(word in topic for word in ('日常','体验','好用','避坑','入门')):
        return 'playful', '平台和主题适合生活化表达'
    return 'natural', '默认采用自然口语'
FORMATS = {
    'deep_demo': ('实录深度分析', '围绕一个可复现的问题：展示输入和环境、关键操作、观察结果、失败或反例、适用限制。每章提出新证据，不延长空镜头。未提供实录时写待拍摄计划，禁止声称已经亲测。'),
    'scene': ('场景故事', '用一个明确标为假设的场景贯穿：遇到问题、作出选择、解释局限。'),
    'comparison': ('选择对比', '围绕一个选择解释两种做法各自的用途与代价，不用虚构跑分或胜负。'),
    'myth_check': ('误解拆解', '围绕一个真实可解释的误解，展示错误直觉、解释原因、给出检查办法。'),
    'source_digest': ('技术速读', '从来源挑一个有用的新判断，解释影响和限制，不罗列全部功能。'),
}
VISUAL_STYLES = {
    'editorial': ('杂志插画', 'bold editorial illustration, tactile shapes, one focal object, warm off-white and cobalt'),
    'comic': ('情景漫画', 'expressive original editorial comic, consistent characters, clear action and uncluttered background'),
    'paper_cut': ('纸艺信息图', 'layered cut-paper infographic, large contrasting shapes, cream, charcoal and coral'),
    'documentary': ('生活场景', 'natural documentary-style staged everyday workspace, believable light, no fake screenshots'),
}


def creative_brief(command):
    result = {}
    for key, choices, default in [('audience_type', AUDIENCES, 'general'), ('content_form', FORMATS, 'scene'), ('visual_style', VISUAL_STYLES, 'editorial')]:
        value = command.get(key) or default
        if value not in choices:
            raise ValueError(f'unsupported {key}: {value}')
        result[key] = value
        result[key + '_label'] = choices[value][0]
    writing_style, reason = infer_writing_style(command)
    result['writing_style'] = writing_style
    result['writing_style_label'] = WRITING_STYLES[writing_style][0]
    result['writing_style_reason'] = reason
    result['video_style'] = command.get('video_style') or 'motion_graphics'
    result['narration_mode'] = command.get('narration_mode') or 'none'
    result['video_duration'] = command.get('video_duration') or 45
    result['bilingual_subtitles'] = command.get('bilingual_subtitles', False)
    if type(result['bilingual_subtitles']) is not bool:
        raise ValueError('bilingual_subtitles must be a boolean')
    if result['video_style'] not in {'image_sequence', 'motion_graphics', 'screen_recording'}:
        raise ValueError('unsupported video_style')
    if result['narration_mode'] not in {'none', 'script'}:
        raise ValueError('unsupported narration_mode')
    if type(result['video_duration']) is not int or result['video_duration'] not in {15, 30, 45, 60, 120, 180, 300}:
        raise ValueError('video_duration must be 15, 30, 45, 60, 120, 180 or 300')
    if result['video_style'] == 'screen_recording':
        result['narration_mode'] = 'none'
    if result['bilingual_subtitles'] and result['video_style'] != 'motion_graphics':
        raise ValueError('bilingual subtitles are currently supported for motion graphics')
    return result


def creative_instruction(brief):
    duration = brief.get('video_duration', 45)
    count = max(3, (duration + 14) // 15)
    narration = ('视频只用字幕，voiceover必须为空字符串；subtitle写一句解释，不能把长口播塞进字幕。'
                 if brief.get('narration_mode') == 'none' else 'voiceover写可朗读的短句；subtitle是较短的屏幕解释。')
    motion = ('动态视频每段提供motion_layout和motion_items。布局可选statement（一个重点，items为空）、'
              'process（2-3个有先后关系的短标签）、comparison（恰好2个对比项）、checklist（2-3个检查项）。'
              '至少使用两种布局，同一种布局最多连续两段。前两秒给出具体疑问或结果，不用产品百科开场。'
              'subtitle每段尽量不超过45字，标签每项最多24字，必须与该段事实或假设场景吻合；不要硬塞三点。'
              'visual_prompt只用一句短话描述元素如何移动，不写长插画提示，不逐段重复风格、配色或限制。'
              if brief.get('video_style') == 'motion_graphics' else '每条visual_prompt说明主体、动作、构图。')
    shot_structure = ('\n技术解释镜头库（每段填写 shot_type）：' + shot_guidance() +
                      '。45秒短视频建议用4–6段并让镜头角色随内容变化；不必机械包含全部类型。开场提出问题，随后用过程/对比解释，选用证据或限制，最后收束。'
                      'hook只放在首段，close只放在末段；其他镜头可按事实需要组合。shot_type 必须与其绑定布局相符；旧稿兼容由系统补齐。') if brief.get('video_style') == 'motion_graphics' else ''
    bilingual = ('中英双语字幕已开启：每个 storyboard 段落都要保留主语言 on_screen/subtitle，并额外填写 on_screen_secondary 与 subtitle_secondary。'
                 '主语言跟随该平台变体 locale；次语言在 zh-CN 和 en-US 间切换。逐段表达同一个意思，不增添事实；每条 headline 最多 30 字、每条字幕最多 35 字，两种语言都要短、自然、可读。') \
        if brief.get('bilingual_subtitles') else ''
    return ('受众要求：' + AUDIENCES[brief['audience_type']][1] + '\n写作风格：' + WRITING_STYLES[brief.get('writing_style','natural')][1] +
            '\n内容形式：' + FORMATS[brief['content_form']][1] +
            '\n视觉风格：' + VISUAL_STYLES[brief['visual_style']][1] +
            '\n图文平台生成3-5页 visual_plan，每页只讲一个判断，caption是可叠加的短文案，visual_prompt是具体画面。'
            f'视频平台生成{count}-{max(6,count)}段 storyboard，总时长约{duration}秒（允许相差2秒），每段2-15秒；on_screen每段最多30字。'
            + narration + motion + bilingual +
            ('实录模式：visual_prompt写需要录下的具体操作和关注区域；没有录屏证据就标为待拍摄，不编造实测。按问题、输入、操作、观察、反例、限制组织章节。' if brief.get('video_style') == 'screen_recording' else '') +
            '视频body写发布描述，storyboard写画面内容，不把镜头编号塞进正文。无关数组留空。'
            '镜头应有变化，不能每段都是抽象蓝色卡片；图像只创建提示词，不声称已生成。'
            '每条视觉提示词说明主体、动作、构图；不要求复制来源截图、商标或第三方图片。'
            '正文必须像真实用户发帖：避免“本文将”“首先其次最后”“值得注意的是”“赋能、闭环、抓手、沉淀”等模板词；不要为了显得完整而补空泛总结。' + shot_structure)


def plan_fields(brief=None):
    def array(properties):
        return {'type': 'array', 'maxItems': 6, 'items': {'type': 'object', 'properties': properties,
            'required': list(properties), 'additionalProperties': False}}
    fields = {
        'visual_plan': array({'caption': {'type': 'string'}, 'visual_prompt': {'type': 'string'}}),
        'storyboard': array({'duration_seconds': {'type': 'number', 'minimum': 2, 'maximum': 15},
            'voiceover': {'type': 'string'}, 'on_screen': {'type': 'string'}, 'visual_prompt': {'type': 'string'}}),
    }
    fields['storyboard']['maxItems'] = 30
    fields['storyboard']['items']['properties']['shot_type'] = {
        'type': 'string', 'enum': list(SHOT_LIBRARY),
    }
    fields['storyboard']['items']['required'].append('shot_type')
    if (brief or {}).get('video_style') == 'motion_graphics' or (brief or {}).get('narration_mode') == 'none':
        scene = fields['storyboard']['items']
        scene['properties'].update({'subtitle': {'type': 'string', 'maxLength': 80},
            'motion_layout': {'type': 'string', 'enum': ['statement', 'process', 'comparison', 'checklist']},
            'motion_items': {'type': 'array', 'maxItems': 3, 'items': {'type': 'string', 'maxLength': 24}}})
        scene['required'].extend(['subtitle', 'motion_layout', 'motion_items'])
        if (brief or {}).get('bilingual_subtitles'):
            scene['properties']['subtitle']['maxLength'] = 60
            scene['properties'].update({'on_screen_secondary': {'type': 'string', 'maxLength': 60},
                'subtitle_secondary': {'type': 'string', 'maxLength': 60}})
            scene['required'].extend(['on_screen_secondary', 'subtitle_secondary'])
        if (brief or {}).get('video_style') == 'motion_graphics':
            scene['properties']['visual_prompt']['maxLength'] = 140
            scene['properties']['on_screen']['maxLength'] = 60
        if (brief or {}).get('narration_mode') == 'none':
            scene['properties']['voiceover']['maxLength'] = 0
    return fields


def validate_plan(variant, brief=None, primary_locale=None):
    result = {}
    bilingual = bool((brief or {}).get('bilingual_subtitles'))
    if bilingual:
        primary_locale = primary_locale or variant.get('locale') or 'zh-CN'
        if not isinstance(primary_locale, str) or primary_locale not in {'zh-CN', 'en-US'}:
            raise ValueError('invalid primary subtitle locale')
        result['subtitle_locales'] = {'primary_locale': primary_locale,
            'secondary_locale': 'zh-CN' if primary_locale == 'en-US' else 'en-US'}
    for field in ('visual_plan', 'storyboard'):
        rows = variant.get(field, [])
        if not isinstance(rows, list) or len(rows) > (30 if field == 'storyboard' else 6):
            raise ValueError(f'invalid {field}')
        checked = []
        motion_shot_types = []
        for index, row in enumerate(rows):
            if not isinstance(row, dict): raise ValueError(f'invalid {field} row')
            keys = ('caption', 'visual_prompt') if field == 'visual_plan' else ('voiceover', 'on_screen', 'visual_prompt')
            item = {key: str(row.get(key) or '').strip() for key in keys}
            if any((not text and not (key == 'voiceover' and (brief or {}).get('narration_mode') == 'none')) or len(text) > 1200 for key,text in item.items()): raise ValueError(f'incomplete {field}')
            if field == 'storyboard':
                seconds = row.get('duration_seconds')
                if type(seconds) not in (int, float) or not 2 <= seconds <= 15: raise ValueError('invalid scene duration')
                item['duration_seconds'] = seconds
                if len(item['on_screen']) > 60: raise ValueError('invalid primary headline')
                if (brief or {}).get('narration_mode') == 'none': item['voiceover'] = ''
                if 'subtitle' in row:
                    subtitle = row['subtitle']
                    if not isinstance(subtitle, str) or len(subtitle) > 80: raise ValueError('invalid subtitle')
                    item['subtitle'] = subtitle.strip()
                if bilingual:
                    if not item.get('subtitle'):
                        raise ValueError('invalid primary subtitle')
                    secondary_heading = row.get('on_screen_secondary')
                    secondary_subtitle = row.get('subtitle_secondary')
                    if not isinstance(secondary_heading, str) or not secondary_heading.strip() or len(secondary_heading) > 60:
                        raise ValueError('invalid secondary headline')
                    if not isinstance(secondary_subtitle, str) or not secondary_subtitle.strip() or len(secondary_subtitle) > 60:
                        raise ValueError('invalid secondary subtitle')
                    item['on_screen_secondary'] = secondary_heading.strip()
                    item['subtitle_secondary'] = secondary_subtitle.strip()
                    if len(item.get('subtitle', '')) > 60 or len(item['subtitle_secondary']) > 60:
                        raise ValueError('bilingual subtitles must be at most 60 characters per language')
                if 'motion_layout' in row or (brief or {}).get('video_style') == 'motion_graphics':
                    layout = row.get('motion_layout') or 'statement'
                    shot_type = row.get('shot_type') or infer_shot_type(layout=layout, index=index, count=len(rows))
                    from .motion import validate_motion_scene
                    motion = validate_motion_scene({'heading': item['on_screen'], 'caption': item.get('subtitle',''),
                        'heading_secondary': item.get('on_screen_secondary'), 'caption_secondary': item.get('subtitle_secondary'),
                        'layout': layout, 'shot_type': shot_type, 'items': row.get('motion_items'), 'duration_seconds': seconds})
                    item.update(motion_layout=motion['layout'], motion_items=motion['items'], shot_type=motion['shot_type'])
                    motion_shot_types.append(motion['shot_type'])
            checked.append(item)
        if field == 'storyboard' and motion_shot_types:
            validate_shot_sequence(motion_shot_types)
        result[field] = checked
    return result
