"""Resolve account-bound, current KnowledgeCore facts for support drafts."""
from __future__ import annotations

import json
import re
from typing import Any, Mapping

from packages.contracts.knowledge_errors import KnowledgeError


MAX_FACTS = 8
MAX_PROMPT_CHARS = 6_500


def _binding(state: Mapping[str, Any], account_id: str) -> dict[str, str] | None:
    settings = state.get("settings") if isinstance(state, Mapping) else None
    values = settings.get("supportKnowledgeCore") if isinstance(settings, Mapping) else None
    value = values.get(account_id) if isinstance(values, Mapping) else None
    if value in (None, ""):
        return None
    if not isinstance(value, Mapping):
        raise KnowledgeError("SUPPORT_CORE_BINDING_INVALID", "account knowledge core binding is invalid")
    core_id = value.get("core_id")
    version_id = value.get("version_id")
    content_hash = value.get("content_hash")
    if not all(isinstance(item, str) and item.strip() for item in (core_id, version_id, content_hash)):
        raise KnowledgeError("SUPPORT_CORE_BINDING_INVALID", "account binding must pin a verified core version")
    return {"core_id": core_id, "version_id": version_id, "content_hash": content_hash}


def load_bound_core(state: Mapping[str, Any], account_id: str, core_service, *, org_id: str) -> dict[str, Any] | None:
    binding = _binding(state, account_id)
    if binding is None:
        return None
    snapshot = core_service.get_verified_snapshot(org_id=org_id, core_id=binding["core_id"])
    version = snapshot["version"]
    if version.get("id") != binding["version_id"] or version.get("content_hash") != binding["content_hash"]:
        raise KnowledgeError("KNOWLEDGE_CORE_VERSION_CHANGED", "bound knowledge core version changed; review and bind the current version")
    return snapshot


def verified_core_options(core_service, *, org_id: str) -> list[dict[str, Any]]:
    result = []
    for core in core_service.list_cores(org_id=org_id, status="validated"):
        try:
            snapshot = core_service.get_verified_snapshot(org_id=org_id, core_id=core["id"])
        except KnowledgeError:
            continue
        claims = snapshot["claims"]
        lead = claims[0]["statement"] if claims else "已验证知识核"
        result.append({
            "core_id": core["id"], "version_id": snapshot["version"]["id"],
            "version_no": snapshot["version"]["version_no"],
            "content_hash": snapshot["version"]["content_hash"],
            "label": lead[:120], "claim_count": len(claims),
            "evidence_count": sum(len(claim["evidence"]) for claim in claims),
        })
    return result


def _tokens(value: str) -> set[str]:
    terms = {term.lower() for term in re.findall(r"[A-Za-z0-9_]+", value)}
    for run in re.findall(r"[\u3400-\u9fff]+", value):
        terms.update(run[index:index + 2] for index in range(max(0, len(run) - 1)))
    return terms


def select_relevant_facts(snapshot: Mapping[str, Any], message: str, *, locale: str = "", region: str = "", product_version: str = "") -> dict[str, Any]:
    """Select a small lexical match set; no match means the system must hand off."""
    query = _tokens(message)
    locale_values = {value.lower().replace("_", "-") for value in re.split(r"[,;/|\s]+", locale) if value}
    region_value = region.strip().lower()
    version_value = product_version.strip().lower()
    ranked = []
    for index, claim in enumerate(snapshot.get("claims", [])):
        locales = {str(value).lower().replace("_", "-") for value in claim.get("applicable_locales", [])}
        regions = {str(value).lower() for value in claim.get("applicable_regions", [])}
        versions = {str(value).lower() for value in claim.get("applicable_versions", [])}
        if locales and not locales.intersection(locale_values):
            continue
        if regions and (not region_value or region_value not in regions):
            continue
        if versions and (not version_value or version_value not in versions):
            continue
        evidence = claim.get("evidence", [])
        text = str(claim.get("statement", "")) + " " + " ".join(str(item.get("quote", "")) for item in evidence)
        score = len(query & _tokens(text))
        if score:
            ranked.append((score, -index, claim))
    ranked.sort(reverse=True, key=lambda item: (item[0], item[1]))

    selected = []
    refs: set[str] = set()
    encoded_size = 0
    for _, _, claim in ranked[:MAX_FACTS]:
        item = {
            "claim_id": claim["id"],
            "statement": str(claim["statement"])[:2_000],
            "applicable_versions": claim.get("applicable_versions", []),
            "applicable_regions": claim.get("applicable_regions", []),
            "applicable_locales": claim.get("applicable_locales", []),
            "evidence": [
                {"evidence_id": evidence["id"], "source_snapshot_id": evidence["source_snapshot_id"],
                 "locator": evidence.get("locator"), "quote": str(evidence.get("quote", ""))[:1_200]}
                for evidence in claim.get("evidence", [])[:3]
            ],
        }
        size = len(json.dumps(item, ensure_ascii=False))
        if selected and encoded_size + size > MAX_PROMPT_CHARS:
            continue
        selected.append(item)
        encoded_size += size
        refs.update(evidence["evidence_id"] for evidence in item["evidence"])
    return {
        "facts": selected,
        "evidence_ids": sorted(refs),
        "core_id": snapshot["core"]["id"],
        "version_id": snapshot["version"]["id"],
        "version_no": snapshot["version"]["version_no"],
        "content_hash": snapshot["version"]["content_hash"],
    }
