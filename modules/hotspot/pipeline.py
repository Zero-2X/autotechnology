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

from typing import Any, Mapping, Protocol, Sequence

from .candidate import HotspotCandidateService
from .domain import PANEL_GATE_STATUSES, hash_json, text, uuid_text
from .errors import HotspotError
from .evidence import ExpertEvidenceService
from .panel import ExpertPanelService
from .scoring import HotspotScoreService

_SEARCH_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["candidates"],
    "properties": {
        "candidates": {
            "type": "array", "maxItems": 20,
            "items": {
                "type": "object", "additionalProperties": False,
                "required": ["title", "summary", "category", "sources"],
                "properties": {
                    "title": {"type": "string", "minLength": 1, "maxLength": 200},
                    "summary": {"type": "string", "minLength": 1, "maxLength": 2000},
                    "category": {"enum": ["new_model", "agent_capability", "landing", "other"]},
                    "event_date": {"type": "string"},
                    "sources": {
                        "type": "array", "minItems": 1, "maxItems": 10,
                        "items": {
                            "type": "object", "additionalProperties": False,
                            "required": ["url"],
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
                "required": ["speaker", "claim_quote", "source_url", "source_type"],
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

    def run(self, *, org_id: object, actor_id: object, trace_id: str,
            idempotency_key: str, query: str,
            platforms: Sequence[str] | None = None) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        key = text(idempotency_key, "idempotency_key", 200)
        search_query = text(query, "query", 400)
        targets = list(platforms or self._default_platforms)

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
            idempotency_key=f"{key}:discover", candidates=raw_candidates,
        )["candidates"]
        candidate = discovered[0]
        identity = candidate["id"]

        # 2. verify (hard gate): every source must survive a re-fetch.  A retry
        # of a blocked run dedupes to the already-verified candidate, so reuse
        # that row instead of attempting an invalid transition.
        if candidate["status"] in PANEL_GATE_STATUSES:
            verified = candidate
        else:
            verified = self.candidates.verify(
                org_id=org, actor_id=actor, trace_id=trace_id,
                idempotency_key=f"{key}:verify:{identity}", hotspot_id=identity,
            )["hotspot"]
        if verified["status"] != "verified":
            return {
                "status": "blocked", "stage": "verify", "candidate": verified,
                "evidence": [], "panel": None, "score": None, "draft": None,
                "reason": "no model-supplied source survived re-fetch verification",
            }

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
                idempotency_key=f"{key}:gather:{identity}", hotspot_id=identity,
                quotes=quotes,
            )["evidence"]
        verified_quotes = [row for row in gathered if row.get("quote_verified")]
        if not verified_quotes:
            return {
                "status": "blocked", "stage": "gather", "candidate": verified,
                "evidence": gathered, "panel": None, "score": None, "draft": None,
                "reason": "no expert quote appeared verbatim on its cited page",
            }

        # 4. panel: verified evidence only, always disclosed as AI.
        panel = self.panels.run(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{key}:panel:{identity}", hotspot_id=identity,
        )["panel"]

        # 5. hotspot score.
        hotspot_score = self.scores.score_hotspot(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{key}:score:{identity}", hotspot_id=identity,
        )["score"]

        # 6. draft: reuse the persisted draft on replay so the port runs once.
        draft = self.candidates.latest_draft(org_id=org, hotspot_id=identity)
        if draft is None:
            draft = self._draft(
                hotspot=verified, panel=panel, evidence=verified_quotes,
                platforms=targets,
            )
            if not isinstance(draft, Mapping) or not draft.get("draft_id"):
                raise HotspotError("DRAFT_PORT_FAILED", "draft port returned no draft_id")
            draft = self.candidates.save_draft(
                org_id=org, hotspot_id=identity, draft=draft,
            )

        # 7. output score for the first platform variant.
        first_variant = (draft.get("variants") or [{}])[0]
        output_score = None
        if first_variant.get("title") and first_variant.get("body"):
            output_score = self.scores.score_output(
                org_id=org, actor_id=actor, trace_id=trace_id,
                idempotency_key=f"{key}:output:{identity}",
                hotspot_id=identity, deliverable_ref=str(draft["draft_id"]),
                deliverable={
                    "title": first_variant["title"],
                    "body": first_variant["body"],
                    "platform": first_variant.get("platform"),
                },
            )["score"]

        return {
            "status": "complete", "stage": "done", "candidate": verified,
            "evidence": gathered, "panel": panel,
            "score": {"hotspot": hotspot_score, "output": output_score},
            "draft": dict(draft),
            "run_hash": hash_json({
                "candidate": identity,
                "panel": panel["id"],
                "draft": draft.get("draft_id"),
            }),
        }


__all__ = ["HotspotPipeline", "QuoteFinderPort", "SearchPort"]
