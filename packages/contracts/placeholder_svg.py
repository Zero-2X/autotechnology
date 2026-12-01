"""Deterministic workbench placeholder encoding shared with backup validation."""

from urllib.parse import quote


def placeholder_data_uri(safe_title: str, platform: str, width: int, height: int) -> str:
    lines = [safe_title[i:i + 16] for i in range(0, len(safe_title), 16)][:3]
    text = ''.join(
        f'<text x="{round(width * 0.08)}" y="{round(height * 0.34) + index * round(height * 0.09)}" '
        f'fill="#10233f" font-size="{max(24, round(width * 0.055))}" font-weight="700">{line}</text>'
        for index, line in enumerate(lines)
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#e8f1ff"/><stop offset="1" stop-color="#c9f5ef"/></linearGradient></defs>'
        f'<rect width="{width}" height="{height}" rx="32" fill="url(#g)"/><circle cx="{round(width * .86)}" cy="{round(height * .12)}" r="{round(min(width, height) * .12)}" fill="#67e8f9" opacity=".55"/>'
        f'<text x="{round(width * .08)}" y="{round(height * .14)}" fill="#2f6bff" font-size="{max(16, round(width * .025))}" font-weight="700">AI CONTENT WORKFLOW · {platform}</text>{text}'
        f'<text x="{round(width * .08)}" y="{round(height * .88)}" fill="#536171" font-size="{max(14, round(width * .022))}">原始观点 · 证据回查 · 人工确认</text></svg>'
    )
    return 'data:image/svg+xml;charset=utf-8,' + quote(svg, safe='')
