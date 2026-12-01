"""Guardrails for model-assisted Claim comparisons across locale variants."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from uuid import uuid4

from jsonschema import Draft202012Validator

from packages.contracts.content_studio import ContentStudioError, locale_for_platform


_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_SCHEMA = json.loads(
    (_ROOT / "packages/contracts/jsonschema/cross-locale-fact-review-output.schema.json").read_text(encoding="utf-8")
)
_OUTPUT_VALIDATOR = Draft202012Validator(OUTPUT_SCHEMA)
_VARIANT_KEYS = {"platform", "locale", "title", "body", "hashtags", "cta"}
_LANGUAGES = {"zh-CN", "en-US", "zh-CN + en-US"}


class CrossLocaleFactReviewError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _hash(value: Any) -> str:
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode("utf-8")).hexdigest()


def prepare_variants(rows: object, *, language: str, allowed_locales: Sequence[str]) -> list[dict[str, Any]]:
    if not isinstance(language, str) or language not in _LANGUAGES:
        raise CrossLocaleFactReviewError("FACT_REVIEW_INPUT_INVALID", "language is not supported")
    if isinstance(rows, (str, bytes, Mapping)) or not isinstance(rows, Sequence) or not 1 <= len(rows) <= 8:
        raise CrossLocaleFactReviewError("FACT_REVIEW_INPUT_INVALID", "variants must contain 1 to 8 objects")
    allowed = set(allowed_locales)
    prepared: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping) or set(row) != _VARIANT_KEYS:
            raise CrossLocaleFactReviewError("FACT_REVIEW_INPUT_INVALID", "each variant must contain only platform, locale, title, body, hashtags and cta")
        platform = row.get("platform")
        if not isinstance(platform, str) or not platform.strip() or platform in seen:
            raise CrossLocaleFactReviewError("FACT_REVIEW_INPUT_INVALID", "platforms must be nonempty and unique")
        seen.add(platform)
        try:
            locale = locale_for_platform(platform, language)
        except ContentStudioError as exc:
            raise CrossLocaleFactReviewError("FACT_REVIEW_INPUT_INVALID", str(exc)) from exc
        if row.get("locale") != locale:
            raise CrossLocaleFactReviewError("FACT_REVIEW_LOCALE_MISMATCH", f"variant {index} locale does not match the selected platform and language")
        if locale not in allowed:
            raise CrossLocaleFactReviewError("FACT_REVIEW_LOCALE_NOT_AUTHORIZED", "approved brief does not cover every target locale")
        title, body, cta = row.get("title"), row.get("body"), row.get("cta")
        if not isinstance(title, str) or len(title) > 500 or not isinstance(body, str) or not body.strip() or len(body) > 8000:
            raise CrossLocaleFactReviewError("FACT_REVIEW_INPUT_INVALID", "variant title or body is empty or exceeds its limit")
        if not isinstance(cta, str) or len(cta) > 1000:
            raise CrossLocaleFactReviewError("FACT_REVIEW_INPUT_INVALID", "variant cta is invalid")
        hashtags = row.get("hashtags")
        if (not isinstance(hashtags, list) or len(hashtags) > 30 or
                any(not isinstance(item, str) or not item.strip() or len(item) > 100 for item in hashtags)):
            raise CrossLocaleFactReviewError("FACT_REVIEW_INPUT_INVALID", "variant hashtags are invalid")
        if len(title) + len(body) + len(cta) + sum(len(item) for item in hashtags) > 10000:
            raise CrossLocaleFactReviewError("FACT_REVIEW_INPUT_INVALID", "variant text exceeds the review limit")
        prepared.append({"platform": platform, "locale": locale, "title": title.strip(),
                         "body": body.strip(), "hashtags": list(hashtags), "cta": cta.strip()})
    return prepared


def build_grounded_claims(brief: Mapping[str, Any], evidence_lookup: Callable[[str], Mapping[str, Any]]) -> list[dict[str, Any]]:
    specs = brief.get("claim_specs")
    snapshot = brief.get("grounding_snapshot")
    evidence_rows = snapshot.get("evidence") if isinstance(snapshot, Mapping) else None
    if not isinstance(specs, list) or not specs or len(specs) > 25 or not isinstance(evidence_rows, list) or not evidence_rows or len(evidence_rows) > 100:
        raise CrossLocaleFactReviewError("FACT_REVIEW_GROUNDING_INVALID", "approved brief has no bounded Claim/Evidence grounding")
    statement_chars = sum(len(str(item.get("statement", ""))) for item in specs if isinstance(item, Mapping))
    if statement_chars > 16000:
        raise CrossLocaleFactReviewError("FACT_REVIEW_GROUNDING_INVALID", "approved Claim text exceeds the review limit")
    grouped: dict[str, list[dict[str, Any]]] = {}
    quote_chars = 0
    for saved in evidence_rows:
        if not isinstance(saved, Mapping):
            raise CrossLocaleFactReviewError("FACT_REVIEW_GROUNDING_INVALID", "grounding Evidence mapping is invalid")
        claim_key, evidence_id = saved.get("claim_key"), saved.get("evidence_id")
        if not isinstance(claim_key, str) or not isinstance(evidence_id, str):
            raise CrossLocaleFactReviewError("FACT_REVIEW_GROUNDING_INVALID", "grounding Evidence identifiers are invalid")
        try:
            current = evidence_lookup(evidence_id)
        except Exception as exc:
            raise CrossLocaleFactReviewError("FACT_REVIEW_EVIDENCE_UNAVAILABLE", "a grounded Evidence record could not be loaded") from exc
        quote = current.get("quote") if isinstance(current, Mapping) else None
        if (not isinstance(quote, str) or not quote.strip() or current.get("status") != "valid" or
                current.get("id") != evidence_id or current.get("content_hash") != saved.get("evidence_hash") or
                current.get("source_snapshot_id") != saved.get("source_snapshot_id") or
                current.get("locator") != saved.get("locator")):
            raise CrossLocaleFactReviewError("FACT_REVIEW_EVIDENCE_UNAVAILABLE", "grounded Evidence changed after approval")
        quote_chars += len(quote)
        if quote_chars > 40000:
            raise CrossLocaleFactReviewError("FACT_REVIEW_GROUNDING_INVALID", "approved source quotes exceed the review limit")
        grouped.setdefault(claim_key, []).append({
            "evidence_id": evidence_id,
            "source_snapshot_id": saved["source_snapshot_id"],
            "locator": saved["locator"],
            "quote": quote,
        })
    claims: list[dict[str, Any]] = []
    seen: set[str] = set()
    for spec in specs:
        if not isinstance(spec, Mapping):
            raise CrossLocaleFactReviewError("FACT_REVIEW_GROUNDING_INVALID", "brief Claim is invalid")
        claim_key, statement = spec.get("claim_key"), spec.get("statement")
        evidence = grouped.get(claim_key, []) if isinstance(claim_key, str) else []
        if (not isinstance(claim_key, str) or claim_key in seen or not isinstance(statement, str) or
                not statement.strip() or len(statement) > 4000 or not evidence):
            raise CrossLocaleFactReviewError("FACT_REVIEW_GROUNDING_INVALID", "every approved Claim must map to current Evidence")
        seen.add(claim_key)
        claims.append({"claim_key": claim_key, "statement": statement, "evidence": evidence})
    if set(grouped) != seen:
        raise CrossLocaleFactReviewError("FACT_REVIEW_GROUNDING_INVALID", "grounding includes Evidence outside the approved Claim set")
    return claims


def validate_model_output(output: object, *, variants: Sequence[Mapping[str, Any]],
                          claims: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(output, Mapping):
        raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_INVALID", "model output must be an object")
    errors = sorted(_OUTPUT_VALIDATOR.iter_errors(dict(output)), key=lambda error: list(error.path))
    if errors:
        raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_INVALID", errors[0].message)
    expected = {(str(row["platform"]), str(row["locale"])): row for row in variants}
    actual_rows = output["reviews"]
    actual_keys = [(row["platform"], row["locale"]) for row in actual_rows]
    if len(actual_keys) != len(set(actual_keys)) or set(actual_keys) != set(expected):
        raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_COVERAGE", "model output must cover each requested platform exactly once")
    claim_keys = [str(row["claim_key"]) for row in claims]
    source_quotes = [evidence["quote"] for claim in claims for evidence in claim["evidence"]]
    validated: list[dict[str, Any]] = []
    for row in actual_rows:
        variant_text = "\n".join([expected[(row["platform"], row["locale"])]["title"],
                                   expected[(row["platform"], row["locale"])]["body"],
                                   *expected[(row["platform"], row["locale"])]["hashtags"],
                                   expected[(row["platform"], row["locale"])]["cta"]])
        results = row["claims"]
        keys = [str(item["claim_key"]) for item in results]
        if len(keys) != len(set(keys)) or set(keys) != set(claim_keys):
            raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_COVERAGE", "model output must cover every grounded Claim exactly once")
        for item in results:
            if item["variant_excerpt"] and item["variant_excerpt"] not in variant_text:
                raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_INVALID", "model cited text that is not present in the reviewed variant")
            if item["status"] == "omitted" and item["variant_excerpt"]:
                raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_INVALID", "an omitted Claim cannot have a variant excerpt")
            if any(len(quote) >= 12 and quote in item["explanation"] + item["variant_excerpt"] for quote in source_quotes):
                raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_INVALID", "model explanation copied source Evidence text")
        for item in row["unmapped_assertions"]:
            if item["assertion"] not in variant_text:
                raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_INVALID", "unmapped assertion must point to text in the reviewed variant")
            if any(len(quote) >= 12 and quote in item["assertion"] for quote in source_quotes):
                raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_INVALID", "model assertion copied source Evidence text")
            if any(len(quote) >= 12 and quote in item["reason"] for quote in source_quotes):
                raise CrossLocaleFactReviewError("FACT_REVIEW_OUTPUT_INVALID", "model reason copied source Evidence text")
        validated.append({
            "platform": row["platform"], "locale": row["locale"],
            "claims": sorted(results, key=lambda item: claim_keys.index(item["claim_key"])),
            "unmapped_assertions": list(row["unmapped_assertions"]),
        })
    return sorted(validated, key=lambda row: list(expected).index((row["platform"], row["locale"])))


def make_review(*, brief: Mapping[str, Any], variants: Sequence[Mapping[str, Any]],
                claims: Sequence[Mapping[str, Any]], model_output: object) -> dict[str, Any]:
    normalized_output = validate_model_output(model_output, variants=variants, claims=claims)
    review_input_hash = _hash({"brief_id": brief.get("id"), "brief_hash": brief.get("grounding_content_hash"),
                               "claims": claims, "variants": variants})
    return {
        "review_id": str(uuid4()),
        "status": "needs_human_review",
        "brief_id": str(brief.get("id")),
        "brief_content_hash": str(brief.get("grounding_content_hash")),
        "review_input_hash": review_input_hash,
        "variants": normalized_output,
        "needs_human_review": True,
        "decision": "review_only",
        "approved": False,
        "published": False,
    }


__all__ = ["CrossLocaleFactReviewError", "build_grounded_claims", "make_review", "prepare_variants", "validate_model_output"]
