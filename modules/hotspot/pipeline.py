"""Six-stage hotspot pipeline with code-level gates.

    discover -> verify --(hard gate)--> gather -> panel -> score -> draft

`verify` is the only stage allowed to decide whether a model-supplied URL is
real.  If any source fails verification, the run stops and later stages never
execute.  If no expert quote verifies, the run stops before panel/score/draft.

Every stage service owns its own transactions.  The pipeline adds no
transaction of its own, so no model or fetcher call is ever made while a write
lock is held.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Protocol, Sequence

from .candidate import HotspotCandidateService
from .domain import hash_json, text, uuid_text
from .errors import HotspotError
from .evidence import ExpertEvidenceService
from .panel import ExpertPanelService
from .scoring import HotspotScoreService

PIPELINE_KEY_PREFIX = "pipeline:"
# The longest derived stage key is `{base}:output:{uuid}` (base + 44 chars), so
# a 150-character base keeps every derived key inside the 200-character limit
# enforced by `hotspot_commands`.  Overlong keys are rejected before any model
# call, never halfway through a run.
MAX_BASE_KEY_LENGTH = 150
VERIFIED_REUSE_WINDOW = timedelta(hours=24)
# Bump when the published body or cover format changes so an existing draft is
# rebuilt instead of reused.
DRAFT_FORMAT = "hotspot-draft-v3"

_SEARCH_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["candidates"],
    "properties": {
        "candidates": {
            "type": "array", "maxItems": 20,
            "items": {
                "type": "object", "additionalProperties": False,
                "required": ["title", "summary", "category", "event_date", "sources"],
                "properties": {
                    "title": {"type": "string", "minLength": 1, "maxLength": 200},
                    "summary": {"type": "string", "minLength": 1, "maxLength": 2000},
                    "category": {"enum": ["new_model", "agent_capability", "landing", "other"]},
                    "event_date": {"type": "string"},
                    "sources": {
                        "type": "array", "minItems": 1, "maxItems": 10,
                        "items": {
                            "type": "object", "additionalProperties": False,
                            "required": ["url", "title"],
                            "properties": {"url": {"type": "string"},
                                           "title": {"type": "string"}},
                        },
                    },
                },
            },
        }
    },
}

_QUOTE_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["quotes"],
    "properties": {
        "quotes": {
            "type": "array", "maxItems": 20,
            "items": {
                "type": "object", "additionalProperties": False,
                "required": ["speaker", "speaker_role", "speaker_org", "claim_quote",
                             "source_url", "source_type", "published_at"],
                "properties": {
                    "speaker": {"type": "string", "minLength": 1, "maxLength": 120},
                    "speaker_role": {"type": "string", "maxLength": 160},
                    "speaker_org": {"type": "string", "maxLength": 160},
                    "claim_quote": {"type": "string", "minLength": 6, "maxLength": 1200},
                    "source_url": {"type": "string"},
                    "source_type": {"enum": ["official_blog", "paper", "interview",
                                             "social", "talk", "other"]},
                    "published_at": {"type": "string"},
                },
            },
        }
    },
}

_SEARCH_SYSTEM_PROMPT = (
    "Search the web for recent AI industry hotspots: new model releases, "
    "agent capability breakthroughs, or concrete technical landings. Only "
    "return links you actually found. Every candidate must include at least "
    "one source URL; the server will re-fetch and reject invented links."
)
_QUOTE_SYSTEM_PROMPT = (
    "Find verbatim public statements about this hotspot from named people "
    "or official organizations. Return only quotes you found on a real page. "
    "Each quote must include the exact source URL. Do not paraphrase."
)


class SearchPort(Protocol):
    def __call__(self, *, query: str, prompt_messages: Sequence[Mapping[str, str]],
                 response_schema: Mapping[str, Any]) -> Mapping[str, Any]: ...


class QuoteFinderPort(Protocol):
    def __call__(self, *, prompt_messages: Sequence[Mapping[str, str]],
                 response_schema: Mapping[str, Any]) -> Mapping[str, Any]: ...


class HotspotPipeline:
    """Six-stage pipeline with run-level idempotency.

    A run is a command in its own right: the response of a *complete* run is
    stored under `pipeline:{key}` in `hotspot_commands`, so a same-key replay
    returns it without invoking the search, quote, panel, judge, or draft
    ports.  Per-stage keys (`{key}:discover`, `{key}:verify:{id}`, ...) still
    exist and still provide per-stage replay.

    A *blocked* run (verify or gather gate) is deliberately NOT stored at the
    pipeline level.  Blocked means the operator may fix the source or quote and
    retry under the same key; caching the block would pin the failure forever.
    Instead, the block is recorded as that attempt's `:outcome` marker, and the
    retry moves to a suffixed stage key so no cached stage row short-circuits
    it.  A crash mid-run leaves no outcome marker, so the retry finishes the
    same attempt by replaying the stages that already committed.
    """

    def __init__(
        self,
        database: str,
        *,
        fetcher,
        search: SearchPort,
        quote_finder: QuoteFinderPort,
        panel_model,
        judge_model,
        draft,
        seats: Sequence[Mapping[str, Any]],
        judges: Sequence[Mapping[str, Any]],
        default_platforms: Sequence[str] = ("小红书", "抖音"),
    ) -> None:
        self.candidates = HotspotCandidateService(database, fetcher=fetcher)
        self.evidence = ExpertEvidenceService(database, fetcher=fetcher)
        self.panels = ExpertPanelService(database, model=panel_model, seats=seats)
        self.scores = HotspotScoreService(database, judge=judge_model, judges=judges)
        self._search = search
        self._quote_finder = quote_finder
        self._draft = draft
        self._default_platforms = tuple(default_platforms)

    def close(self) -> None:
        self.candidates.close()
        self.evidence.close()
        self.panels.close()
        self.scores.close()

    # -- pipeline-level idempotency ------------------------------------------

    @staticmethod
    def _pipeline_key(key: str) -> str:
        return f"{PIPELINE_KEY_PREFIX}{key}"

    @staticmethod
    def _pipeline_digest(search_query: str, targets: Sequence[str]) -> str:
        return hash_json({"query": search_query, "platforms": sorted(targets)})

    def run(self, *, org_id: object, actor_id: object, trace_id: str,
            idempotency_key: str, query: str,
            platforms: Sequence[str] | None = None) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        key = _base_key(idempotency_key)
        search_query = text(query, "query", 400)
        targets = _platforms(platforms, self._default_platforms)
        pipeline_key = self._pipeline_key(key)
        digest = self._pipeline_digest(search_query, targets)

        # A same-key replay is answered from the run record before any model
        # or fetch work, so a client retry after a lost response is free.
        prior = self.candidates.pipeline_command_lookup(
            org_id=org, idempotency_key=pipeline_key, digest=digest,
        )
        if prior is not None:
            return prior
        # Blocked runs are not cached at the pipeline level, so a retry must
        # not reuse the previous attempt's cached stage rows.  Walk attempts in
        # order and stop at the first one that is either unfinished (a crash
        # mid-run: finish it, replaying completed stages) or ran to completion
        # (the pipeline save then happened, so this is unreachable).  An
        # attempt that blocked moves on to the next suffix.
        attempt = 1
        while True:
            outcome = self.candidates.pipeline_command_read(
                org_id=org, idempotency_key=f"{_stage_key(key, attempt)}:outcome",
            )
            if outcome is None or outcome.get("status") == "complete":
                break
            attempt += 1
        stage_key = _stage_key(key, attempt)
        outcome_key = f"{stage_key}:outcome"

        # 1. discover: never invent candidates when the search found none.
        searched = self._search(
            query=search_query,
            prompt_messages=[
                {"role": "system", "content": _SEARCH_SYSTEM_PROMPT},
                {"role": "user", "content": search_query},
            ],
            response_schema=_SEARCH_SCHEMA,
        )
        raw_candidates = (
            searched.get("candidates") if isinstance(searched, Mapping) else None
        )
        if not isinstance(raw_candidates, list) or not raw_candidates:
            raise HotspotError(
                "SEARCH_RETURNED_NOTHING",
                "the model returned no hotspot candidates; nothing was invented",
            )
        discovered = self.candidates.discover(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{stage_key}:discover", candidates=raw_candidates,
        )["candidates"]
        candidate = discovered[0]
        identity = candidate["id"]

        # 2. verify (hard gate): every source must survive a re-fetch.  Reuse
        # an existing verified row only while it is fresh; anything else must
        # be re-verified, and only a `detected` row can be.
        verified = self._verify_candidate(
            org=org, actor=actor, trace_id=trace_id, key=stage_key,
            candidate=candidate, identity=identity,
        )
        if verified["status"] != "verified":
            return self._blocked(
                org=org, actor=actor, trace_id=trace_id, key=outcome_key,
                stage="verify", candidate=verified, evidence=[],
                reason="no model-supplied source survived re-fetch verification",
            )

        # 3. gather: only quotes that appear verbatim on their cited page count.
        found = self._quote_finder(
            prompt_messages=[
                {"role": "system", "content": _QUOTE_SYSTEM_PROMPT},
                {"role": "user", "content": f"{verified['title']}\n{verified['summary']}"},
            ],
            response_schema=_QUOTE_SCHEMA,
        )
        raw_quotes = found.get("quotes") if isinstance(found, Mapping) else None
        quotes = raw_quotes if isinstance(raw_quotes, list) else []
        gathered: list[dict[str, Any]] = []
        if quotes:
            gathered = self.evidence.gather(
                org_id=org, actor_id=actor, trace_id=trace_id,
                idempotency_key=f"{stage_key}:gather:{identity}", hotspot_id=identity,
                quotes=quotes,
            )["evidence"]
        verified_quotes = [row for row in gathered if row.get("quote_verified")]
        if not verified_quotes:
            return self._blocked(
                org=org, actor=actor, trace_id=trace_id, key=outcome_key,
                stage="gather", candidate=verified, evidence=gathered,
                reason="no expert quote appeared verbatim on its cited page",
            )

        # 4. panel: verified evidence only, always disclosed as AI.
        panel = self.panels.run(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{stage_key}:panel:{identity}", hotspot_id=identity,
        )["panel"]

        # 5. hotspot score.
        hotspot_score = self.scores.score_hotspot(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{stage_key}:score:{identity}", hotspot_id=identity,
        )["score"]

        # 6. draft: reuse the persisted draft only when it was built for the
        # same platforms and the current draft format; otherwise the port runs
        # again for the new targets (and regenerates body/cover).
        draft = self.candidates.latest_draft(org_id=org, hotspot_id=identity)
        if (draft is None
                or set(draft.get("platforms") or []) != set(targets)
                or draft.get("draft_format") != DRAFT_FORMAT):
            draft = self._draft(
                hotspot=verified, panel=panel, evidence=verified_quotes,
                platforms=targets,
            )
            if not isinstance(draft, Mapping) or not draft.get("draft_id"):
                raise HotspotError("DRAFT_PORT_FAILED", "draft port returned no draft_id")
            draft = self.candidates.save_draft(
                org_id=org, hotspot_id=identity,
                draft={**draft, "platforms": sorted(targets), "draft_format": DRAFT_FORMAT},
            )
        variants = draft.get("variants") or []
        if not variants:
            raise HotspotError(
                "DRAFT_EMPTY", "the draft port returned no platform variants",
            )

        # 7. output score for the first platform variant.
        first_variant = variants[0]
        if not first_variant.get("title") or not first_variant.get("body"):
            raise HotspotError(
                "DRAFT_EMPTY", "the first draft variant has no title or body",
            )
        output_score = self.scores.score_output(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{stage_key}:output:{identity}",
            hotspot_id=identity, deliverable_ref=str(draft["draft_id"]),
            deliverable={
                "title": first_variant["title"],
                "body": first_variant["body"],
                "platform": first_variant.get("platform"),
            },
        )["score"]

        response = {
            "status": "complete", "stage": "done", "candidate": verified,
            "evidence": gathered, "panel": panel,
            "score": {"hotspot": hotspot_score, "output": output_score},
            "draft": dict(draft),
            # Content-addressed: no row ids or timestamps, so identical
            # findings produce an identical ref across independent runs.
            "run_ref": hash_json({
                "candidate": {
                    "title": verified.get("title"),
                    "summary": verified.get("summary"),
                    "category": verified.get("category"),
                    "sources": sorted(
                        source.get("url") or ""
                        for source in verified.get("sources") or []
                    ),
                },
                "evidence": sorted(
                    [row["speaker"], row["claim_quote"], row["source_url"]]
                    for row in gathered
                    if row.get("quote_verified")
                ),
                "panel": {
                    "decider_verdict": panel.get("decider_verdict"),
                    "consensus": panel.get("consensus"),
                    "seats": [
                        {
                            "seat_id": seat.get("seat_id"),
                            "verdict": seat.get("verdict"),
                            "dimensions": seat.get("dimensions"),
                            "rationale": seat.get("rationale"),
                            "dissent": seat.get("dissent"),
                        }
                        for seat in sorted(
                            panel.get("seats") or [],
                            key=lambda seat: seat.get("seat_id") or "",
                        )
                    ],
                },
                "draft_variants": [
                    {
                        "platform": variant.get("platform"),
                        "title": variant.get("title"),
                        "body": variant.get("body"),
                    }
                    for variant in variants
                ],
            }),
        }
        # Completed runs are cached under the pipeline key.  Every model call
        # has already finished, so this is one short write transaction.  A
        # crash between the last stage commit and this save is harmless: the
        # retry replays each stage from its cached response and saves then.
        return self.candidates.pipeline_command_save(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=pipeline_key, digest=digest, response=response,
        )

    def expand_draft(
        self, *, org_id: object, actor_id: object, trace_id: str,
        idempotency_key: str, hotspot_id: object,
        platforms: Sequence[str],
    ) -> dict[str, Any]:
        """Add model-written variants for platforms missing from the draft.

        The stored draft keeps its existing variants and draft id; only the
        missing platforms are generated and merged in.  Idempotent per key.
        """
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        key = text(idempotency_key, "idempotency_key", 200)
        targets = _platforms(platforms, ())
        digest = hash_json({"expand": identity, "platforms": sorted(targets)})
        command_key = f"{PIPELINE_KEY_PREFIX}expand:{key}"
        prior = self.candidates.pipeline_command_lookup(
            org_id=org, idempotency_key=command_key, digest=digest,
        )
        if prior is not None:
            return prior
        candidate = self.candidates.get(org_id=org, hotspot_id=identity)
        if candidate.get("status") == "rejected":
            raise HotspotError("CANDIDATE_TERMINAL", "this hotspot was rejected")
        draft = self.candidates.latest_draft(org_id=org, hotspot_id=identity)
        if draft is None:
            raise HotspotError("DRAFT_REQUIRED", "run the pipeline before expanding a draft")
        existing_variants = list(draft.get("variants") or [])
        existing_platforms = {
            str(variant.get("platform")) for variant in existing_variants
            if isinstance(variant, Mapping) and variant.get("platform")
        }
        missing = [platform for platform in targets if platform not in existing_platforms]
        if not missing:
            response = {"draft": draft, "added": []}
            return self.candidates.pipeline_command_save(
                org_id=org, actor_id=actor, trace_id=trace_id,
                idempotency_key=command_key, digest=digest, response=response,
            )
        panel = self.panels.latest(org_id=org, hotspot_id=identity)
        if panel is None:
            raise HotspotError("PANEL_REQUIRED", "the draft needs a completed panel first")
        evidence = self.evidence.verified(org_id=org, hotspot_id=identity)
        generated = self._draft(
            hotspot=candidate, panel=panel, evidence=evidence, platforms=missing,
        )
        if not isinstance(generated, Mapping) or not generated.get("variants"):
            raise HotspotError("DRAFT_PORT_FAILED", "draft port returned no platform variants")
        new_variants = [variant for variant in generated["variants"]
                        if str(variant.get("platform")) in missing]
        if len(new_variants) != len(missing):
            raise HotspotError("DRAFT_PORT_FAILED", "draft port returned incomplete variants")
        merged = dict(draft)
        merged["draft_id"] = draft["draft_id"]
        merged["variants"] = existing_variants + new_variants
        merged["platforms"] = sorted(existing_platforms | set(missing))
        merged["draft_format"] = DRAFT_FORMAT
        existing_assets = [asset for asset in (draft.get("media_assets") or [])
                           if not (isinstance(asset, Mapping)
                                   and asset.get("platform") in set(missing)
                                   and asset.get("kind") == "cover")]
        merged["media_assets"] = existing_assets + list(generated.get("media_assets") or [])
        merged["image_requests"] = (
            list(draft.get("image_requests") or [])
            + list(generated.get("image_requests") or [])
        )
        saved = self.candidates.save_draft(
            org_id=org, hotspot_id=identity,
            draft={key: value for key, value in merged.items() if key != "draft_id"} | {
                "draft_id": draft["draft_id"],
            },
        )
        response = {"draft": saved, "added": missing}
        return self.candidates.pipeline_command_save(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=command_key, digest=digest, response=response,
        )

    # -- stage helpers -------------------------------------------------------

    def _blocked(
        self, *, org: str, actor: str, trace_id: str, key: str, stage: str,
        candidate: Mapping[str, Any], evidence: Sequence[Mapping[str, Any]],
        reason: str,
    ) -> dict[str, Any]:
        """Return a blocked result and record it as this attempt's outcome.

        The outcome row is what lets a same-key retry skip this attempt and use
        a fresh stage key.  It is not a pipeline-level response, so the next
        attempt still runs the models and can progress once the operator fixes
        the source or quote.
        """
        result = {
            "status": "blocked", "stage": stage, "candidate": candidate,
            "evidence": list(evidence), "panel": None, "score": None, "draft": None,
            "reason": reason,
        }
        return self.candidates.pipeline_command_save(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=key, digest=hash_json({"outcome": stage}),
            response=result,
        )

    def _verify_candidate(
        self, *, org: str, actor: str, trace_id: str, key: str,
        candidate: Mapping[str, Any], identity: str,
    ) -> dict[str, Any]:
        """Reuse a fresh verified row; otherwise re-verify a `detected` one.

        Freshness is bounded so a stale verification cannot silently feed the
        panel.  A `promoted` row and a stale `verified` row cannot be verified
        again (the candidate service only accepts `detected`), so the operator
        gets an explicit error instead of a confusing `blocked/verify`.
        """
        status = candidate["status"]
        if status == "verified" and _is_fresh(candidate.get("verified_at")):
            return dict(candidate)
        if status != "detected":
            raise HotspotError(
                "CANDIDATE_NOT_REVERIFIABLE",
                f"candidate is {status} and cannot be verified again; "
                "create a new candidate or wait for a fresh discovery",
            )
        return self.candidates.verify(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{key}:verify:{identity}", hotspot_id=identity,
        )["hotspot"]


def _stage_key(key: str, attempt: int) -> str:
    """Stage-key prefix for one attempt, always within the 200-char limit.

    The first attempt keeps the historical `{key}:stage` form.  A retry adds a
    six-character token (`{key}:<5 hex>`) so `MAX_BASE_KEY_LENGTH` (150) plus
    the token (6) plus the longest stage suffix (44) is exactly 200.  The token
    depends only on the attempt number, so a retry reuses the same stage keys.
    """
    if attempt == 1:
        return key
    return f"{key}:{hash_json(f'{key}:{attempt}')[:5]}"


def _base_key(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > MAX_BASE_KEY_LENGTH:
        raise HotspotError(
            "INVALID_HOTSPOT_COMMAND",
            f"idempotency_key must be nonempty and at most {MAX_BASE_KEY_LENGTH} characters",
        )
    return value.strip()


def _platforms(value: object, defaults: Sequence[str]) -> list[str]:
    if value is None:
        return list(defaults)
    if (isinstance(value, (str, bytes)) or not isinstance(value, Sequence)
            or not value):
        raise HotspotError(
            "INVALID_HOTSPOT_COMMAND", "platforms must be a nonempty list of strings",
        )
    targets: list[str] = []
    for platform in value:
        if not isinstance(platform, str) or not platform.strip():
            raise HotspotError(
                "INVALID_HOTSPOT_COMMAND", "platforms must be a nonempty list of strings",
            )
        targets.append(platform.strip())
    return targets


def _is_fresh(verified_at: object) -> bool:
    if not isinstance(verified_at, str):
        return False
    try:
        parsed = datetime.fromisoformat(verified_at.replace("Z", "+00:00"))
    except ValueError:
        return False
    if parsed.tzinfo is None:
        return False
    return datetime.now(timezone.utc) - parsed <= VERIFIED_REUSE_WINDOW


__all__ = ["HotspotPipeline", "QuoteFinderPort", "SearchPort"]
