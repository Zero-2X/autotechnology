"""Read-only browser capability evidence; never an authorization or live probe."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path, PurePosixPath
from typing import Any, Mapping


class CapabilityReportError(ValueError):
    pass


def _reference(root: Path, value: str) -> dict[str, Any]:
    # Only repository implementation, test and documentation references. Never
    # inspect local profiles, environment files or user-provided absolute paths.
    path = PurePosixPath(value)
    if (not value or "\\" in value or path.is_absolute() or ".." in path.parts
            or path.parts[0] not in {"adapters", "modules", "tests", "docs"}
            or path.suffix not in {".py", ".md"}):
        raise CapabilityReportError("invalid evidence reference")
    target = (root / value).resolve()
    if not target.is_relative_to(root.resolve()):
        raise CapabilityReportError("evidence reference escapes repository")
    return {"path": value, "exists": target.is_file()}


def _operation(platform: str, action: str, implementation: str, policy: Mapping | None,
               development_direct: bool, xhs_reply: bool) -> dict[str, Any]:
    requirements = ['需在该账号的独立浏览器中检查登录与平台提示']
    if action == 'publish':
        requirements += ['需检查当前草稿、素材、审批、账号限额及发布时段', '提交后需回查；未知结果不可自动重发']
    elif action in {'comment_reply', 'message_reply'}:
        requirements += ['需检查稳定消息标识、风险、账号授权范围、时段及去重记录', '知识不足或高风险内容转人工，发送后回查']
    elif action == 'comment_read' and platform == '抖音':
        requirements += ['需开启账号评论任务并选择该账号已核实的作品']
    elif action == 'comment_read':
        requirements += ['按需扫描当前消息页；页面不支持时转人工导入']
    reasons = []
    if implementation != 'present':
        mode = 'not_implemented' if implementation == 'not_implemented' else 'evidence_missing'
        requirements = []
    elif action == 'login':
        mode = 'interactive_login'
    elif policy is None:
        mode = 'not_evaluated'
    else:
        # Xiaohongshu read-only inbox scanning is separate from send guards.
        guarded = action != 'comment_read' or platform == '抖音'
        if guarded and policy.get('emergency_stop'):
            reasons.append('已启用紧急停止')
        if guarded and platform in policy.get('manual_only_platforms', []):
            reasons.append('该平台当前仅允许人工操作')
        if action in {'comment_reply', 'message_reply'} or (action == 'comment_read' and platform == '抖音'):
            if not policy.get('allow_browser_reply'):
                reasons.append('网页自动回复开关未开启')
            if platform == '小红书' and not xhs_reply:
                reasons.append('小红书独立回复开关未开启')
        mode = 'policy_blocked' if reasons else 'conditional'
        if action == 'publish' and not reasons:
            can_submit = development_direct or (platform == '小红书' and policy.get('allow_browser_submit'))
            if not can_submit:
                mode = 'manual_confirmation'
                reasons.append('当前仅准备浏览器草稿，最后提交由操作者确认')
    return {'mode': mode, 'reasons': reasons, 'requirements': requirements,
            'account_evaluated': False, 'grants_permission': False}


def capability_report(root: Path, *, policy: Mapping | None = None,
                      development_direct: bool = False, xhs_reply: bool = False) -> dict[str, Any]:
    """Project evidence and global policy without probing platform sessions.

    A test file is not a passing run. A historical platform record is not a
    current session check. Missing files explicitly degrade the corresponding
    evidence instead of presenting a green capability badge.
    """
    try:
        manifest = json.loads((root / "docs/platform-capabilities.json").read_text(encoding="utf-8"))
        if manifest["schema_version"] != 1:
            raise CapabilityReportError("unsupported capability manifest version")
        date.fromisoformat(manifest["reviewed_on"])
        rows = []
        seen = set()
        for platform in manifest["platforms"]:
            if platform["platform"] in seen:
                raise CapabilityReportError("duplicate platform")
            seen.add(platform["platform"])
            capabilities = []
            actions = set()
            for item in platform["capabilities"]:
                if item["action"] not in {"login", "publish", "comment_read", "comment_reply", "message_reply"} or item["action"] in actions:
                    raise CapabilityReportError("invalid or duplicate capability")
                actions.add(item["action"])
                sources = [_reference(root, ref) for ref in item["implementation_refs"]]
                tests = [_reference(root, ref) for ref in item["test_refs"]]
                records = []
                for record in item["evidence"]:
                    if record["kind"] not in {"local_test", "historical_platform"}:
                        raise CapabilityReportError("invalid evidence kind")
                    date.fromisoformat(record["date"])
                    records.append({"kind": record["kind"], "date": record["date"],
                                    "scope": record["scope"], "reference": _reference(root, record["reference"])})
                capabilities.append({
                    "action": item["action"], "label": item["label"],
                    "implementation": "present" if sources and all(ref["exists"] for ref in sources) else "missing" if sources else "not_implemented",
                    "implementation_refs": sources, "test_refs": tests,
                    "test_sources": "present" if tests and all(ref["exists"] for ref in tests) else "missing" if tests else "not_recorded",
                    "local_verification": "recorded" if any(r["kind"] == "local_test" and r["reference"]["exists"] for r in records) else "not_recorded",
                    "platform_verification": "historical_record" if any(r["kind"] == "historical_platform" and r["reference"]["exists"] for r in records) else "not_recorded",
                    "evidence": records,
                })
                capabilities[-1]['operation'] = _operation(platform['platform'], item['action'],
                    capabilities[-1]['implementation'], policy, development_direct, xhs_reply)
            for key in ('formats', 'limitations'):
                if not isinstance(platform[key], list) or not platform[key] or any(not isinstance(s, str) or not s.strip() for s in platform[key]):
                    raise CapabilityReportError('invalid browser guidance')
            if not isinstance(platform['manual_fallback'], str) or not platform['manual_fallback'].strip():
                raise CapabilityReportError('invalid manual fallback')
            rows.append({"platform": platform["platform"], "notes": platform["notes"], "capabilities": capabilities,
                         **{key: platform[key] for key in ('formats', 'limitations', 'manual_fallback')}})
        return {"schema_version": 1, "reviewed_on": manifest["reviewed_on"], "transport": "browser",
                "live_probe_performed": False, "platforms": rows}
    except (OSError, KeyError, TypeError, ValueError) as exc:
        # Do not expose local absolute paths or file contents through errors.
        raise CapabilityReportError("平台能力清单无法读取，请检查仓库清单及证据引用。") from exc
