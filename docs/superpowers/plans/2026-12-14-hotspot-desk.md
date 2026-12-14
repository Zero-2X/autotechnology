# Hotspot Desk Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a hotspot radar with verified sources, traceable expert quotes, an AI review panel, dual scoring, draft generation, and a draft-prepare publish handoff, surfaced in a new standalone desk UI.

**Architecture:** New domain module `modules/hotspot/` (sqlite + append-only events + idempotent commands, same shape as `modules/topic/opportunity.py`). It reaches the outside world only through injected ports (`fetch`, `model`, `draft`). The composition root `apps/api/main.py` supplies those ports from existing `modules.content_studio` and `adapters.platform_browser`, because the architecture guard forbids cross-module imports. A new `apps/hotspot-desk/` static page is served by a new `apps/api/hotspot_routes.py` installer.

**Tech Stack:** Python 3.12+, FastAPI, sqlite3, jsonschema, httpx, pytest; plain HTML/CSS/JS + `node` for the desk build.

---

## Hard constraints read from the repo

- `docs/foundation/architecture-guard-v3.yaml`: `cross_module_import_rule: same_module_only`, `app_direct_sql_write: forbidden`. `modules/hotspot/*` may import only `modules.hotspot.*`, plus stdlib / `packages.*` / third-party. Every new table must appear under `table_owners` or `scripts/check_architecture.py` fails.
- `apps/api/main.py` is the composition root and may import every module, but it must never contain SQL against hotspot tables.
- `apps/api/console_auth.py` middleware: every path not in `PUBLIC` needs a session cookie; every non-GET needs `X-CSRF-Token` matching the session plus an allowed `Origin`. `modules/iam/domain/console_permissions.py::require_route` denies unknown mutations by default (`identity:create`), so every new route needs an explicit branch.
- Pre-existing red gates, not caused by this work: `scripts/repo_inventory.py --check` (report is stale) and `scripts/check_secrets.py` (1 existing finding). Do not treat them as regressions; do not "fix" them by regenerating baselines.
- `python -m pytest tests/unit/topic/test_evaluation.py -q` and `python scripts/check_architecture.py` are green on branch point. Use them as the smoke baseline.

## File structure

Create:

```
modules/hotspot/__init__.py                  # public exports
modules/hotspot/errors.py                    # HotspotError
modules/hotspot/domain.py                    # dataclasses + status constants
modules/hotspot/infrastructure.py            # sqlite schema + initialize()
modules/hotspot/candidate.py                 # HotspotCandidateService (discover/verify/reject)
modules/hotspot/evidence.py                  # ExpertEvidenceService (gather)
modules/hotspot/panel.py                     # ExpertPanelService (AI roundtable)
modules/hotspot/scoring.py                   # HotspotScoreService (dual score)
modules/hotspot/pipeline.py                  # orchestrates 1..6 with gates
modules/hotspot/ports.py                     # FetchPort, ModelPort, DraftPort protocols
apps/api/hotspot_routes.py                   # route installer (no SQL)
apps/hotspot-desk/dist/                      # built static output (committed like web-console dist)
apps/hotspot-desk/package.json
apps/hotspot-desk/scripts/build.mjs
apps/hotspot-desk/src/index.html
apps/hotspot-desk/src/app.js
apps/hotspot-desk/src/styles.css
tests/unit/hotspot/test_fetch_guard.py
tests/unit/hotspot/test_candidate_state.pytests/unit/hotspot/test_evidence_verify.py
tests/unit/hotspot/test_panel_quorum.py
tests/unit/hotspot/test_scoring.py
tests/unit/hotspot/test_pipeline_gates.py
tests/integration/test_hotspot_routes.py
```

Modify:

```
docs/foundation/architecture-guard-v3.yaml   # register hotspot_* table owners + bump baseline_version
modules/iam/domain/console_permissions.py    # add /internal/hotspots routes
apps/api/main.py                             # build ports, install hotspot routes, serve desk
scripts/start-workflow.ps1                   # build hotspot desk alongside web console
apps/web-console/src/index.html              # add a nav link to /hotspot-desk/ (one line)
```

Do not put SQL in `apps/`. Do not import `modules.content_studio` or `modules.distribution` from `modules/hotspot/`.

---

### Task 1: Shared public fetch guard

`modules/hotspot` must verify model-provided URLs without importing `modules.content_studio` (architecture guard). Extract the SSRF guard and readable-text extraction into a small package both modules can use. `packages/` is outside the `same_module_only` rule.

**Files:**
- Create: `packages/source_fetch/__init__.py`
- Create: `packages/source_fetch/public_fetch.py`
- Test: `tests/unit/hotspot/test_fetch_guard.py`

- [ ] **Step 1: Write the failing test**

`tests/unit/hotspot/test_fetch_guard.py`:

```python
import httpx
import pytest

from packages.source_fetch.public_fetch import (
    PublicFetchError,
    fetch_public_snapshot,
    validate_public_url,
)


def test_rejects_private_and_loopback_hosts():
    for url in (
        "http://127.0.0.1/x",
        "http://localhost/x",
        "http://10.0.0.5/x",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/x",
    ):
        with pytest.raises(PublicFetchError) as info:
            validate_public_url(url)
        assert info.value.code in {
            "INVALID_SOURCE_URL",
            "SOURCE_PRIVATE_NETWORK_BLOCKED",
            "SOURCE_HOST_UNRESOLVED",
        }


def test_rejects_credentials_and_non_http_schemes():
    for url in ("ftp://example.com/x", "https://user:pw@example.com/x"):
        with pytest.raises(PublicFetchError):
            validate_public_url(url)


def test_host_only_resolution_does_not_add_default_ports():
    # explicit IP literal keeps this test offline and deterministic
    assert validate_public_url("https://93.184.216.34/article") == "93.184.216.34"


def test_fetch_returns_readable_text_and_hash():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html; charset=utf-8"},
            text="<html><title>Hot news</title><main><p>Model X released.</p></main></html>",
        )

    snapshot = fetch_public_snapshot(
        "https://93.184.216.34/article",
        transport=httpx.MockTransport(handler),
    )
    assert snapshot["title"] == "Hot news"
    assert "Model X released." in snapshot["excerpt"]
    assert snapshot["http_status"] == 200
    assert len(snapshot["content_hash"]) == 64
    assert snapshot["url"] == "https://93.184.216.34/article"


def test_fetch_fails_closed_on_redirect_and_error():
    def redirect(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://elsewhere.test/"})

    with pytest.raises(PublicFetchError) as info:
        fetch_public_snapshot("https://93.184.216.34/a", transport=httpx.MockTransport(redirect))
    assert info.value.code == "SOURCE_REDIRECT_REQUIRES_REVIEW"

    def failure(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with pytest.raises(PublicFetchError) as info:
        fetch_public_snapshot("https://93.184.216.34/b", transport=httpx.MockTransport(failure))
    assert info.value.code == "SOURCE_FETCH_FAILED"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/unit/hotspot/test_fetch_guard.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'packages.source_fetch'`

- [ ] **Step 3: Write minimal implementation**

`packages/source_fetch/__init__.py`:

```python
"""Public-URL fetch with an SSRF guard, shared by content studio and hotspot."""

from .public_fetch import (
    MAX_EXCERPT_CHARS,
    MAX_SOURCE_BYTES,
    PublicFetchError,
    fetch_public_snapshot,
    readable_text,
    validate_public_url,
)

__all__ = [
    "MAX_EXCERPT_CHARS",
    "MAX_SOURCE_BYTES",
    "PublicFetchError",
    "fetch_public_snapshot",
    "readable_text",
    "validate_public_url",
]
```

`packages/source_fetch/public_fetch.py`:

```python
"""Fail-closed fetch of an operator- or model-named public page.

This module is deliberately dependency-light: it is imported by more than one
domain module, so it must not depend on FastAPI, ORM models, or any provider
SDK.  It never follows redirects, never accepts credentials in the URL, and
refuses any host that resolves to a private, loopback, link-local, reserved,
multicast, or unspecified address.
"""

from __future__ import annotations

import ipaddress
import socket
from hashlib import sha256
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse

import httpx


class PublicFetchError(ValueError):
    """Stable error returned to the caller as a machine-readable code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


MAX_SOURCE_BYTES = 1_500_000
MAX_EXCERPT_CHARS = 16_000
_ALLOWED_CONTENT_TYPES = {"text/html", "application/xhtml+xml", "text/plain", "application/json"}


class _ReadableTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.content_parts: list[str] = []
        self.title_parts: list[str] = []
        self._in_title = False
        self._in_content = 0
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in {"article", "main"}:
            self._in_content += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in {"article", "main"} and self._in_content:
            self._in_content -= 1

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        text = " ".join(data.split())
        if not text:
            return
        self.parts.append(text)
        if self._in_content:
            self.content_parts.append(text)
        if self._in_title:
            self.title_parts.append(text)


def validate_public_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise PublicFetchError("INVALID_SOURCE_URL", "source_url must be an http(s) URL")
    if parsed.username or parsed.password:
        raise PublicFetchError("INVALID_SOURCE_URL", "source_url cannot contain credentials")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise PublicFetchError("INVALID_SOURCE_URL", "source_url contains an invalid port") from exc
    host = parsed.hostname.rstrip(".")
    candidates: set[str] = set()
    try:
        candidates.add(str(ipaddress.ip_address(host)))
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except (OSError, socket.gaierror) as exc:
            raise PublicFetchError("SOURCE_HOST_UNRESOLVED", "source host could not be resolved") from exc
        candidates.update(str(item[4][0]) for item in infos if item and item[4])
    for value in candidates:
        address = ipaddress.ip_address(value)
        if (address.is_private or address.is_loopback or address.is_link_local
                or address.is_multicast or address.is_reserved or address.is_unspecified):
            raise PublicFetchError(
                "SOURCE_PRIVATE_NETWORK_BLOCKED",
                "source host resolves to a private or local network",
            )
    return host


def readable_text(content: bytes, content_type: str) -> tuple[str, str, str]:
    if len(content) > MAX_SOURCE_BYTES:
        raise PublicFetchError("SOURCE_TOO_LARGE", "source response exceeds the 1.5 MB limit")
    text = content.decode("utf-8", errors="replace")
    if content_type in {"text/html", "application/xhtml+xml"}:
        parser = _ReadableTextParser()
        parser.feed(text)
        parser.close()
        title = " ".join(parser.title_parts).strip()
        focused = " ".join(parser.content_parts).strip()
        body = " ".join(part for part in (title, focused or " ".join(parser.parts)) if part).strip()
    else:
        title = ""
        body = " ".join(text.split())
    if not body:
        raise PublicFetchError("SOURCE_EMPTY", "source page did not contain readable text")
    return title[:300], body[:MAX_EXCERPT_CHARS], sha256(content).hexdigest()


def fetch_public_snapshot(
    url: str,
    *,
    transport: httpx.BaseTransport | None = None,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """Fetch one public page and return a reviewable, hashed snapshot."""
    host = validate_public_url(url.strip())
    try:
        with httpx.Client(
            follow_redirects=False,
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": "AIContentWorkflowHotspotVerify/1.0"},
        ) as client:
            with client.stream("GET", url) as response:
                if 300 <= response.status_code < 400:
                    raise PublicFetchError(
                        "SOURCE_REDIRECT_REQUIRES_REVIEW",
                        "source redirects require an explicit operator review",
                    )
                if response.status_code >= 400:
                    raise PublicFetchError(
                        "SOURCE_FETCH_FAILED",
                        f"source page returned HTTP {response.status_code}",
                    )
                content_length = response.headers.get("content-length")
                declared = int(content_length) if content_length else None
                if declared is not None and declared > MAX_SOURCE_BYTES:
                    raise PublicFetchError("SOURCE_TOO_LARGE", "source response exceeds the 1.5 MB limit")
                chunks: list[bytes] = []
                total = 0
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > MAX_SOURCE_BYTES:
                        raise PublicFetchError("SOURCE_TOO_LARGE", "source response exceeds the 1.5 MB limit")
                    chunks.append(chunk)
                status = response.status_code
                content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    except httpx.HTTPError as exc:
        raise PublicFetchError("SOURCE_FETCH_FAILED", "source page could not be fetched") from exc
    if content_type not in _ALLOWED_CONTENT_TYPES:
        raise PublicFetchError(
            "SOURCE_CONTENT_TYPE_UNSUPPORTED",
            "source must be HTML, plain text, or JSON",
        )
    title, excerpt, digest = readable_text(b"".join(chunks), content_type)
    return {
        "url": url,
        "host": host,
        "title": title or host,
        "excerpt": excerpt,
        "content_hash": digest,
        "content_type": content_type,
        "http_status": status,
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/unit/hotspot/test_fetch_guard.py -q`
Expected: `5 passed`

- [ ] **Step 5: Point the existing source importer at the shared guard**

`modules/content_studio/source_import.py` keeps its public names (`SourceImportError`, `_public_host`, `_readable_text`, `fetch_source_snapshot`) so nothing downstream breaks, but delegates to the shared package. Replace the `_public_host` and `_readable_text` bodies:

```python
from packages.source_fetch.public_fetch import (
    MAX_EXCERPT_CHARS,
    MAX_SOURCE_BYTES,
    PublicFetchError,
    readable_text as _shared_readable_text,
    validate_public_url,
)


def _public_host(url: str) -> str:
    try:
        return validate_public_url(url)
    except PublicFetchError as exc:
        raise SourceImportError(exc.code, str(exc)) from exc


def _readable_text(content: bytes, content_type: str) -> tuple[str, str, str]:
    try:
        return _shared_readable_text(content, content_type)
    except PublicFetchError as exc:
        raise SourceImportError(exc.code, str(exc)) from exc
```

Delete the now-unused local `_ReadableTextParser`, `ipaddress`, and `socket` imports only if `python -m pyflakes` (or `ruff`) reports them as unused. Keep `MAX_SOURCE_BYTES` re-exported because `source_collection.py` imports it from here.

- [ ] **Step 6: Verify nothing regressed**

Run: `python -m pytest tests/unit tests/integration -q -k "source or import"`
Run: `python scripts/check_architecture.py`
Expected: tests pass; `architecture_errors=0`

- [ ] **Step 7: Commit**

```bash
git add packages/source_fetch modules/content_studio/source_import.py tests/unit/hotspot/test_fetch_guard.py
git commit -m "feat: extract shared public fetch guard with SSRF protection"
```

---

### Task 2: Hotspot schema, limits, and shared helpers

**Files:**
- Create: `modules/hotspot/__init__.py`
- Create: `modules/hotspot/errors.py`
- Create: `modules/hotspot/domain.py`
- Create: `modules/hotspot/infrastructure.py`
- Test: `tests/unit/hotspot/test_candidate_state.py`

- [ ] **Step 1: Write the failing test**

`tests/unit/hotspot/test_candidate_state.py`:

```python
import sqlite3

import pytest

from modules.hotspot.errors import HotspotError
from modules.hotspot.infrastructure import initialize


def make_db():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize(connection)
    return connection


def test_initialize_is_idempotent_and_creates_expected_tables():
    connection = make_db()
    initialize(connection)
    tables = {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    assert {
        "hotspot_candidates",
        "hotspot_evidence",
        "hotspot_panels",
        "hotspot_scores",
        "hotspot_drafts",
        "hotspot_commands",
        "hotspot_events",
    } <= tables


def test_event_tables_reject_update_and_delete():
    connection = make_db()
    connection.execute(
        "INSERT INTO hotspot_events (event_id, org_id, hotspot_id, event_type, envelope) "
        "VALUES ('e1','o1','h1','hotspot.discovered','{}')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("UPDATE hotspot_events SET event_type='x' WHERE event_id='e1'")
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("DELETE FROM hotspot_events WHERE event_id='e1'")


def test_status_values_are_closed_and_error_carries_a_code():
    from modules.hotspot.domain import CANDIDATE_STATUSES

    assert CANDIDATE_STATUSES == {
        "detected", "verified", "unverified_source", "rejected", "promoted",
    }
    error = HotspotError("PIPELINE_GATE_BLOCKED", "verify must pass before gather")
    assert error.code == "PIPELINE_GATE_BLOCKED"
    assert isinstance(error, ValueError)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/unit/hotspot/test_candidate_state.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'modules.hotspot'`

- [ ] **Step 3: Write minimal implementation**

`modules/hotspot/errors.py`:

```python
"""Stable, machine-readable hotspot errors."""

from __future__ import annotations


class HotspotError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
```

`modules/hotspot/domain.py`:

```python
"""Closed value sets and small helpers shared by the hotspot services."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Any

from .errors import HotspotError


CATEGORIES = frozenset({"new_model", "agent_capability", "landing", "other"})
CANDIDATE_STATUSES = frozenset({
    "detected", "verified", "unverified_source", "rejected", "promoted",
})
EVIDENCE_SOURCE_TYPES = frozenset({
    "official_blog", "paper", "interview", "social", "talk", "other",
})
HOTSPOT_DIMENSIONS = ("novelty", "impact", "verifiability", "timing_window")
OUTPUT_DIMENSIONS = ("accuracy", "depth", "readability", "expert_citation_density", "hook_strength")
SCORING_VERSIONS = {"hotspot": "hotspot-score-v1", "output": "output-score-v1"}
PANEL_DISCLOSURE = "ai_panel_not_human_experts"


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def hash_json(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode("utf-8")).hexdigest()


def text(value: object, name: str, limit: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise HotspotError(
            "INVALID_HOTSPOT_COMMAND",
            f"{name} must be nonempty and at most {limit} characters",
        )
    return value.strip()


def optional_text(value: object, name: str, limit: int = 512) -> str | None:
    if value is None or value == "":
        return None
    return text(value, name, limit)


def uuid_text(value: object, name: str) -> str:
    from uuid import UUID
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise HotspotError("INVALID_HOTSPOT_COMMAND", f"{name} must be a UUID") from exc


def category(value: object) -> str:
    if value not in CATEGORIES:
        raise HotspotError("INVALID_CATEGORY", f"category must be one of {sorted(CATEGORIES)}")
    return str(value)


def timestamp(value: object, name: str, *, optional: bool = False) -> str | None:
    if value is None and optional:
        return None
    if not isinstance(value, str):
        raise HotspotError("INVALID_TIMESTAMP", f"{name} must be a UTC timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise HotspotError("INVALID_TIMESTAMP", f"{name} must be a UTC timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise HotspotError("INVALID_TIMESTAMP", f"{name} must use UTC")
    return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
```

`modules/hotspot/infrastructure.py`:

```python
"""SQLite tables for hotspot candidates, evidence, panels, scores, and events.

Every table is owned by the `hotspot` module and must be registered in
`docs/foundation/architecture-guard-v3.yaml`; otherwise the architecture gate
rejects any write from this module.
"""

from __future__ import annotations


def initialize(connection) -> None:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_candidates ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, canonical_key TEXT NOT NULL, "
        "category TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL, "
        "sources_json TEXT NOT NULL, version INTEGER NOT NULL, created_at TEXT NOT NULL, "
        "updated_at TEXT NOT NULL, UNIQUE(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_candidates_org_status "
        "ON hotspot_candidates(org_id, status, updated_at)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_candidates_org_key "
        "ON hotspot_candidates(org_id, canonical_key)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_evidence ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "source_url TEXT NOT NULL, quote_verified INTEGER NOT NULL, "
        "payload TEXT NOT NULL, captured_at TEXT NOT NULL, "
        "UNIQUE(org_id, id), "
        "FOREIGN KEY(org_id, hotspot_id) REFERENCES hotspot_candidates(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_evidence_hotspot "
        "ON hotspot_evidence(org_id, hotspot_id, quote_verified)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_panels ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "snapshot_hash TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL, "
        "UNIQUE(org_id, id), "
        "FOREIGN KEY(org_id, hotspot_id) REFERENCES hotspot_candidates(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_panels_hotspot "
        "ON hotspot_panels(org_id, hotspot_id, created_at)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_scores ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "kind TEXT NOT NULL, deliverable_ref TEXT, "
        "scoring_version TEXT NOT NULL, snapshot_hash TEXT NOT NULL, "
        "payload TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(org_id, id), "
        "FOREIGN KEY(org_id, hotspot_id) REFERENCES hotspot_candidates(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_scores_hotspot_kind "
        "ON hotspot_scores(org_id, hotspot_id, kind, created_at)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_drafts ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "payload TEXT NOT NULL, created_at TEXT NOT NULL, "
        "UNIQUE(org_id, id), "
        "FOREIGN KEY(org_id, hotspot_id) REFERENCES hotspot_candidates(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_drafts_hotspot "
        "ON hotspot_drafts(org_id, hotspot_id, created_at)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_commands ("
        "org_id TEXT NOT NULL, idempotency_key TEXT NOT NULL, payload_hash TEXT NOT NULL, "
        "actor_id TEXT NOT NULL, trace_id TEXT NOT NULL, response TEXT NOT NULL, "
        "PRIMARY KEY(org_id, idempotency_key))"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_events ("
        "event_id TEXT PRIMARY KEY, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "event_type TEXT NOT NULL, sequence INTEGER NOT NULL, envelope TEXT NOT NULL, "
        "UNIQUE(org_id, hotspot_id, sequence))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_events_hotspot "
        "ON hotspot_events(org_id, hotspot_id, sequence)"
    )
    for table in ("hotspot_events", "hotspot_commands"):
        for action in ("UPDATE", "DELETE"):
            connection.execute(
                f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()} BEFORE {action} ON {table} "
                f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END"
            )
    connection.commit()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/unit/hotspot/test_candidate_state.py -q`
Expected: `3 passed`

- [ ] **Step 5: Register the tables with the architecture guard**

Edit `docs/foundation/architecture-guard-v3.yaml`: bump `baseline_version` from `3` to `4`, and append under `table_owners` (keep keys sorted with the surrounding list):

```yaml
  hotspot_candidates: hotspot
  hotspot_evidence: hotspot
  hotspot_panels: hotspot
  hotspot_scores: hotspot
  hotspot_drafts: hotspot
  hotspot_commands: hotspot
  hotspot_events: hotspot
```

Also update the `# Revision 3 ...` comment at the top of the file to say revision 4 registers the hotspot tables.

Then update `packages/contracts/jsonschema/architecture-guard.schema.json`: change `"baseline_version": {"type": "integer", "minimum": 1}` (it is already `minimum: 1`, so no change is needed) — verify by reading it; if it pins a constant, relax it to `minimum: 1`.

- [ ] **Step 6: Run the guard**

Run: `python scripts/check_architecture.py`
Expected: `architecture_errors=0`

- [ ] **Step 7: Commit**

```bash
git add modules/hotspot tests/unit/hotspot/test_candidate_state.py docs/foundation/architecture-guard-v3.yaml
git commit -m "feat: add hotspot sqlite schema and architecture-guard owners"
```

---

### Task 3: Candidate service — discover, verify, reject

The gate that matters: a model-named URL is only trusted after `verify` re-fetches it and finds the summary keywords in the page text. If it fails, the candidate goes `unverified_source` and cannot be gathered from.

**Files:**
- Create: `modules/hotspot/candidate.py`
- Test: `tests/unit/hotspot/test_candidate_state.py` (extend)

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/hotspot/test_candidate_state.py`:

```python
from modules.hotspot.candidate import HotspotCandidateService
from packages.source_fetch.public_fetch import PublicFetchError


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        value = self.pages.get(url)
        if isinstance(value, Exception):
            raise value
        return value


def page(url, text):
    return {
        "url": url,
        "host": "fixture.test",
        "title": "Fixture title",
        "excerpt": text,
        "content_hash": "a" * 64,
        "content_type": "text/html",
        "http_status": 200,
    }


def service(monkeypatch, tmp_path, fetcher):
    from modules.hotspot.candidate import HotspotCandidateService
    return HotspotCandidateService(
        str(tmp_path / "hotspot.sqlite3"), fetcher=fetcher, fetch_timeout=1.0,
    )


def test_discover_creates_detected_candidate_with_source_list(tmp_path):
    fetcher = FakeFetcher({})
    svc = service(None, tmp_path, fetcher)
    result = svc.discover(
        org_id="00000000-0000-4000-8000-000000000001",
        actor_id="00000000-0000-4000-8000-000000000002",
        trace_id="t",
        idempotency_key="discover-1",
        candidates=[{
            "title": "Model X 发布",
            "summary": "Model X 在推理基准上提升 30%。",
            "category": "new_model",
            "event_date": "2026-12-10T00:00:00Z",
            "sources": [{"url": "https://fixture.test/a", "title": "Official"}],
        }],
    )
    rows = result["candidates"]
    assert len(rows) == 1
    assert rows[0]["status"] == "detected"
    assert rows[0]["sources"][0]["url"] == "https://fixture.test/a"
    assert fetcher.calls == []  # discover never fetches


def test_verify_passes_only_when_fetch_is_reachable_and_hits_summary(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page("https://fixture.test/a", "今日 Model X 正式发布，推理提升 30%。"),
        "https://fixture.test/b": page("https://fixture.test/b", "Unrelated cooking recipe."),
        "https://fixture.test/c": PublicFetchError("SOURCE_FETCH_FAILED", "boom"),
    })
    svc = service(None, tmp_path, fetcher)
    org = "00000000-0000-4000-8000-000000000001"
    actor = "00000000-0000-4000-8000-000000000002"
    made = svc.discover(
        org_id=org, actor_id=actor, trace_id="t", idempotency_key="d",
        candidates=[
            {"title": "A 好", "summary": "Model X 推理提升 30%", "category": "new_model",
             "sources": [{"url": "https://fixture.test/a"}]},
            {"title": "B 不相关", "summary": "Model X 推理提升 30%", "category": "new_model",
             "sources": [{"url": "https://fixture.test/b"}]},
            {"title": "C 抓不到", "summary": "Model X 推理提升 30%", "category": "new_model",
             "sources": [{"url": "https://fixture.test/c"}]},
        ],
    )["candidates"]
    for item in made:
        svc.verify(
            org_id=org, actor_id=actor, trace_id="t",
            idempotency_key=f"v-{item['id']}", hotspot_id=item["id"],
        )
    statuses = {item["title"]: svc.get(org_id=org, hotspot_id=item["id"])["status"] for item in made}
    assert statuses["A 好"] == "verified"
    assert statuses["B 不相关"] == "unverified_source"
    assert statuses["C 抓不到"] == "unverified_source"
    assert len(fetcher.calls) == 3


def test_verify_is_idempotent_and_rejects_double_verify(tmp_path):
    fetcher = FakeFetcher({"https://fixture.test/a": page("https://fixture.test/a", "Model X 发布")})
    svc = service(None, tmp_path, fetcher)
    org = "00000000-0000-4000-8000-000000000001"
    actor = "00000000-0000-4000-8000-000000000002"
    item = svc.discover(
        org_id=org, actor_id=actor, trace_id="t", idempotency_key="d",
        candidates=[{"title": "A", "summary": "Model X 发布", "category": "new_model",
                     "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]
    first = svc.verify(org_id=org, actor_id=actor, trace_id="t",
                       idempotency_key="v1", hotspot_id=item["id"])
    again = svc.verify(org_id=org, actor_id=actor, trace_id="t",
                       idempotency_key="v1", hotspot_id=item["id"])
    assert first == again  # same key replays, no second fetch beyond the replay
    assert len(fetcher.calls) == 1
    with pytest.raises(HotspotError) as info:
        svc.verify(org_id=org, actor_id=actor, trace_id="t",
                   idempotency_key="v2", hotspot_id=item["id"])
    assert info.value.code == "INVALID_STATUS_TRANSITION"


def test_verify_requires_at_least_one_source(tmp_path):
    svc = service(None, tmp_path, FakeFetcher({}))
    org = "00000000-0000-4000-8000-000000000001"
    actor = "00000000-0000-4000-8000-000000000002"
    with pytest.raises(HotspotError) as info:
        svc.discover(
            org_id=org, actor_id=actor, trace_id="t", idempotency_key="d",
            candidates=[{"title": "No source", "summary": "x", "category": "other", "sources": []}],
        )
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"


def test_dedupe_by_canonical_title(tmp_path):
    svc = service(None, tmp_path, FakeFetcher({}))
    org = "00000000-0000-4000-8000-000000000001"
    actor = "00000000-0000-4000-8000-000000000002"
    payload = {"title": "Model X 发布", "summary": "x", "category": "new_model",
               "sources": [{"url": "https://fixture.test/a"}]}
    first = svc.discover(org_id=org, actor_id=actor, trace_id="t",
                         idempotency_key="d1", candidates=[payload])["candidates"][0]
    second = svc.discover(org_id=org, actor_id=actor, trace_id="t",
                          idempotency_key="d2", candidates=[payload])["candidates"][0]
    assert first["id"] == second["id"]
    assert second["deduplicated"] is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/unit/hotspot/test_candidate_state.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'modules.hotspot.candidate'`

- [ ] **Step 3: Write the service**

`modules/hotspot/candidate.py`:

```python
"""Hotspot candidate lifecycle: discover, verify, reject.

`discover` never fetches anything.  `verify` is the trust boundary: it
re-fetches every model-supplied URL with the shared SSRF guard and requires the
retrieved text to contain keywords from the candidate summary.  Only a
`verified` candidate may be handed to evidence gathering.
"""

from __future__ import annotations

import json
import re
import sqlite3
from threading import RLock
from typing import Any, Callable, Mapping, Sequence
from uuid import uuid4

from .domain import (
    CANDIDATE_STATUSES,
    category as check_category,
    hash_json,
    now,
    optional_text,
    text,
    timestamp,
    uuid_text,
)
from .errors import HotspotError
from .infrastructure import initialize


FetchPort = Callable[[str], Mapping[str, Any]]
_LATIN_WORD = re.compile(r"[A-Za-z0-9_]{2,}", re.UNICODE)
_CJK_RUN = re.compile(r"[一-鿿]+", re.UNICODE)
MIN_KEYWORD_HITS = 2
CJK_NGRAM = 3


def _keywords(value: str) -> set[str]:
    """Latin/number tokens plus CJK n-grams.

    CJK text has no spaces, so a whitespace tokenizer would treat an entire
    sentence as one token and never match a paraphrased page.  N-grams of
    length 3 are specific enough to avoid bigram false positives while still
    matching exact phrases across minor edits.
    """
    lowered = value.lower()
    tokens = set(_LATIN_WORD.findall(lowered))
    for run in _CJK_RUN.findall(lowered):
        if len(run) <= CJK_NGRAM:
            tokens.add(run)
        else:
            tokens.update(run[i:i + CJK_NGRAM] for i in range(len(run) - CJK_NGRAM + 1))
    return tokens


class HotspotCandidateService:
    def __init__(
        self,
        database: str,
        *,
        fetcher: FetchPort,
        fetch_timeout: float = 8.0,
    ) -> None:
        self._connection = sqlite3.connect(str(database), timeout=30, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys=ON")
        initialize(self._connection)
        self._lock = RLock()
        self._fetcher = fetcher
        self._fetch_timeout = fetch_timeout

    def close(self) -> None:
        self._connection.close()

    # -- idempotency -----------------------------------------------------

    def _prior(self, org: str, key: str, digest: str) -> dict[str, Any] | None:
        row = self._connection.execute(
            "SELECT payload_hash, response FROM hotspot_commands WHERE org_id=? AND idempotency_key=?",
            (org, key),
        ).fetchone()
        if row is None:
            return None
        if row["payload_hash"] != digest:
            raise HotspotError("IDEMPOTENCY_KEY_REUSED", "command payload differs from prior request")
        return json.loads(row["response"])

    def _save_command(self, org: str, key: str, digest: str, actor: str, trace: str,
                      response: dict[str, Any]) -> None:
        self._connection.execute(
            "INSERT INTO hotspot_commands (org_id, idempotency_key, payload_hash, actor_id, trace_id, response) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (org, key, digest, actor, trace, json.dumps(response, ensure_ascii=False, sort_keys=True)),
        )

    def _emit(self, org: str, hotspot_id: str, event_type: str, envelope: dict[str, Any]) -> None:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) FROM hotspot_events WHERE org_id=? AND hotspot_id=?",
            (org, hotspot_id),
        ).fetchone()
        sequence = int(row[0]) + 1
        self._connection.execute(
            "INSERT INTO hotspot_events (event_id, org_id, hotspot_id, event_type, sequence, envelope) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (str(uuid4()), org, hotspot_id, event_type, sequence,
             json.dumps(envelope, ensure_ascii=False, sort_keys=True)),
        )

    # -- reads -----------------------------------------------------------

    def get(self, *, org_id: object, hotspot_id: object) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        row = self._connection.execute(
            "SELECT payload, sources_json, status FROM hotspot_candidates WHERE org_id=? AND id=?",
            (org, identity),
        ).fetchone()
        if row is None:
            raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot is not in this organization")
        payload = json.loads(row["payload"])
        payload["sources"] = json.loads(row["sources_json"])
        payload["status"] = str(row["status"])
        return payload

    def list(self, *, org_id: object, status: str | None = None,
             category: str | None = None, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        clauses = ["org_id=?"]
        values: list[Any] = [org]
        if status:
            if status not in CANDIDATE_STATUSES:
                raise HotspotError("INVALID_HOTSPOT_COMMAND", "unknown status filter")
            clauses.append("status=?")
            values.append(status)
        if category:
            clauses.append("category=?")
            values.append(check_category(category))
        if limit < 1 or limit > 200 or offset < 0:
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "limit must be 1..200 and offset >= 0")
        rows = self._connection.execute(
            f"SELECT payload, sources_json, status FROM hotspot_candidates WHERE {' AND '.join(clauses)} "
            "ORDER BY updated_at DESC, id LIMIT ? OFFSET ?",
            (*values, limit, offset),
        ).fetchall()
        items = []
        for row in rows:
            item = json.loads(row["payload"])
            item["sources"] = json.loads(row["sources_json"])
            item["status"] = str(row["status"])
            items.append(item)
        return {"items": items, "limit": limit, "offset": offset}

    # -- writes ----------------------------------------------------------

    def discover(
        self,
        *,
        org_id: object,
        actor_id: object,
        trace_id: str,
        idempotency_key: str,
        candidates: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        key = text(idempotency_key, "idempotency_key", 200)
        if not isinstance(candidates, Sequence) or isinstance(candidates, (str, bytes)) or not candidates:
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "at least one candidate is required")
        if len(candidates) > 50:
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "at most 50 candidates per discover call")
        normalized = []
        for raw in candidates:
            if not isinstance(raw, Mapping):
                raise HotspotError("INVALID_HOTSPOT_COMMAND", "each candidate must be an object")
            title = text(raw.get("title"), "title", 200)
            summary = text(raw.get("summary"), "summary", 2000)
            kind = check_category(raw.get("category"))
            event_date = timestamp(raw.get("event_date"), "event_date", optional=True)
            sources = raw.get("sources") or []
            if not isinstance(sources, Sequence) or isinstance(sources, (str, bytes)) or not sources:
                raise HotspotError("INVALID_HOTSPOT_COMMAND", "each candidate needs at least one source URL")
            if len(sources) > 10:
                raise HotspotError("INVALID_HOTSPOT_COMMAND", "at most 10 sources per candidate")
            clean_sources = []
            for source in sources:
                if not isinstance(source, Mapping):
                    raise HotspotError("INVALID_HOTSPOT_COMMAND", "each source must be an object")
                clean_sources.append({
                    "url": text(source.get("url"), "source.url", 2048),
                    "title": optional_text(source.get("title"), "source.title", 300),
                    "excerpt": optional_text(source.get("excerpt"), "source.excerpt", 2000),
                    "fetch_ok": False,
                    "fetch_error": None,
                    "fetched_hash": None,
                    "fetched_at": None,
                    "http_status": None,
                })
            canonical_key = " ".join(title.casefold().split())
            normalized.append({
                "title": title, "summary": summary, "category": kind,
                "event_date": event_date, "canonical_key": canonical_key,
                "sources": clean_sources,
            })
        digest = hash_json({"candidates": normalized})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(org, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                results = []
                for item in normalized:
                    existing = self._connection.execute(
                        "SELECT id FROM hotspot_candidates WHERE org_id=? AND canonical_key=? "
                        "AND status IN ('detected','verified','promoted')",
                        (org, item["canonical_key"]),
                    ).fetchone()
                    if existing is not None:
                        record = self.get(org_id=org, hotspot_id=existing["id"])
                        record["deduplicated"] = True
                        results.append(record)
                        continue
                    identity = str(uuid4())
                    stamp = now()
                    payload = {
                        "id": identity, "org_id": org, "title": item["title"],
                        "summary": item["summary"], "category": item["category"],
                        "event_date": item["event_date"], "detected_at": stamp,
                        "status": "detected", "version": 0,
                    }
                    self._connection.execute(
                        "INSERT INTO hotspot_candidates (id, org_id, canonical_key, category, status, "
                        "payload, sources_json, version, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?)",
                        (identity, org, item["canonical_key"], item["category"], "detected",
                         json.dumps(payload, ensure_ascii=False, sort_keys=True),
                         json.dumps(item["sources"], ensure_ascii=False, sort_keys=True), stamp, stamp),
                    )
                    self._emit(org, identity, "hotspot.discovered",
                               {"hotspot_id": identity, "title": item["title"], "at": stamp})
                    payload["sources"] = item["sources"]
                    payload["deduplicated"] = False
                    results.append(payload)
                response = {"candidates": results}
                self._save_command(org, key, digest, actor, trace_id, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def verify(
        self,
        *,
        org_id: object,
        actor_id: object,
        trace_id: str,
        idempotency_key: str,
        hotspot_id: object,
    ) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        key = text(idempotency_key, "idempotency_key", 200)
        digest = hash_json({"verify": identity})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(org, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                record = self._get_row(org, identity)
                if record["status"] not in {"detected"}:
                    raise HotspotError(
                        "INVALID_STATUS_TRANSITION",
                        f"cannot verify candidate in status {record['status']}",
                    )
                summary_keywords = _keywords(record["summary"]) | _keywords(record["title"])
                verified_sources = []
                failures = []
                for source in record["sources"]:
                    checked = dict(source)
                    try:
                        snapshot = self._fetcher(source["url"])
                    except Exception as exc:  # fetcher contract: any failure is a verify failure
                        checked["fetch_error"] = getattr(exc, "code", None) or "SOURCE_FETCH_FAILED"
                        failures.append({"url": source["url"], "reason": checked["fetch_error"]})
                        verified_sources.append(checked)
                        continue
                    body = str(snapshot.get("excerpt") or "")
                    hits = len(summary_keywords & _keywords(body))
                    if hits < MIN_KEYWORD_HITS:
                        checked["fetch_error"] = "SUMMARY_NOT_FOUND_IN_PAGE"
                        failures.append({"url": source["url"], "reason": "SUMMARY_NOT_FOUND_IN_PAGE",
                                         "keyword_hits": hits})
                        verified_sources.append(checked)
                        continue
                    checked.update({
                        "fetch_ok": True, "fetch_error": None,
                        "fetched_hash": snapshot.get("content_hash"),
                        "fetched_at": now(), "http_status": snapshot.get("http_status"),
                    })
                    verified_sources.append(checked)
                if not all(source["fetch_ok"] for source in verified_sources):
                    new_status = "unverified_source"
                else:
                    new_status = "verified"
                payload = dict(record)
                payload.pop("sources", None)
                payload["status"] = new_status
                payload["version"] = int(record["version"]) + 1
                payload["verified_at"] = now() if new_status == "verified" else None
                payload["verification_failures"] = failures
                stamp = now()
                self._connection.execute(
                    "UPDATE hotspot_candidates SET status=?, payload=?, sources_json=?, version=?, updated_at=? "
                    "WHERE org_id=? AND id=?",
                    (new_status, json.dumps(payload, ensure_ascii=False, sort_keys=True),
                     json.dumps(verified_sources, ensure_ascii=False, sort_keys=True),
                     payload["version"], stamp, org, identity),
                )
                self._emit(org, identity, f"hotspot.{new_status}",
                           {"hotspot_id": identity, "at": stamp, "failures": failures})
                response = {"hotspot": {**payload, "sources": verified_sources}}
                self._save_command(org, key, digest, actor, trace_id, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def reject(self, *, org_id: object, actor_id: object, trace_id: str,
               idempotency_key: str, hotspot_id: object, reason: str) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        key = text(idempotency_key, "idempotency_key", 200)
        note = text(reason, "reason", 500)
        digest = hash_json({"reject": identity, "reason": note})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(org, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                record = self._get_row(org, identity)
                if record["status"] in {"rejected", "promoted"}:
                    raise HotspotError(
                        "INVALID_STATUS_TRANSITION",
                        f"cannot reject candidate in status {record['status']}",
                    )
                payload = dict(record)
                payload.pop("sources", None)
                payload["status"] = "rejected"
                payload["version"] = int(record["version"]) + 1
                payload["rejection"] = {"reason": note, "actor_id": actor, "at": now()}
                stamp = now()
                self._connection.execute(
                    "UPDATE hotspot_candidates SET status='rejected', payload=?, version=?, updated_at=? "
                    "WHERE org_id=? AND id=?",
                    (json.dumps(payload, ensure_ascii=False, sort_keys=True),
                     payload["version"], stamp, org, identity),
                )
                self._emit(org, identity, "hotspot.rejected",
                           {"hotspot_id": identity, "at": stamp, "reason": note})
                response = {"hotspot": {**payload, "sources": record["sources"]}}
                self._save_command(org, key, digest, actor, trace_id, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def save_draft(self, *, org_id: object, hotspot_id: object,
                   draft: Mapping[str, Any]) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        if not isinstance(draft, Mapping):
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "draft must be an object")
        draft_id = text(draft.get("draft_id"), "draft_id", 200)
        existing = self._connection.execute(
            "SELECT payload FROM hotspot_drafts WHERE org_id=? AND id=?",
            (org, draft_id),
        ).fetchone()
        record = {
            "draft_id": draft_id, "org_id": org, "hotspot_id": identity,
            "created_at": (json.loads(existing["payload"])["created_at"]
                           if existing is not None else now()),
            "payload": {str(key): value for key, value in draft.items() if key != "draft_id"},
        }
        self._connection.execute(
            "INSERT OR REPLACE INTO hotspot_drafts (id, org_id, hotspot_id, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (draft_id, org, identity,
             json.dumps(record, ensure_ascii=False, sort_keys=True), record["created_at"]),
        )
        self._connection.commit()
        return {"draft_id": draft_id, **record["payload"]}

    def latest_draft(self, *, org_id: object, hotspot_id: object) -> dict[str, Any] | None:
        org = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        row = self._connection.execute(
            "SELECT payload FROM hotspot_drafts WHERE org_id=? AND hotspot_id=? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (org, identity),
        ).fetchone()
        if row is None:
            return None
        record = json.loads(row["payload"])
        return {"draft_id": record["draft_id"], **record["payload"]}

    def _get_row(self, org: str, identity: str) -> dict[str, Any]:
        row = self._connection.execute(
            "SELECT payload, sources_json, status FROM hotspot_candidates WHERE org_id=? AND id=?",
            (org, identity),
        ).fetchone()
        if row is None:
            raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot is not in this organization")
        payload = json.loads(row["payload"])
        payload["sources"] = json.loads(row["sources_json"])
        payload["status"] = str(row["status"])
        return payload
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/unit/hotspot/test_candidate_state.py -q`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add modules/hotspot/candidate.py tests/unit/hotspot/test_candidate_state.py
git commit -m "feat: add hotspot candidate discover/verify/reject gate"
```

---

### Task 4: Expert evidence — gather real quotes, verify verbatim

**Files:**
- Create: `modules/hotspot/evidence.py`
- Create: `modules/hotspot/ports.py`
- Test: `tests/unit/hotspot/test_evidence_verify.py`

- [ ] **Step 1: Write the failing test**

`tests/unit/hotspot/test_evidence_verify.py`:

```python
import sqlite3

import pytest

from modules.hotspot.candidate import HotspotCandidateService
from modules.hotspot.errors import HotspotError
from modules.hotspot.evidence import ExpertEvidenceService
from modules.hotspot.infrastructure import initialize

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages

    def __call__(self, url):
        value = self.pages.get(url)
        if isinstance(value, Exception):
            raise value
        if value is None:
            raise RuntimeError("unexpected url " + url)
        return value


def page(url, text):
    return {"url": url, "host": "fixture.test", "title": "t", "excerpt": text,
            "content_hash": "b" * 64, "content_type": "text/html", "http_status": 200}


def make(tmp_path, pages):
    db = str(tmp_path / "hotspot.sqlite3")
    fetcher = FakeFetcher(pages)
    initialize(sqlite3.connect(db))
    candidate = HotspotCandidateService(db, fetcher=fetcher)
    evidence = ExpertEvidenceService(db, fetcher=fetcher)
    return candidate, evidence


def verified_candidate(candidate):
    made = candidate.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="d",
        candidates=[{"title": "Model X 发布", "summary": "Model X 推理提升 30%",
                     "category": "new_model", "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]
    candidate.verify(org_id=ORG, actor_id=ACTOR, trace_id="t",
                     idempotency_key="v", hotspot_id=made["id"])
    return made["id"]


def test_gather_requires_verified_candidate(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    made = candidate.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="d",
        candidates=[{"title": "Unverified", "summary": "x", "category": "other",
                     "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]
    with pytest.raises(HotspotError) as info:
        evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                        hotspot_id=made["id"], quotes=[{
                            "speaker": "Alice", "claim_quote": "这是范式转变",
                            "source_url": "https://fixture.test/q",
                            "source_type": "interview"}])
    assert info.value.code == "PIPELINE_GATE_BLOCKED"


def test_gather_marks_verbatim_hit_and_keeps_misses_unverified(tmp_path):
    pages = {
        "https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
        "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变，不是渐进优化。"),
        "https://fixture.test/r": page("https://fixture.test/r", "完全不同的页面内容。"),
    }
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    result = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[
            {"speaker": "Alice", "speaker_role": "首席科学家", "speaker_org": "OrgA",
             "claim_quote": "这是范式转变", "source_url": "https://fixture.test/q",
             "source_type": "interview", "published_at": "2026-12-10T00:00:00Z"},
            {"speaker": "Bob", "claim_quote": "从未说过的话", "source_url": "https://fixture.test/r",
             "source_type": "social"},
        ],
    )
    rows = result["evidence"]
    by_speaker = {row["speaker"]: row for row in rows}
    assert by_speaker["Alice"]["quote_verified"] is True
    assert by_speaker["Alice"]["fetched_hash"] == "b" * 64
    assert by_speaker["Bob"]["quote_verified"] is False
    assert by_speaker["Bob"]["verify_error"] == "QUOTE_NOT_FOUND_IN_PAGE"


def test_gather_rejects_fetch_failure_without_aborting_the_batch(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": RuntimeError("down")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "x", "source_url": "https://fixture.test/q",
                 "source_type": "other"}],
    )["evidence"]
    assert rows[0]["quote_verified"] is False
    assert rows[0]["verify_error"] == "SOURCE_FETCH_FAILED"


def test_verified_evidence_only_returns_quote_verified_rows(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
                    quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                             "source_url": "https://fixture.test/q", "source_type": "interview"}])
    assert len(evidence.verified(org_id=ORG, hotspot_id=hid)) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/unit/hotspot/test_evidence_verify.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'modules.hotspot.evidence'`

- [ ] **Step 3: Write the ports and the service**

`modules/hotspot/ports.py`:

```python
"""Injected boundaries so the hotspot module never imports other modules.

The composition root (`apps/api/main.py`) supplies concrete implementations
built from `modules.content_studio` and `adapters.platform_browser`.  Keeping
them as Protocols here preserves the architecture guard's same-module rule.
"""

from __future__ import annotations

from typing import Any, Mapping, Protocol, Sequence


class FetchPort(Protocol):
    def __call__(self, url: str) -> Mapping[str, Any]: ...


class PanelModelPort(Protocol):
    def __call__(self, *, seat: Mapping[str, Any], prompt_messages: Sequence[Mapping[str, str]],
                 response_schema: Mapping[str, Any]) -> Mapping[str, Any]: ...


class DraftPort(Protocol):
    def __call__(self, *, hotspot: Mapping[str, Any], panel: Mapping[str, Any],
                 evidence: Sequence[Mapping[str, Any]], platforms: Sequence[str]) -> Mapping[str, Any]: ...
```

`modules/hotspot/evidence.py`:

```python
"""Gather real public statements as verbatim quotes and verify each one.

A model may propose a quote and a URL.  This service re-fetches the URL and
requires the quote to appear verbatim in the readable page text.  Rows that
fail are retained with `quote_verified = 0` for audit but never fed to the AI
panel or the exported draft.
"""

from __future__ import annotations

import json
import sqlite3
from threading import RLock
from typing import Any, Mapping, Sequence
from uuid import uuid4

from .candidate import FetchPort
from .domain import (
    EVIDENCE_SOURCE_TYPES,
    hash_json,
    now,
    optional_text,
    text,
    timestamp,
    uuid_text,
)
from .errors import HotspotError
from .infrastructure import initialize


def _normalize(value: str) -> str:
    return " ".join(value.split())


class ExpertEvidenceService:
    def __init__(self, database: str, *, fetcher: FetchPort) -> None:
        self._connection = sqlite3.connect(str(database), timeout=30, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys=ON")
        initialize(self._connection)
        self._lock = RLock()
        self._fetcher = fetcher

    def close(self) -> None:
        self._connection.close()

    def _prior(self, org: str, key: str, digest: str) -> dict[str, Any] | None:
        row = self._connection.execute(
            "SELECT payload_hash, response FROM hotspot_commands WHERE org_id=? AND idempotency_key=?",
            (org, key),
        ).fetchone()
        if row is None:
            return None
        if row["payload_hash"] != digest:
            raise HotspotError("IDEMPOTENCY_KEY_REUSED", "command payload differs from prior request")
        return json.loads(row["response"])

    def _save_command(self, org: str, key: str, digest: str, actor: str, trace: str,
                      response: dict[str, Any]) -> None:
        self._connection.execute(
            "INSERT INTO hotspot_commands (org_id, idempotency_key, payload_hash, actor_id, trace_id, response) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (org, key, digest, actor, trace, json.dumps(response, ensure_ascii=False, sort_keys=True)),
        )

    def _emit(self, org: str, hotspot_id: str, event_type: str, envelope: dict[str, Any]) -> None:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) FROM hotspot_events WHERE org_id=? AND hotspot_id=?",
            (org, hotspot_id),
        ).fetchone()
        sequence = int(row[0]) + 1
        self._connection.execute(
            "INSERT INTO hotspot_events (event_id, org_id, hotspot_id, event_type, sequence, envelope) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (str(uuid4()), org, hotspot_id, event_type, sequence,
             json.dumps(envelope, ensure_ascii=False, sort_keys=True)),
        )

    def gather(
        self,
        *,
        org_id: object,
        actor_id: object,
        trace_id: str,
        idempotency_key: str,
        hotspot_id: object,
        quotes: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        key = text(idempotency_key, "idempotency_key", 200)
        if not isinstance(quotes, Sequence) or isinstance(quotes, (str, bytes)) or not quotes:
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "at least one quote is required")
        if len(quotes) > 20:
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "at most 20 quotes per gather call")
        normalized = []
        for raw in quotes:
            if not isinstance(raw, Mapping):
                raise HotspotError("INVALID_HOTSPOT_COMMAND", "each quote must be an object")
            source_type = raw.get("source_type", "other")
            if source_type not in EVIDENCE_SOURCE_TYPES:
                raise HotspotError("INVALID_EVIDENCE_SOURCE_TYPE",
                                   f"source_type must be one of {sorted(EVIDENCE_SOURCE_TYPES)}")
            normalized.append({
                "speaker": text(raw.get("speaker"), "speaker", 120),
                "speaker_role": optional_text(raw.get("speaker_role"), "speaker_role", 160),
                "speaker_org": optional_text(raw.get("speaker_org"), "speaker_org", 160),
                "claim_quote": text(raw.get("claim_quote"), "claim_quote", 1200),
                "source_url": text(raw.get("source_url"), "source_url", 2048),
                "source_type": source_type,
                "published_at": timestamp(raw.get("published_at"), "published_at", optional=True),
            })
        digest = hash_json({"hotspot_id": identity, "quotes": normalized})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(org, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                row = self._connection.execute(
                    "SELECT status FROM hotspot_candidates WHERE org_id=? AND id=?",
                    (org, identity),
                ).fetchone()
                if row is None:
                    raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot is not in this organization")
                if str(row["status"]) != "verified":
                    raise HotspotError(
                        "PIPELINE_GATE_BLOCKED",
                        "expert evidence gathering requires a verified hotspot",
                    )
                stored = []
                for quote in normalized:
                    record = dict(quote)
                    record.update({
                        "id": str(uuid4()), "org_id": org, "hotspot_id": identity,
                        "quote_verified": 0, "verify_error": None,
                        "fetched_hash": None, "captured_at": now(),
                    })
                    try:
                        snapshot = self._fetcher(quote["source_url"])
                    except Exception as exc:
                        record["verify_error"] = getattr(exc, "code", None) or "SOURCE_FETCH_FAILED"
                    else:
                        body = _normalize(str(snapshot.get("excerpt") or ""))
                        if _normalize(quote["claim_quote"]) in body:
                            record["quote_verified"] = 1
                            record["fetched_hash"] = snapshot.get("content_hash")
                            record["verify_error"] = None
                        else:
                            record["verify_error"] = "QUOTE_NOT_FOUND_IN_PAGE"
                    self._connection.execute(
                        "INSERT INTO hotspot_evidence (id, org_id, hotspot_id, source_url, "
                        "quote_verified, payload, captured_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (record["id"], org, identity, record["source_url"],
                         record["quote_verified"],
                         json.dumps(record, ensure_ascii=False, sort_keys=True),
                         record["captured_at"]),
                    )
                    stored.append(record)
                self._emit(org, identity, "hotspot.evidence_gathered", {
                    "hotspot_id": identity, "at": now(),
                    "verified": sum(1 for row in stored if row["quote_verified"]),
                    "total": len(stored),
                })
                response = {"evidence": stored}
                self._save_command(org, key, digest, actor, trace_id, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def list(self, *, org_id: object, hotspot_id: object) -> list[dict[str, Any]]:
        org = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        rows = self._connection.execute(
            "SELECT payload FROM hotspot_evidence WHERE org_id=? AND hotspot_id=? ORDER BY captured_at, id",
            (org, identity),
        ).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def verified(self, *, org_id: object, hotspot_id: object) -> list[dict[str, Any]]:
        org = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        rows = self._connection.execute(
            "SELECT payload FROM hotspot_evidence WHERE org_id=? AND hotspot_id=? "
            "AND quote_verified=1 ORDER BY captured_at, id",
            (org, identity),
        ).fetchall()
        return [json.loads(row["payload"]) for row in rows]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/unit/hotspot/test_evidence_verify.py -q`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add modules/hotspot/evidence.py modules/hotspot/ports.py tests/unit/hotspot/test_evidence_verify.py
git commit -m "feat: add verbatim expert evidence gathering with fetch verification"
```

---

### Task 5: AI review panel with quorum

**Files:**
- Create: `modules/hotspot/panel.py`
- Test: `tests/unit/hotspot/test_panel_quorum.py`

- [ ] **Step 1: Write the failing test**

`tests/unit/hotspot/test_panel_quorum.py`:

```python
import sqlite3

import pytest

from modules.hotspot.candidate import HotspotCandidateService
from modules.hotspot.errors import HotspotError
from modules.hotspot.evidence import ExpertEvidenceService
from modules.hotspot.infrastructure import initialize
from modules.hotspot.panel import ExpertPanelService

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"
SEATS = [
    {"seat_id": "critic", "model": "gpt-6.2-sol", "persona": "风控挑刺"},
    {"seat_id": "architect", "model": "claude-opus-5.5", "persona": "架构审校"},
    {"seat_id": "contrarian", "model": "gemini-4-carbon", "persona": "独立反驳"},
    {"seat_id": "decider", "model": "gemini-4-neon", "persona": "唯一拍板"},
]


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages

    def __call__(self, url):
        value = self.pages.get(url)
        if isinstance(value, Exception):
            raise value
        return value


def page(url, text):
    return {"url": url, "host": "fixture.test", "title": "t", "excerpt": text,
            "content_hash": "c" * 64, "content_type": "text/html", "http_status": 200}


def wire(tmp_path, pages):
    db = str(tmp_path / "hotspot.sqlite3")
    initialize(sqlite3.connect(db))
    fetcher = FakeFetcher(pages)
    return (HotspotCandidateService(db, fetcher=fetcher),
            ExpertEvidenceService(db, fetcher=fetcher),
            db)


def verified_with_evidence(candidate, evidence):
    made = candidate.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="d",
        candidates=[{"title": "Model X 发布", "summary": "Model X 推理提升 30%",
                     "category": "new_model", "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]
    candidate.verify(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="v",
                     hotspot_id=made["id"])
    evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                    hotspot_id=made["id"],
                    quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                             "source_url": "https://fixture.test/q", "source_type": "interview"}])
    return made["id"]


PAGES = {
    "https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
    "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。"),
}


def model_returning(values):
    seen = []

    def call(*, seat, prompt_messages, response_schema):
        seen.append((seat["seat_id"], prompt_messages, response_schema))
        return values[seat["seat_id"]]
    call.seen = seen
    return call


def good_values():
    return {
        "critic": {"verdict": "warn", "dimensions": {"novelty": 70, "impact": 65,
                                                     "verifiability": 80, "timing_window": 60},
                   "rationale": "证据尚可", "dissent": "担心基准不可复现"},
        "architect": {"verdict": "pass", "dimensions": {"novelty": 75, "impact": 70,
                                                        "verifiability": 85, "timing_window": 65},
                      "rationale": "结构清晰", "dissent": ""},
        "contrarian": {"verdict": "pass", "dimensions": {"novelty": 60, "impact": 55,
                                                         "verifiability": 70, "timing_window": 50},
                       "rationale": "仍有炒作成分", "dissent": "缺少第三方复现"},
        "decider": {"verdict": "pass", "dimensions": {"novelty": 68, "impact": 63,
                                                      "verifiability": 78, "timing_window": 58},
                    "rationale": "综合建议跟进", "consensus": "值得写，但必须标注未独立复现",
                    "dissent": "基准数字需来源"},
    }


def test_panel_requires_verified_evidence(tmp_path):
    pages = dict(PAGES)
    candidate, evidence, db = wire(tmp_path, pages)
    made = candidate.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="d",
        candidates=[{"title": "No evidence", "summary": "x", "category": "other",
                     "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]
    candidate.verify(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="v",
                     hotspot_id=made["id"])
    svc = ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        svc.run(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="p",
                hotspot_id=made["id"])
    assert info.value.code == "PANEL_EVIDENCE_REQUIRED"


def test_panel_requires_all_four_seats(tmp_path):
    pages = dict(PAGES)
    candidate, evidence, db = wire(tmp_path, pages)
    hid = verified_with_evidence(candidate, evidence)
    incomplete = good_values()
    incomplete.pop("decider")
    svc = ExpertPanelService(db, model=model_returning(incomplete), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        svc.run(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="p", hotspot_id=hid)
    assert info.value.code == "PANEL_QUORUM_MISSING"


def test_panel_records_seats_and_disclosure(tmp_path):
    pages = dict(PAGES)
    candidate, evidence, db = wire(tmp_path, pages)
    hid = verified_with_evidence(candidate, evidence)
    model = model_returning(good_values())
    svc = ExpertPanelService(db, model=model, seats=SEATS)
    result = svc.run(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="p",
                     hotspot_id=hid)
    panel = result["panel"]
    assert panel["model_disclosure"] == "ai_panel_not_human_experts"
    assert {seat["seat_id"] for seat in panel["seats"]} == {"critic", "architect", "contrarian", "decider"}
    assert panel["consensus"].startswith("值得写")
    # the model must be driven by the verified evidence, not by the raw candidate
    _, messages, _ = model.seen[0]
    joined = " ".join(m["content"] for m in messages)
    assert "这是范式转变" in joined
    assert "Alice" in joined
    assert len(panel["evidence_ids"]) == 1


def test_panel_rejects_invalid_dimension_scores(tmp_path):
    pages = dict(PAGES)
    candidate, evidence, db = wire(tmp_path, pages)
    hid = verified_with_evidence(candidate, evidence)
    bad = good_values()
    bad["critic"]["dimensions"]["impact"] = 140
    svc = ExpertPanelService(db, model=model_returning(bad), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        svc.run(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="p", hotspot_id=hid)
    assert info.value.code == "INVALID_SCORE_COMPONENT"


def test_panel_run_is_idempotent(tmp_path):
    pages = dict(PAGES)
    candidate, evidence, db = wire(tmp_path, pages)
    hid = verified_with_evidence(candidate, evidence)
    svc = ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS)
    first = svc.run(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="p", hotspot_id=hid)
    again = svc.run(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="p", hotspot_id=hid)
    assert first == again
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/unit/hotspot/test_panel_quorum.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'modules.hotspot.panel'`

- [ ] **Step 3: Write the panel service**

`modules/hotspot/panel.py`:

```python
"""AI review panel over verified evidence.  Never presented as human experts.

The panel runs three reviewer seats plus one deciding seat.  Every seat must
return a verdict, four 0-100 dimension scores, and a rationale.  A missing seat
fails the whole run (`PANEL_QUORUM_MISSING`) instead of silently degrading.
"""

from __future__ import annotations

import json
import sqlite3
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from threading import RLock
from typing import Any, Mapping, Sequence
from uuid import uuid4

from .domain import (
    HOTSPOT_DIMENSIONS,
    PANEL_DISCLOSURE,
    hash_json,
    now,
    text,
    uuid_text,
)
from .errors import HotspotError
from .infrastructure import initialize
from .ports import PanelModelPort


_PANEL_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["verdict", "dimensions", "rationale", "dissent"],
    "properties": {
        "verdict": {"enum": ["pass", "warn", "reject"]},
        "dimensions": {
            "type": "object", "additionalProperties": False,
            "required": list(HOTSPOT_DIMENSIONS),
            "properties": {name: {"type": "number", "minimum": 0, "maximum": 100}
                           for name in HOTSPOT_DIMENSIONS},
        },
        "rationale": {"type": "string", "minLength": 1, "maxLength": 2000},
        "dissent": {"type": "string", "maxLength": 2000},
        "consensus": {"type": "string", "maxLength": 2000},
    },
}


def _score(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise HotspotError("INVALID_SCORE_COMPONENT", f"{name} must be a number")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise HotspotError("INVALID_SCORE_COMPONENT", f"{name} must be a number") from exc
    if not number.is_finite() or number < 0 or number > 100:
        raise HotspotError("INVALID_SCORE_COMPONENT", f"{name} must be between 0 and 100")
    return float(number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class ExpertPanelService:
    def __init__(self, database: str, *, model: PanelModelPort,
                 seats: Sequence[Mapping[str, Any]]) -> None:
        if not isinstance(seats, Sequence) or len(seats) != 4:
            raise HotspotError("PANEL_CONFIG_INVALID", "exactly four seats are required")
        if sum(1 for seat in seats if seat.get("seat_id") == "decider") != 1:
            raise HotspotError("PANEL_CONFIG_INVALID", "exactly one decider seat is required")
        self._seats = [dict(seat) for seat in seats]
        self._connection = sqlite3.connect(str(database), timeout=30, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys=ON")
        initialize(self._connection)
        self._lock = RLock()
        self._model = model

    def close(self) -> None:
        self._connection.close()

    def _prior(self, org: str, key: str, digest: str) -> dict[str, Any] | None:
        row = self._connection.execute(
            "SELECT payload_hash, response FROM hotspot_commands WHERE org_id=? AND idempotency_key=?",
            (org, key),
        ).fetchone()
        if row is None:
            return None
        if row["payload_hash"] != digest:
            raise HotspotError("IDEMPOTENCY_KEY_REUSED", "command payload differs from prior request")
        return json.loads(row["response"])

    def _save_command(self, org: str, key: str, digest: str, actor: str, trace: str,
                      response: dict[str, Any]) -> None:
        self._connection.execute(
            "INSERT INTO hotspot_commands (org_id, idempotency_key, payload_hash, actor_id, trace_id, response) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (org, key, digest, actor, trace, json.dumps(response, ensure_ascii=False, sort_keys=True)),
        )

    def _emit(self, org: str, hotspot_id: str, event_type: str, envelope: dict[str, Any]) -> None:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) FROM hotspot_events WHERE org_id=? AND hotspot_id=?",
            (org, hotspot_id),
        ).fetchone()
        sequence = int(row[0]) + 1
        self._connection.execute(
            "INSERT INTO hotspot_events (event_id, org_id, hotspot_id, event_type, sequence, envelope) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (str(uuid4()), org, hotspot_id, event_type, sequence,
             json.dumps(envelope, ensure_ascii=False, sort_keys=True)),
        )

    def _verified_evidence(self, org: str, hotspot_id: str) -> list[dict[str, Any]]:
        rows = self._connection.execute(
            "SELECT payload FROM hotspot_evidence WHERE org_id=? AND hotspot_id=? "
            "AND quote_verified=1 ORDER BY captured_at, id",
            (org, hotspot_id),
        ).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def run(self, *, org_id: object, actor_id: object, trace_id: str,
            idempotency_key: str, hotspot_id: object) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        key = text(idempotency_key, "idempotency_key", 200)
        digest = hash_json({"panel": identity})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(org, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                candidate_row = self._connection.execute(
                    "SELECT payload, status FROM hotspot_candidates WHERE org_id=? AND id=?",
                    (org, identity),
                ).fetchone()
                if candidate_row is None:
                    raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot is not in this organization")
                if str(candidate_row["status"]) not in {"verified", "promoted"}:
                    raise HotspotError("PIPELINE_GATE_BLOCKED",
                                       "panel requires a verified hotspot")
                candidate_payload = json.loads(candidate_row["payload"])
                evidence = self._verified_evidence(org, identity)
                if not evidence:
                    raise HotspotError("PANEL_EVIDENCE_REQUIRED",
                                       "panel requires at least one verified expert quote")
                evidence_ids = [row["id"] for row in evidence]
                seat_results = []
                for seat in self._seats:
                    prompt = [
                        {"role": "system", "content": (
                            "You are an internal editorial reviewer seat. You are NOT the quoted "
                            "human expert; the quotes below are the only human claims. Judge the "
                            "hotspot only from the supplied verified evidence and return the schema."
                        )},
                        {"role": "user", "content": json.dumps({
                            "seat_id": seat["seat_id"], "persona": seat.get("persona"),
                            "hotspot": {"title": candidate_payload.get("title"),
                                        "summary": candidate_payload.get("summary"),
                                        "category": candidate_payload.get("category")},
                            "verified_expert_quotes": [
                                {"speaker": row["speaker"],
                                 "speaker_role": row.get("speaker_role"),
                                 "speaker_org": row.get("speaker_org"),
                                 "quote": row["claim_quote"],
                                 "source_url": row["source_url"],
                                 "source_type": row["source_type"],
                                 "published_at": row.get("published_at")}
                                for row in evidence
                            ],
                        }, ensure_ascii=False)},
                    ]
                    raw = self._model(seat=seat, prompt_messages=prompt, response_schema=_PANEL_SCHEMA)
                    if not isinstance(raw, Mapping):
                        raise HotspotError("PANEL_QUORUM_MISSING",
                                           f"seat {seat['seat_id']} returned no judgement")
                    dimensions = raw.get("dimensions")
                    if not isinstance(dimensions, Mapping) or set(dimensions) != set(HOTSPOT_DIMENSIONS):
                        raise HotspotError("INVALID_SCORE_COMPONENT",
                                           f"seat {seat['seat_id']} dimensions are invalid")
                    seat_results.append({
                        "seat_id": seat["seat_id"], "model": seat["model"],
                        "persona": seat.get("persona"),
                        "verdict": str(raw.get("verdict")),
                        "dimensions": {name: _score(dimensions[name], name)
                                       for name in HOTSPOT_DIMENSIONS},
                        "rationale": text(raw.get("rationale"), "rationale", 2000),
                        "dissent": str(raw.get("dissent") or "")[:2000],
                        "consensus": str(raw.get("consensus") or "").strip()[:2000],
                    })
                if len(seat_results) != len(self._seats):
                    raise HotspotError("PANEL_QUORUM_MISSING", "not every seat produced a verdict")
                decider = next(seat for seat in seat_results if seat["seat_id"] == "decider")
                others = [seat for seat in seat_results if seat["seat_id"] != "decider"]
                panel_id = str(uuid4())
                stamp = now()
                consensus = decider["consensus"] or decider["rationale"]
                panel = {
                    "id": panel_id, "org_id": org, "hotspot_id": identity,
                    "evidence_ids": evidence_ids, "seats": seat_results,
                    "consensus": consensus,
                    "dissent": [{"seat_id": seat["seat_id"], "note": seat["dissent"]}
                                for seat in others if seat["dissent"].strip()],
                    "decider_verdict": decider["verdict"],
                    "model_disclosure": PANEL_DISCLOSURE,
                    "created_at": stamp,
                }
                snapshot_hash = hash_json(panel)
                self._connection.execute(
                    "INSERT INTO hotspot_panels (id, org_id, hotspot_id, snapshot_hash, payload, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (panel_id, org, identity, snapshot_hash,
                     json.dumps(panel, ensure_ascii=False, sort_keys=True), stamp),
                )
                self._emit(org, identity, "hotspot.panel_completed", {
                    "hotspot_id": identity, "panel_id": panel_id,
                    "decider_verdict": decider["verdict"], "at": stamp,
                })
                response = {"panel": panel, "snapshot_hash": snapshot_hash}
                self._save_command(org, key, digest, actor, trace_id, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def latest(self, *, org_id: object, hotspot_id: object) -> dict[str, Any] | None:
        org = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        row = self._connection.execute(
            "SELECT payload, snapshot_hash FROM hotspot_panels WHERE org_id=? AND hotspot_id=? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (org, identity),
        ).fetchone()
        if row is None:
            return None
        panel = json.loads(row["payload"])
        panel["snapshot_hash"] = row["snapshot_hash"]
        return panel
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/unit/hotspot/test_panel_quorum.py -q`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add modules/hotspot/panel.py tests/unit/hotspot/test_panel_quorum.py
git commit -m "feat: add AI review panel with enforced four-seat quorum"
```

---

### Task 6: Dual scoring — hotspot value and output quality

**Files:**
- Create: `modules/hotspot/scoring.py`
- Test: `tests/unit/hotspot/test_scoring.py`

- [ ] **Step 1: Write the failing test**

`tests/unit/hotspot/test_scoring.py`:

```python
import sqlite3

import pytest

from modules.hotspot.candidate import HotspotCandidateService
from modules.hotspot.errors import HotspotError
from modules.hotspot.infrastructure import initialize
from modules.hotspot.scoring import HotspotScoreService

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"
JUDGES = [
    {"judge_id": "j1", "model": "gpt-6.2-sol"},
    {"judge_id": "j2", "model": "claude-opus-5.5"},
    {"judge_id": "j3", "model": "gemini-4-carbon"},
]


class FakeFetcher:
    def __call__(self, url):
        return {"url": url, "host": "f", "title": "t", "excerpt": "Model X 推理提升 30%",
                "content_hash": "d" * 64, "content_type": "text/html", "http_status": 200}


def setup_db(tmp_path):
    db = str(tmp_path / "hotspot.sqlite3")
    initialize(sqlite3.connect(db))
    return db


def make_candidate(db, status="detected"):
    svc = HotspotCandidateService(db, fetcher=FakeFetcher())
    made = svc.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="d",
        candidates=[{"title": "Model X 发布", "summary": "Model X 推理提升 30%",
                     "category": "new_model", "sources": [{"url": "https://f.test/a"}]}],
    )["candidates"][0]
    if status == "verified":
        svc.verify(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="v",
                   hotspot_id=made["id"])
    return made["id"]


def judge(values):
    def call(*, judge, prompt_messages, response_schema):
        return values[judge["judge_id"]]
    return call


HOTSPOT_VALUES = {
    "j1": {"novelty": 80, "impact": 70, "verifiability": 75, "timing_window": 90},
    "j2": {"novelty": 70, "impact": 60, "verifiability": 65, "timing_window": 80},
    "j3": {"novelty": 75, "impact": 65, "verifiability": 70, "timing_window": 85},
}
OUTPUT_VALUES = {
    "j1": {"accuracy": 80, "depth": 60, "readability": 85,
           "expert_citation_density": 50, "hook_strength": 70},
    "j2": {"accuracy": 70, "depth": 50, "readability": 75,
           "expert_citation_density": 40, "hook_strength": 60},
    "j3": {"accuracy": 75, "depth": 55, "readability": 80,
           "expert_citation_density": 45, "hook_strength": 65},
}


def test_hotspot_score_uses_median_across_judges(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES)
    result = svc.score_hotspot(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="s",
                                hotspot_id=hid)
    score = result["score"]
    assert score["kind"] == "hotspot"
    assert score["aggregate"]["novelty"] == 75.0   # median of 80,70,75
    assert score["aggregate"]["impact"] == 65.0    # median of 70,60,65
    assert score["scoring_version"] == "hotspot-score-v1"
    assert len(score["raw_scores"]) == 3


def test_hotspot_score_requires_verified_candidate(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="detected")
    svc = HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        svc.score_hotspot(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="s",
                          hotspot_id=hid)
    assert info.value.code == "PIPELINE_GATE_BLOCKED"


def test_output_score_requires_deliverable_ref(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(OUTPUT_VALUES), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        svc.score_output(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="s",
                         hotspot_id=hid, deliverable_ref="", deliverable={"title": "t", "body": "b"})
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"


def test_output_score_aggregates_median_and_keeps_separate_kind(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(OUTPUT_VALUES), judges=JUDGES)
    svc.score_hotspot(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="h", hotspot_id=hid)
    result = svc.score_output(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="o",
                              hotspot_id=hid, deliverable_ref="draft-1",
                              deliverable={"title": "稿", "body": "正文", "platform": "小红书"})
    score = result["score"]
    assert score["kind"] == "output"
    assert score["deliverable_ref"] == "draft-1"
    assert score["aggregate"]["readability"] == 80.0
    assert score["scoring_version"] == "output-score-v1"
    history = svc.history(org_id=ORG, hotspot_id=hid)
    assert {row["kind"] for row in history} == {"hotspot", "output"}


def test_score_rejects_out_of_range_and_missing_dimension(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    bad = {**HOTSPOT_VALUES, "j2": {"novelty": 70, "impact": 60, "verifiability": -1, "timing_window": 80}}
    svc = HotspotScoreService(db, judge=judge(bad), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        svc.score_hotspot(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="s", hotspot_id=hid)
    assert info.value.code == "INVALID_SCORE_COMPONENT"

    missing = {**HOTSPOT_VALUES, "j3": {"novelty": 75, "impact": 65, "timing_window": 85}}
    svc2 = HotspotScoreService(db, judge=judge(missing), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        svc2.score_hotspot(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="s2", hotspot_id=hid)
    assert info.value.code == "INVALID_SCORE_COMPONENT"


def test_score_is_idempotent(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES)
    first = svc.score_hotspot(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="s", hotspot_id=hid)
    again = svc.score_hotspot(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="s", hotspot_id=hid)
    assert first == again
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/unit/hotspot/test_scoring.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'modules.hotspot.scoring'`

- [ ] **Step 3: Write the scoring service**

`modules/hotspot/scoring.py`:

```python
"""Dual scoring: hotspot value and deliverable quality.

Both scores are computed from blind multi-model judgements and aggregated by
median (robust to one judge going off the rails).  Snapshots are immutable and
hash-addressed, in the same spirit as `modules/topic/opportunity.py`.
"""

from __future__ import annotations

import json
import sqlite3
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from statistics import median
from threading import RLock
from typing import Any, Mapping, Sequence
from uuid import uuid4

from .domain import (
    HOTSPOT_DIMENSIONS,
    OUTPUT_DIMENSIONS,
    SCORING_VERSIONS,
    hash_json,
    now,
    text,
    uuid_text,
)
from .errors import HotspotError
from .infrastructure import initialize
from .ports import PanelModelPort


def _judge_schema(dimensions: Sequence[str]) -> dict[str, Any]:
    return {
        "type": "object", "additionalProperties": False,
        "required": list(dimensions),
        "properties": {name: {"type": "number", "minimum": 0, "maximum": 100}
                       for name in dimensions},
    }


def _score(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise HotspotError("INVALID_SCORE_COMPONENT", f"{name} must be a number")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise HotspotError("INVALID_SCORE_COMPONENT", f"{name} must be a number") from exc
    if not number.is_finite() or number < 0 or number > 100:
        raise HotspotError("INVALID_SCORE_COMPONENT", f"{name} must be between 0 and 100")
    return float(number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class HotspotScoreService:
    def __init__(self, database: str, *, judge: PanelModelPort,
                 judges: Sequence[Mapping[str, Any]]) -> None:
        if not isinstance(judges, Sequence) or len(judges) < 3:
            raise HotspotError("SCORING_CONFIG_INVALID", "at least three judges are required")
        if len({judge_row.get("model") for judge_row in judges}) < 2:
            raise HotspotError("SCORING_CONFIG_INVALID", "judges must span at least two models")
        self._judges = [dict(row) for row in judges]
        self._connection = sqlite3.connect(str(database), timeout=30, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys=ON")
        initialize(self._connection)
        self._lock = RLock()
        self._judge = judge

    def close(self) -> None:
        self._connection.close()

    def _prior(self, org: str, key: str, digest: str) -> dict[str, Any] | None:
        row = self._connection.execute(
            "SELECT payload_hash, response FROM hotspot_commands WHERE org_id=? AND idempotency_key=?",
            (org, key),
        ).fetchone()
        if row is None:
            return None
        if row["payload_hash"] != digest:
            raise HotspotError("IDEMPOTENCY_KEY_REUSED", "command payload differs from prior request")
        return json.loads(row["response"])

    def _save_command(self, org: str, key: str, digest: str, actor: str, trace: str,
                      response: dict[str, Any]) -> None:
        self._connection.execute(
            "INSERT INTO hotspot_commands (org_id, idempotency_key, payload_hash, actor_id, trace_id, response) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (org, key, digest, actor, trace, json.dumps(response, ensure_ascii=False, sort_keys=True)),
        )

    def _emit(self, org: str, hotspot_id: str, event_type: str, envelope: dict[str, Any]) -> None:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) FROM hotspot_events WHERE org_id=? AND hotspot_id=?",
            (org, hotspot_id),
        ).fetchone()
        sequence = int(row[0]) + 1
        self._connection.execute(
            "INSERT INTO hotspot_events (event_id, org_id, hotspot_id, event_type, sequence, envelope) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (str(uuid4()), org, hotspot_id, event_type, sequence,
             json.dumps(envelope, ensure_ascii=False, sort_keys=True)),
        )

    def _require_candidate(self, org: str, identity: str) -> dict[str, Any]:
        row = self._connection.execute(
            "SELECT payload, status FROM hotspot_candidates WHERE org_id=? AND id=?",
            (org, identity),
        ).fetchone()
        if row is None:
            raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot is not in this organization")
        payload = json.loads(row["payload"])
        payload["status"] = str(row["status"])
        return payload

    def _blind_judge(self, *, kind: str, dimensions: Sequence[str],
                     subject: Mapping[str, Any]) -> list[dict[str, Any]]:
        schema = _judge_schema(dimensions)
        raw_scores = []
        for judge_row in self._judges:
            prompt = [
                {"role": "system", "content": (
                    "You are a blind editorial judge. Score each dimension from 0 to 100 using "
                    "only the supplied material. Return exactly the requested schema."
                )},
                {"role": "user", "content": json.dumps({
                    "kind": kind, "judge_id": judge_row["judge_id"], "subject": subject,
                }, ensure_ascii=False)},
            ]
            scored = self._judge(judge=judge_row, prompt_messages=prompt, response_schema=schema)
            if not isinstance(scored, Mapping) or set(scored) != set(dimensions):
                raise HotspotError("INVALID_SCORE_COMPONENT",
                                   f"judge {judge_row['judge_id']} returned invalid dimensions")
            raw_scores.append({
                "judge_id": judge_row["judge_id"], "model": judge_row["model"],
                "per_dimension": {name: _score(scored[name], name) for name in dimensions},
            })
        return raw_scores

    def _persist(self, org: str, identity: str, *, kind: str, deliverable_ref: str | None,
                 dimensions: Sequence[str], raw_scores: list[dict[str, Any]]) -> dict[str, Any]:
        aggregate = {
            name: float(median(row["per_dimension"][name] for row in raw_scores))
            for name in dimensions
        }
        score_id = str(uuid4())
        stamp = now()
        record = {
            "id": score_id, "org_id": org, "hotspot_id": identity, "kind": kind,
            "deliverable_ref": deliverable_ref,
            "scoring_version": SCORING_VERSIONS[kind],
            "dimensions": list(dimensions), "aggregate": aggregate,
            "raw_scores": raw_scores, "created_at": stamp,
        }
        snapshot_hash = hash_json(record)
        self._connection.execute(
            "INSERT INTO hotspot_scores (id, org_id, hotspot_id, kind, deliverable_ref, "
            "scoring_version, snapshot_hash, payload, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (score_id, org, identity, kind, deliverable_ref, SCORING_VERSIONS[kind],
             snapshot_hash, json.dumps(record, ensure_ascii=False, sort_keys=True), stamp),
        )
        self._emit(org, identity, f"hotspot.score_{kind}", {
            "hotspot_id": identity, "score_id": score_id, "aggregate": aggregate, "at": stamp,
        })
        return {**record, "snapshot_hash": snapshot_hash}

    def score_hotspot(self, *, org_id: object, actor_id: object, trace_id: str,
                      idempotency_key: str, hotspot_id: object) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        key = text(idempotency_key, "idempotency_key", 200)
        digest = hash_json({"kind": "hotspot", "hotspot_id": identity})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(org, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                candidate = self._require_candidate(org, identity)
                if candidate["status"] not in {"verified", "promoted"}:
                    raise HotspotError("PIPELINE_GATE_BLOCKED",
                                       "hotspot scoring requires a verified candidate")
                subject = {
                    "title": candidate.get("title"), "summary": candidate.get("summary"),
                    "category": candidate.get("category"), "event_date": candidate.get("event_date"),
                    "sources": [
                        {"url": source.get("url"), "title": source.get("title")}
                        for source in candidate.get("sources", []) if source.get("fetch_ok")
                    ],
                }
                raw_scores = self._blind_judge(
                    kind="hotspot", dimensions=HOTSPOT_DIMENSIONS, subject=subject,
                )
                score = self._persist(org, identity, kind="hotspot", deliverable_ref=None,
                                      dimensions=HOTSPOT_DIMENSIONS, raw_scores=raw_scores)
                response = {"score": score}
                self._save_command(org, key, digest, actor, trace_id, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def score_output(self, *, org_id: object, actor_id: object, trace_id: str,
                     idempotency_key: str, hotspot_id: object, deliverable_ref: str,
                     deliverable: Mapping[str, Any]) -> dict[str, Any]:
        org = uuid_text(org_id, "org_id")
        actor = uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        key = text(idempotency_key, "idempotency_key", 200)
        reference = text(deliverable_ref, "deliverable_ref", 200)
        if not isinstance(deliverable, Mapping):
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "deliverable must be an object")
        title = text(deliverable.get("title"), "deliverable.title", 300)
        body = text(deliverable.get("body"), "deliverable.body", 20000)
        digest = hash_json({
            "kind": "output", "hotspot_id": identity, "deliverable_ref": reference,
            "deliverable": {"title": title, "body": body},
        })
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(org, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                self._require_candidate(org, identity)
                evidence_count = self._connection.execute(
                    "SELECT COUNT(*) FROM hotspot_evidence WHERE org_id=? AND hotspot_id=? "
                    "AND quote_verified=1", (org, identity),
                ).fetchone()[0]
                subject = {
                    "title": title, "body": body,
                    "platform": deliverable.get("platform"),
                    "verified_expert_quotes": int(evidence_count),
                }
                raw_scores = self._blind_judge(
                    kind="output", dimensions=OUTPUT_DIMENSIONS, subject=subject,
                )
                score = self._persist(org, identity, kind="output", deliverable_ref=reference,
                                      dimensions=OUTPUT_DIMENSIONS, raw_scores=raw_scores)
                response = {"score": score}
                self._save_command(org, key, digest, actor, trace_id, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def history(self, *, org_id: object, hotspot_id: object) -> list[dict[str, Any]]:
        org = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        rows = self._connection.execute(
            "SELECT payload, snapshot_hash FROM hotspot_scores WHERE org_id=? AND hotspot_id=? "
            "ORDER BY created_at, id",
            (org, identity),
        ).fetchall()
        result = []
        for row in rows:
            item = json.loads(row["payload"])
            item["snapshot_hash"] = row["snapshot_hash"]
            result.append(item)
        return result

    def latest(self, *, org_id: object, hotspot_id: object) -> dict[str, dict[str, Any]]:
        history = self.history(org_id=org_id, hotspot_id=hotspot_id)
        latest: dict[str, dict[str, Any]] = {}
        for item in history:
            latest[item["kind"]] = item
        return latest
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/unit/hotspot/test_scoring.py -q`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add modules/hotspot/scoring.py tests/unit/hotspot/test_scoring.py
git commit -m "feat: add median blind-judged dual scoring for hotspot and output"
```

---

### Task 7: Pipeline orchestration with hard gates

**Files:**
- Create: `modules/hotspot/pipeline.py`
- Create: `modules/hotspot/__init__.py`
- Test: `tests/unit/hotspot/test_pipeline_gates.py`

- [ ] **Step 1: Write the failing test**

`tests/unit/hotspot/test_pipeline_gates.py`:

```python
import sqlite3

import pytest

from modules.hotspot.candidate import HotspotCandidateService
from modules.hotspot.errors import HotspotError
from modules.hotspot.infrastructure import initialize
from modules.hotspot.pipeline import HotspotPipeline

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        value = self.pages.get(url, RuntimeError("not found"))
        if isinstance(value, Exception):
            raise value
        return value


def page(url, text):
    return {"url": url, "host": "f", "title": "t", "excerpt": text,
            "content_hash": "e" * 64, "content_type": "text/html", "http_status": 200}


class FakeSearch:
    def __init__(self, candidates):
        self.candidates = candidates

    def __call__(self, *, query, prompt_messages, response_schema):
        return {"candidates": self.candidates}


class FakeQuoteFinder:
    def __init__(self, quotes):
        self.quotes = quotes

    def __call__(self, *, prompt_messages, response_schema):
        return {"quotes": self.quotes}


def panel_model(values):
    def call(*, seat, prompt_messages, response_schema):
        return values[seat["seat_id"]]
    return call


def judge_model(values):
    def call(*, judge, prompt_messages, response_schema):
        return values[judge["judge_id"]]
    return call


SEATS = [
    {"seat_id": "critic", "model": "gpt-6.2-sol", "persona": "风控"},
    {"seat_id": "architect", "model": "claude-opus-5.5", "persona": "架构"},
    {"seat_id": "contrarian", "model": "gemini-4-carbon", "persona": "反驳"},
    {"seat_id": "decider", "model": "gemini-4-neon", "persona": "拍板"},
]
JUDGES = [
    {"judge_id": "j1", "model": "gpt-6.2-sol"},
    {"judge_id": "j2", "model": "claude-opus-5.5"},
    {"judge_id": "j3", "model": "gemini-4-carbon"},
]


def panel_values():
    dims = {"novelty": 70, "impact": 65, "verifiability": 80, "timing_window": 60}
    return {
        "critic": {"verdict": "pass", "dimensions": dims, "rationale": "ok", "dissent": ""},
        "architect": {"verdict": "pass", "dimensions": dims, "rationale": "ok", "dissent": ""},
        "contrarian": {"verdict": "warn", "dimensions": dims, "rationale": "hype", "dissent": "未复现"},
        "decider": {"verdict": "pass", "dimensions": dims, "rationale": "跟进",
                    "dissent": "", "consensus": "值得写，标注未复现"},
    }


def judge_values():
    return {
        "j1": {"novelty": 75, "impact": 70, "verifiability": 80, "timing_window": 65},
        "j2": {"novelty": 70, "impact": 65, "verifiability": 75, "timing_window": 60},
        "j3": {"novelty": 72, "impact": 68, "verifiability": 78, "timing_window": 62},
    }


def output_judge_values():
    dims = {"accuracy": 70, "depth": 60, "readability": 75,
            "expert_citation_density": 55, "hook_strength": 65}
    return {"j1": dims, "j2": dims, "j3": {**dims, "depth": 62}}


def deliverable_port(calls):
    def call(*, hotspot, panel, evidence, platforms):
        calls.append({"platforms": list(platforms), "evidence": len(evidence)})
        return {
            "draft_id": "draft-abc",
            "platforms": list(platforms),
            "variants": [
                {"platform": platform, "title": "标题", "body": "正文内容足够长以通过校验"}
                for platform in platforms
            ],
        }
    return call


def build(tmp_path, *, pages, candidates, quotes):
    db = str(tmp_path / "hotspot.sqlite3")
    initialize(sqlite3.connect(db))
    fetcher = FakeFetcher(pages)
    draft_calls = []
    pipeline = HotspotPipeline(
        db,
        fetcher=fetcher,
        search=FakeSearch(candidates),
        quote_finder=FakeQuoteFinder(quotes),
        panel_model=panel_model(panel_values()),
        judge_model=judge_model(judge_values()),
        draft=deliverable_port(draft_calls),
        seats=SEATS,
        judges=JUDGES,
    )
    return pipeline, draft_calls


GOOD_CANDIDATE = {
    "title": "Model X 发布", "summary": "Model X 推理提升 30%", "category": "new_model",
    "sources": [{"url": "https://f.test/a"}],
}
GOOD_QUOTE = {"speaker": "Alice", "claim_quote": "这是范式转变",
              "source_url": "https://f.test/q", "source_type": "interview"}


def test_run_aborts_before_gather_when_verify_fails(tmp_path):
    pages = {"https://f.test/a": page("https://f.test/a", "Unrelated cooking recipe."),
             "https://f.test/q": page("https://f.test/q", "首席科学家说：这是范式转变。")}
    pipeline, draft_calls = build(
        tmp_path, pages=pages, candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    result = pipeline.run(org_id=ORG, actor_id=ACTOR, trace_id="t",
                          idempotency_key="run-1", query="AI 新模型")
    assert result["status"] == "blocked"
    assert result["stage"] == "verify"
    assert result["candidate"]["status"] == "unverified_source"
    assert result["panel"] is None
    assert result["score"] is None
    assert result["draft"] is None
    assert draft_calls == []


def test_run_completes_all_stages_on_verified_candidates(tmp_path):
    pages = {"https://f.test/a": page("https://f.test/a", "Model X 推理提升 30%"),
             "https://f.test/q": page("https://f.test/q", "首席科学家说：这是范式转变。")}
    pipeline, draft_calls = build(
        tmp_path, pages=pages, candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    result = pipeline.run(org_id=ORG, actor_id=ACTOR, trace_id="t",
                          idempotency_key="run-2", query="AI 新模型")
    assert result["status"] == "complete"
    assert result["candidate"]["status"] == "verified"
    assert result["panel"]["model_disclosure"] == "ai_panel_not_human_experts"
    assert result["score"]["hotspot"]["aggregate"]["novelty"] == 72.0
    assert result["draft"]["draft_id"] == "draft-abc"
    assert draft_calls and draft_calls[0]["evidence"] == 1


def test_run_blocks_when_no_quote_survives_verification(tmp_path):
    pages = {"https://f.test/a": page("https://f.test/a", "Model X 推理提升 30%"),
             "https://f.test/q": page("https://f.test/q", "完全无关的页面。")}
    pipeline, draft_calls = build(
        tmp_path, pages=pages, candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    result = pipeline.run(org_id=ORG, actor_id=ACTOR, trace_id="t",
                          idempotency_key="run-3", query="AI 新模型")
    assert result["status"] == "blocked"
    assert result["stage"] == "gather"
    assert result["draft"] is None
    assert draft_calls == []


def test_run_fails_closed_when_search_returns_nothing(tmp_path):
    pipeline, _ = build(tmp_path, pages={}, candidates=[], quotes=[])
    with pytest.raises(HotspotError) as info:
        pipeline.run(org_id=ORG, actor_id=ACTOR, trace_id="t",
                     idempotency_key="run-4", query="AI 新模型")
    assert info.value.code == "SEARCH_RETURNED_NOTHING"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/unit/hotspot/test_pipeline_gates.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'modules.hotspot.pipeline'`

- [ ] **Step 3: Write the pipeline**

`modules/hotspot/pipeline.py`:

```python
"""Six-stage hotspot pipeline with code-level gates.

    discover -> verify --(hard gate)--> gather -> panel -> score -> draft

`verify` is the only stage allowed to decide whether a model-supplied URL is
real.  If no source verifies, the run stops and later stages never execute.
If no expert quote verifies, the run stops before panel/score/draft.
"""

from __future__ import annotations

from typing import Any, Mapping, Protocol, Sequence

from .candidate import HotspotCandidateService
from .domain import hash_json, text, uuid_text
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
                    "claim_quote": {"type": "string", "minLength": 2, "maxLength": 1200},
                    "source_url": {"type": "string"},
                    "source_type": {"enum": ["official_blog", "paper", "interview",
                                             "social", "talk", "other"]},
                    "published_at": {"type": "string"},
                },
            },
        }
    },
}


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

        # 1. discover
        searched = self._search(
            query=search_query,
            prompt_messages=[
                {"role": "system", "content": (
                    "Search the web for recent AI industry hotspots: new model releases, "
                    "agent capability breakthroughs, or concrete technical landings. Only "
                    "return links you actually found. Every candidate must include at least "
                    "one source URL; the server will re-fetch and reject invented links."
                )},
                {"role": "user", "content": search_query},
            ],
            response_schema=_SEARCH_SCHEMA,
        )
        raw_candidates = (searched or {}).get("candidates") if isinstance(searched, Mapping) else None
        if not isinstance(raw_candidates, list) or not raw_candidates:
            raise HotspotError("SEARCH_RETURNED_NOTHING",
                               "the model returned no hotspot candidates; nothing was invented")
        discovered = self.candidates.discover(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{key}:discover", candidates=raw_candidates,
        )["candidates"]
        candidate = discovered[0]

        # 2. verify (hard gate)
        verified = self.candidates.verify(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{key}:verify:{candidate['id']}", hotspot_id=candidate["id"],
        )["hotspot"]
        if verified["status"] != "verified":
            return {
                "status": "blocked", "stage": "verify", "candidate": verified,
                "panel": None, "score": None, "draft": None,
                "reason": "no model-supplied source survived re-fetch verification",
            }

        # 3. gather real quotes
        found = self._quote_finder(
            prompt_messages=[
                {"role": "system", "content": (
                    "Find verbatim public statements about this hotspot from named people "
                    "or official organizations. Return only quotes you found on a real page. "
                    "Each quote must include the exact source URL. Do not paraphrase."
                )},
                {"role": "user", "content": f"{verified['title']}\n{verified['summary']}"},
            ],
            response_schema=_QUOTE_SCHEMA,
        )
        raw_quotes = (found or {}).get("quotes") if isinstance(found, Mapping) else None
        gathered = self.evidence.gather(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{key}:gather:{candidate['id']}", hotspot_id=candidate["id"],
            quotes=raw_quotes or [],
        )["evidence"] if raw_quotes else []
        verified_quotes = [row for row in gathered if row.get("quote_verified")]
        if not verified_quotes:
            return {
                "status": "blocked", "stage": "gather", "candidate": verified,
                "evidence": gathered, "panel": None, "score": None, "draft": None,
                "reason": "no expert quote appeared verbatim on its cited page",
            }

        # 4. panel
        panel_result = self.panels.run(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{key}:panel:{candidate['id']}", hotspot_id=candidate["id"],
        )
        panel = panel_result["panel"]

        # 5. hotspot score
        score_result = self.scores.score_hotspot(
            org_id=org, actor_id=actor, trace_id=trace_id,
            idempotency_key=f"{key}:score:{candidate['id']}", hotspot_id=candidate["id"],
        )
        hotspot_score = score_result["score"]

        # 6. draft + output score
        draft = self._draft(hotspot=verified, panel=panel, evidence=verified_quotes, platforms=targets)
        if not isinstance(draft, Mapping) or not draft.get("draft_id"):
            raise HotspotError("DRAFT_PORT_FAILED", "draft port returned no draft_id")
        draft = self.candidates.save_draft(
            org_id=org, hotspot_id=candidate["id"], draft=draft,
        )
        first_variant = (draft.get("variants") or [{}])[0]
        output_score = None
        if first_variant.get("title") and first_variant.get("body"):
            output_score = self.scores.score_output(
                org_id=org, actor_id=actor, trace_id=trace_id,
                idempotency_key=f"{key}:output:{candidate['id']}",
                hotspot_id=candidate["id"], deliverable_ref=str(draft["draft_id"]),
                deliverable={"title": first_variant["title"], "body": first_variant["body"],
                             "platform": first_variant.get("platform")},
            )["score"]

        return {
            "status": "complete", "stage": "done", "candidate": verified,
            "evidence": gathered, "panel": panel,
            "score": {"hotspot": hotspot_score, "output": output_score},
            "draft": dict(draft),
            "run_hash": hash_json({"candidate": candidate["id"], "panel": panel["id"],
                                   "draft": draft.get("draft_id")}),
        }
```

`modules/hotspot/__init__.py`:

```python
"""Hotspot radar: verified discovery, expert evidence, AI panel, dual scoring."""

from .candidate import HotspotCandidateService
from .errors import HotspotError
from .evidence import ExpertEvidenceService
from .panel import ExpertPanelService
from .pipeline import HotspotPipeline
from .scoring import HotspotScoreService

__all__ = [
    "ExpertEvidenceService",
    "ExpertPanelService",
    "HotspotCandidateService",
    "HotspotError",
    "HotspotPipeline",
    "HotspotScoreService",
]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/unit/hotspot/test_pipeline_gates.py -q`
Expected: all pass

- [ ] **Step 5: Run every hotspot unit test**

Run: `python -m pytest tests/unit/hotspot -q`
Expected: all pass

- [ ] **Step 6: Run the architecture guard**

Run: `python scripts/check_architecture.py`
Expected: `architecture_errors=0`

- [ ] **Step 7: Commit**

```bash
git add modules/hotspot tests/unit/hotspot
git commit -m "feat: add six-stage hotspot pipeline with verify/gather hard gates"
```

---

### Task 8: API route installer

**Files:**
- Create: `apps/api/hotspot_routes.py`
- Modify: `apps/api/main.py` (call the installer; build ports)
- Modify: `modules/iam/domain/console_permissions.py` (explicit hotspot branches)
- Test: `tests/integration/test_hotspot_routes.py`

- [ ] **Step 1: Write the failing test**

`tests/integration/test_hotspot_routes.py`:

```python
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from apps.api.main import create_app
from modules.hotspot.pipeline import HotspotPipeline


def build_pipeline(tmp_path):
    class Fetcher:
        def __call__(self, url):
            text = ("Model X 推理提升 30%" if url.endswith("/a")
                    else "首席科学家说：这是范式转变。")
            return {"url": url, "host": "f", "title": "t", "excerpt": text,
                    "content_hash": "f" * 64, "content_type": "text/html", "http_status": 200}

    def search(**kwargs):
        return {"candidates": [{"title": "Model X 发布", "summary": "Model X 推理提升 30%",
                                "category": "new_model", "sources": [{"url": "https://f.test/a"}]}]}

    def quotes(**kwargs):
        return {"quotes": [{"speaker": "Alice", "claim_quote": "这是范式转变",
                            "source_url": "https://f.test/q", "source_type": "interview"}]}

    dims = {"novelty": 70, "impact": 65, "verifiability": 80, "timing_window": 60}

    def panel(**kwargs):
        return {"verdict": "pass", "dimensions": dims, "rationale": "ok", "dissent": ""}

    judge_dims = {"novelty": 72, "impact": 66, "verifiability": 78, "timing_window": 62}

    def judge(**kwargs):
        return judge_dims

    def draft(**kwargs):
        return {"draft_id": "draft-x1", "platforms": kwargs["platforms"],
                "variants": [{"platform": p, "title": "标题", "body": "足够长的正文内容"}
                             for p in kwargs["platforms"]]}

    return HotspotPipeline(
        str(tmp_path / "hotspot.sqlite3"), fetcher=Fetcher(), search=search,
        quote_finder=quotes, panel_model=panel, judge_model=judge, draft=draft,
        seats=[
            {"seat_id": "critic", "model": "m1", "persona": "a"},
            {"seat_id": "architect", "model": "m2", "persona": "b"},
            {"seat_id": "contrarian", "model": "m3", "persona": "c"},
            {"seat_id": "decider", "model": "m4", "persona": "d"},
        ],
        judges=[{"judge_id": "j1", "model": "m1"},
                {"judge_id": "j2", "model": "m2"},
                {"judge_id": "j3", "model": "m3"}],
    )


ORG = "00000000-0000-4000-8000-0000000000a1"
ACTOR = "00000000-0000-4000-8000-0000000000a2"


LAUNCH_CALLS = []


def fake_launch(platform, account_key, content):
    LAUNCH_CALLS.append({"platform": platform, "account_key": account_key, "content": content})
    return {"job_id": "job-1", "platform": platform, "account_key": account_key,
            "status": "browser_starting", "auto_publish": False,
            "title": content["title"]}


@pytest.fixture
def client(tmp_path, monkeypatch):
    LAUNCH_CALLS.clear()
    monkeypatch.setenv("WORKFLOW_MODE", "development")
    monkeypatch.setattr("apps.api.main.PROJECT_ROOT", tmp_path)
    app = create_app(hotspot_pipeline=build_pipeline(tmp_path), hotspot_launch=fake_launch)
    value = TestClient(app)
    value.headers.update({"X-Org-Id": ORG, "X-Actor-Id": ACTOR})
    yield value, tmp_path
    value.close()
    app.state.hotspot_pipeline.close()


def test_run_then_read_back(client):
    value, _ = client
    run = value.post("/internal/hotspots:run",
                     json={"query": "AI 新模型", "platforms": ["小红书"]},
                     headers={"Idempotency-Key": str(uuid4()), "X-Org-Id": ORG,
                              "X-Actor-Id": ACTOR})
    assert run.status_code == 200, run.text
    data = run.json()["data"]
    assert data["status"] == "complete"
    hotspot_id = data["candidate"]["id"]

    listing = value.get("/internal/hotspots")
    assert listing.status_code == 200
    assert listing.json()["data"]["items"][0]["id"] == hotspot_id

    detail = value.get(f"/internal/hotspots/{hotspot_id}")
    assert detail.status_code == 200
    body = detail.json()["data"]
    assert body["panel"]["model_disclosure"] == "ai_panel_not_human_experts"
    assert body["score"]["hotspot"]["kind"] == "hotspot"
    assert {row["speaker"] for row in body["evidence"]} == {"Alice"}


def test_publish_prepares_draft_without_clicking(client):
    value, tmp_path = client
    run = value.post("/internal/hotspots:run",
                     json={"query": "AI 新模型", "platforms": ["小红书"]},
                     headers={"Idempotency-Key": str(uuid4()), "X-Org-Id": ORG,
                              "X-Actor-Id": ACTOR})
    hotspot_id = run.json()["data"]["candidate"]["id"]
    response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                          json={"platform": "小红书", "account_key": "default"},
                          headers={"Idempotency-Key": str(uuid4()), "X-Org-Id": ORG,
                                   "X-Actor-Id": ACTOR})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["job_id"] == "job-1"
    assert data["auto_publish"] is False
    assert data["title"] == "标题"
    assert LAUNCH_CALLS[0]["platform"] == "小红书"
    assert LAUNCH_CALLS[0]["account_key"] == "default"


def test_publish_rejects_platform_without_variant(client):
    value, _ = client
    run = value.post("/internal/hotspots:run",
                     json={"query": "AI 新模型", "platforms": ["小红书"]},
                     headers={"Idempotency-Key": str(uuid4()), "X-Org-Id": ORG,
                              "X-Actor-Id": ACTOR})
    hotspot_id = run.json()["data"]["candidate"]["id"]
    response = value.post(f"/internal/hotspots/{hotspot_id}:publish",
                          json={"platform": "抖音", "account_key": "default"},
                          headers={"Idempotency-Key": str(uuid4()), "X-Org-Id": ORG,
                                   "X-Actor-Id": ACTOR})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "DRAFT_PLATFORM_MISSING"


def test_run_requires_idempotency_key(client):
    value, _ = client
    response = value.post("/internal/hotspots:run", json={"query": "AI 新模型"})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] in {"INVALID_IDEMPOTENCY_KEY", "IDEMPOTENCY_KEY_REQUIRED"}


def test_unknown_hotspot_is_404(client):
    value, _ = client
    response = value.get(f"/internal/hotspots/{uuid4()}")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "HOTSPOT_NOT_FOUND"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/integration/test_hotspot_routes.py -q`
Expected: FAIL with `TypeError: create_app() got an unexpected keyword argument 'hotspot_pipeline'`

- [ ] **Step 3: Write the route installer**

`apps/api/hotspot_routes.py`:

```python
"""HTTP boundary for the hotspot desk.

This module holds no SQL and no business rules; it maps HTTP to the domain
service and converts `HotspotError` into a stable JSON error body.  The
composition root injects the pipeline so the module graph stays acyclic.
"""

from __future__ import annotations

from typing import Any

from fastapi import Header, HTTPException, Request
from fastapi.responses import FileResponse

from modules.hotspot import HotspotError


_PAGE_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; "
                               "frame-ancestors 'none'; form-action 'self'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
}


def _error(exc: HotspotError) -> HTTPException:
    status = 404 if exc.code == "HOTSPOT_NOT_FOUND" else 409 if exc.code in {
        "IDEMPOTENCY_KEY_REUSED", "INVALID_STATUS_TRANSITION", "PIPELINE_GATE_BLOCKED",
    } else 400
    return HTTPException(status_code=status, detail={"code": exc.code, "message": str(exc)})


def install_hotspot_routes(app, *, pipeline, launch, desk_dir, tenant_context, header_uuid,
                           require_idempotency_key, success_response) -> None:
    """Register hotspot routes and the static desk page.

    `tenant_context`, `header_uuid`, `require_idempotency_key`, and
    `success_response` are the composition root's local helpers, passed in so
    this module does not import from `apps.api.main`.  `launch` is
    `launch(platform, account_key, content) -> dict` and must always run with
    `auto_publish=False`; the desk never clicks Publish for the operator.
    """

    def context() -> tuple[str, str, Any]:
        current = tenant_context()
        if current is None:
            raise HTTPException(status_code=400, detail={"code": "TENANT_CONTEXT_REQUIRED"})
        return (header_uuid(current.org_id, "X-Org-Id"),
                header_uuid(current.actor_id, "X-Actor-Id"), current)

    def call(fn):
        try:
            return success_response(fn())
        except HotspotError as exc:
            raise _error(exc) from exc

    @app.get("/hotspot-desk/", include_in_schema=False)
    def desk_page():
        return FileResponse(desk_dir / "index.html", media_type="text/html",
                            headers=_PAGE_HEADERS)

    @app.get("/hotspot-desk/app.js", include_in_schema=False)
    def desk_script():
        return FileResponse(desk_dir / "app.js", media_type="text/javascript",
                            headers=_PAGE_HEADERS)

    @app.get("/hotspot-desk/styles.css", include_in_schema=False)
    def desk_styles():
        return FileResponse(desk_dir / "styles.css", media_type="text/css",
                            headers=_PAGE_HEADERS)

    @app.get("/internal/hotspots", include_in_schema=False)
    def list_hotspots(status: str | None = None, category: str | None = None,
                      limit: int = 50, offset: int = 0):
        org_id, _, _ = context()
        return call(lambda: pipeline.candidates.list(
            org_id=org_id, status=status, category=category, limit=limit, offset=offset))

    @app.get("/internal/hotspots/{hotspot_id}", include_in_schema=False)
    def get_hotspot(hotspot_id: str):
        org_id, _, _ = context()

        def read() -> dict[str, Any]:
            candidate = pipeline.candidates.get(org_id=org_id, hotspot_id=hotspot_id)
            return {
                "hotspot": candidate,
                "evidence": pipeline.evidence.list(org_id=org_id, hotspot_id=hotspot_id),
                "panel": pipeline.panels.latest(org_id=org_id, hotspot_id=hotspot_id),
                "score": pipeline.scores.latest(org_id=org_id, hotspot_id=hotspot_id),
                "draft": pipeline.candidates.latest_draft(org_id=org_id, hotspot_id=hotspot_id),
            }

        return call(read)

    @app.post("/internal/hotspots:run", include_in_schema=False)
    def run_pipeline(command: dict[str, Any], request: Request,
                     idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        org_id, actor_id, current = context()
        try:
            key = require_idempotency_key(idempotency_key)
        except ValueError as exc:
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_IDEMPOTENCY_KEY", "message": str(exc)}) from exc
        query = command.get("query")
        platforms = command.get("platforms")
        if not isinstance(query, str) or not query.strip():
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_HOTSPOT_COMMAND", "message": "query is required"})
        if platforms is not None and (not isinstance(platforms, list)
                                      or any(not isinstance(item, str) for item in platforms)):
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_HOTSPOT_COMMAND",
                                        "message": "platforms must be a list of strings"})
        return call(lambda: pipeline.run(
            org_id=org_id, actor_id=actor_id, trace_id=current.trace_id,
            idempotency_key=key, query=query, platforms=platforms,
        ))

    @app.post("/internal/hotspots/{hotspot_id}:publish", include_in_schema=False)
    def prepare_publish(hotspot_id: str, command: dict[str, Any],
                        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        org_id, _, _ = context()
        try:
            require_idempotency_key(idempotency_key)
        except ValueError as exc:
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_IDEMPOTENCY_KEY", "message": str(exc)}) from exc
        platform = command.get("platform")
        account_key = command.get("account_key")
        if platform not in {"小红书", "抖音"}:
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_HOTSPOT_COMMAND",
                "message": "platform must be 小红书 or 抖音",
            })
        if not isinstance(account_key, str) or not account_key.strip():
            raise HTTPException(status_code=400, detail={
                "code": "INVALID_HOTSPOT_COMMAND", "message": "account_key is required",
            })

        def start() -> dict[str, Any]:
            draft = pipeline.candidates.latest_draft(org_id=org_id, hotspot_id=hotspot_id)
            if not draft:
                raise HotspotError("DRAFT_REQUIRED",
                                   "run the pipeline before preparing a publish")
            variants = draft.get("variants") or []
            variant = next((row for row in variants if row.get("platform") == platform), None)
            if variant is None:
                raise HotspotError("DRAFT_PLATFORM_MISSING",
                                   f"the draft has no {platform} variant")
            return launch(platform, account_key.strip(), {
                "content_id": draft["draft_id"],
                "title": variant.get("title") or "",
                "body": variant.get("body") or "",
                "hashtags": variant.get("hashtags") or [],
                "media_assets": variant.get("media_assets") or [],
            })

        return call(start)

    @app.post("/internal/hotspots/{hotspot_id}:reject", include_in_schema=False)
    def reject_hotspot(hotspot_id: str, command: dict[str, Any],
                       idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        org_id, actor_id, current = context()
        try:
            key = require_idempotency_key(idempotency_key)
        except ValueError as exc:
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_IDEMPOTENCY_KEY", "message": str(exc)}) from exc
        reason = command.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise HTTPException(status_code=400,
                                detail={"code": "INVALID_HOTSPOT_COMMAND", "message": "reason is required"})
        return call(lambda: pipeline.candidates.reject(
            org_id=org_id, actor_id=actor_id, trace_id=current.trace_id,
            idempotency_key=key, hotspot_id=hotspot_id, reason=reason,
        ))
```

- [ ] **Step 4: Wire it into the composition root**

In `apps/api/main.py`:

1. Add `Callable` to the existing typing import on line 21 (`from typing import Any, Callable, Mapping`), then add these imports next to the other `apps.api` imports:

```python
from apps.api.hotspot_routes import install_hotspot_routes
from modules.hotspot import HotspotPipeline
from modules.model_gateway.console_provider import generate_structured, model_config
from packages.source_fetch.public_fetch import fetch_public_snapshot
```

2. Add parameters to `create_app` (after `editorial_series_service`):

```python
    hotspot_pipeline: HotspotPipeline | None = None,
    hotspot_launch: Callable[..., dict[str, Any]] | None = None,
```

`hotspot_launch` exists so tests can inject a fake browser launcher; the default below opens a real headed browser and must never run inside a test.

3. After `app.state.topic_pool_service = topic_pool_service`, build the default ports and store the pipeline:

```python
    if hotspot_pipeline is None:
        _hotspot_db = (CONSOLE_STATE_PATH.with_name('hotspot-desk.sqlite3')
                       if runtime_config['authentication_required'] else ':memory:')
        if _hotspot_db != ':memory:':
            Path(_hotspot_db).parent.mkdir(parents=True, exist_ok=True)

        def _hotspot_search(*, query, prompt_messages, response_schema):
            return generate_structured(messages=list(prompt_messages),
                                       schema=dict(response_schema), purpose='hotspot_search')

        def _hotspot_quotes(*, prompt_messages, response_schema):
            return generate_structured(messages=list(prompt_messages),
                                        schema=dict(response_schema), purpose='hotspot_quotes')

        def _hotspot_panel(*, seat, prompt_messages, response_schema):
            return generate_structured(messages=list(prompt_messages),
                                        schema=dict(response_schema), purpose='hotspot_panel')

        def _hotspot_judge(*, judge, prompt_messages, response_schema):
            return generate_structured(messages=list(prompt_messages),
                                        schema=dict(response_schema), purpose='hotspot_score')

        def _hotspot_draft(*, hotspot, panel, evidence, platforms):
            from modules.content_studio.service import build_content_studio
            quotes_block = "\n".join(
                f"{row['speaker']}（{row.get('speaker_role') or row.get('speaker_org') or '专家'}）："
                f"{row['claim_quote']}（{row['source_url']}）"
                for row in evidence
            )
            command = {
                'topic': hotspot['title'],
                'audience': 'AI 工程师与产品团队',
                'language': 'zh-CN',
                'platforms': list(platforms),
                'source_text': f"{hotspot['summary']}\n\n专家观点：\n{quotes_block}",
                'rights_basis': 'public_reference',
                'source_url': (hotspot['sources'][0]['url'] if hotspot.get('sources') else None),
                'editorial_angle': f"编辑部圆桌结论：{panel['consensus']}",
            }
            return build_content_studio(command)

        hotspot_pipeline = HotspotPipeline(
            _hotspot_db,
            fetcher=fetch_public_snapshot,
            search=_hotspot_search,
            quote_finder=_hotspot_quotes,
            panel_model=_hotspot_panel,
            judge_model=_hotspot_judge,
            draft=_hotspot_draft,
            seats=(
                {'seat_id': 'critic', 'model': 'gpt-6.2-sol', 'persona': '风控挑刺'},
                {'seat_id': 'architect', 'model': 'claude-opus-5.5', 'persona': '架构审校'},
                {'seat_id': 'contrarian', 'model': 'gemini-4-carbon', 'persona': '独立反驳'},
                {'seat_id': 'decider', 'model': 'gemini-4-neon', 'persona': '唯一拍板'},
            ),
            judges=(
                {'judge_id': 'j1', 'model': 'gpt-6.2-sol'},
                {'judge_id': 'j2', 'model': 'claude-opus-5.5'},
                {'judge_id': 'j3', 'model': 'gemini-4-carbon'},
            ),
        )
    app.state.hotspot_pipeline = hotspot_pipeline
```

**Model-ID note:** `generate_structured` ignores `seat["model"]` and always uses the configured `MODEL_ID`; the seat/judge `model` values are recorded in the panel and score payloads as declared intent only. If a later task adds real per-seat routing, change `_hotspot_panel`/`_hotspot_judge` to honor `seat["model"]`; do not silently claim different models were called.

4. Install the routes after `require_idempotency_key` and `header_uuid` are defined (they are defined late in the function, so place the installer call near the end, right before `return app`):

```python
    def _default_hotspot_launch(platform: str, account_key: str, content: dict[str, Any]) -> dict[str, Any]:
        # Never auto-publish: the operator finishes on the official page.
        if platform == '小红书':
            return launch_operator_session(
                account_key, target='publish', content=content,
                auto_publish=False, root=PROJECT_ROOT,
            )
        return launch_platform_session(
            platform, account_key, target='publish', content=content,
            auto_publish=False, root=PROJECT_ROOT,
            resolve_registered_video=lambda path, video: media_workspace().resolve_registered_video(path, video),
        )

    install_hotspot_routes(
        app, pipeline=app.state.hotspot_pipeline,
        launch=hotspot_launch or _default_hotspot_launch,
        desk_dir=PROJECT_ROOT / 'apps' / 'hotspot-desk' / 'dist',
        tenant_context=get_tenant_context, header_uuid=header_uuid,
        require_idempotency_key=require_idempotency_key,
        success_response=success_response,
    )
```

5. In the lifespan shutdown block, close the pipeline if this app owns it:

```python
            if owns_hotspot_pipeline and getattr(app.state, 'hotspot_pipeline', None) is not None:
                app.state.hotspot_pipeline.close()
```

Set `owns_hotspot_pipeline = hotspot_pipeline is None` before the `if hotspot_pipeline is None:` block, at the same place as the other `owns_*` flags.

- [ ] **Step 5: Open the new routes in the permission table**

In `modules/iam/domain/console_permissions.py::require_route`, add a branch before the closing `else`:

```python
    elif (path == '/internal/hotspots:run'
          or re.fullmatch(r'/internal/hotspots/[^/]+:reject', path)):
        permission = 'publish:execute'
    elif re.fullmatch(r'/internal/hotspots/[^/]+:publish', path):
        permission = 'publish:execute'
```

Read the file first and confirm `publish:execute` is granted to the editor role in `modules/iam/domain/models.py::PERMISSIONS`; if it is not, use `resource:write` instead so editors can run the desk without a separate grant.

- [ ] **Step 6: Run the tests**

Run: `python -m pytest tests/integration/test_hotspot_routes.py -q`
Expected: all pass (the static desk files are not hit by these tests; Task 9 creates them).

- [ ] **Step 7: Run the guards**

Run: `python scripts/check_architecture.py`
Run: `python scripts/check_openapi_compatibility.py --strict`
Expected: `architecture_errors=0` and `errors=0` (the new routes use `include_in_schema=False`, matching every other `/internal/` route).

- [ ] **Step 8: Commit**

```bash
git add apps/api/hotspot_routes.py apps/api/main.py modules/iam/domain/console_permissions.py tests/integration/test_hotspot_routes.py
git commit -m "feat: expose hotspot pipeline over /internal/hotspots routes"
```

---

### Task 9: Hotspot desk page

**Files:**
- Create: `apps/hotspot-desk/package.json`
- Create: `apps/hotspot-desk/scripts/build.mjs`
- Create: `apps/hotspot-desk/src/index.html`
- Create: `apps/hotspot-desk/src/app.js`
- Create: `apps/hotspot-desk/src/styles.css`

The desk is served by `install_hotspot_routes` from `apps/hotspot-desk/dist/`. Build steps mirror `apps/web-console/scripts/build.mjs`.

- [ ] **Step 1: Write the build script and package metadata**

`apps/hotspot-desk/package.json`:

```json
{
  "name": "hotspot-desk",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "build": "node scripts/build.mjs"
  }
}
```

`apps/hotspot-desk/scripts/build.mjs`:

```javascript
import { cp, mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const outIndex = process.argv.indexOf("--out-dir");
const output = resolve(root, outIndex >= 0 ? process.argv[outIndex + 1] : "dist");
const source = resolve(root, "src");
await mkdir(output, { recursive: true });
for (const file of ["index.html", "app.js", "styles.css"]) {
  await cp(resolve(source, file), resolve(output, file));
}
const pkg = JSON.parse(await readFile(resolve(root, "package.json"), "utf8"));
await writeFile(resolve(output, "manifest.json"), JSON.stringify({
  entry: "hotspot-desk",
  version: pkg.version,
  source: "apps/hotspot-desk/src",
  business_runtime: false,
}, null, 2) + "\n", "utf8");
console.log(`built hotspot-desk to ${output}`);
```

- [ ] **Step 2: Write the page shell**

`apps/hotspot-desk/src/index.html`:

```html
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>热点雷达 · Hotspot Desk</title>
  <link rel="icon" type="image/svg+xml"
        href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='13' fill='none' stroke='%232563eb' stroke-width='2.5'/%3E%3Ccircle cx='16' cy='16' r='6' fill='%232563eb'/%3E%3C/svg%3E" />
  <link rel="stylesheet" href="/hotspot-desk/styles.css" />
</head>
<body>
  <header class="topbar">
    <h1>热点雷达</h1>
    <div class="topbar-actions">
      <span id="api-state" class="pill">检测中…</span>
      <button id="run-btn" type="button">扫描热点</button>
      <button id="refresh-btn" type="button" class="ghost">刷新列表</button>
    </div>
  </header>

  <main class="layout">
    <section class="list-pane" aria-label="热点列表">
      <div class="list-filters">
        <select id="filter-status">
          <option value="">全部状态</option>
          <option value="detected">待核验</option>
          <option value="verified">已核验</option>
          <option value="unverified_source">来源未过</option>
          <option value="rejected">已拒绝</option>
          <option value="promoted">已采用</option>
        </select>
        <select id="filter-category">
          <option value="">全部类别</option>
          <option value="new_model">新模型</option>
          <option value="agent_capability">Agent 能力</option>
          <option value="landing">技术落地</option>
          <option value="other">其他</option>
        </select>
      </div>
      <ul id="hotspot-list" class="hotspot-list"></ul>
    </section>

    <section class="detail-pane" aria-label="详情" id="detail">
      <p class="empty">选择左侧一条热点查看详情</p>
    </section>

    <aside class="action-pane" aria-label="操作面板" id="actions">
      <p class="empty">暂无操作</p>
    </aside>
  </main>

  <dialog id="run-dialog">
    <form method="dialog">
      <h2>扫描热点</h2>
      <label>检索主题
        <input id="run-query" type="text" value="近期 AI 新模型发布、Agent 能力突破、技术落地案例" required />
      </label>
      <fieldset>
        <legend>发布平台</legend>
        <label><input type="checkbox" value="小红书" checked /> 小红书</label>
        <label><input type="checkbox" value="抖音" checked /> 抖音</label>
      </fieldset>
      <menu>
        <button value="cancel" class="ghost">取消</button>
        <button id="run-confirm" value="default">开始扫描</button>
      </menu>
    </form>
  </dialog>

  <script src="/hotspot-desk/app.js"></script>
</body>
</html>
```

- [ ] **Step 3: Write the styles**

`apps/hotspot-desk/src/styles.css`:

```css
:root {
  --bg: #f7f8fa;
  --panel: #ffffff;
  --border: #e3e5e8;
  --text: #1c1d21;
  --muted: #6b6f76;
  --accent: #2563eb;
  --ok: #157f3d;
  --warn: #b45309;
  --bad: #b42318;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font: 14px/1.5 "Segoe UI", "Microsoft YaHei", system-ui, sans-serif;
  color: var(--text);
  background: var(--bg);
}
.topbar {
  display: flex; align-items: center; justify-content: space-between;
  padding: 12px 20px; background: var(--panel); border-bottom: 1px solid var(--border);
}
.topbar h1 { margin: 0; font-size: 18px; }
.topbar-actions { display: flex; align-items: center; gap: 10px; }
button {
  font: inherit; padding: 7px 14px; border-radius: 6px; border: 1px solid var(--accent);
  background: var(--accent); color: #fff; cursor: pointer;
}
button.ghost { background: transparent; color: var(--accent); }
button:disabled { opacity: .5; cursor: not-allowed; }
.pill {
  padding: 3px 10px; border-radius: 999px; background: #eef0f3; color: var(--muted);
  font-size: 12px;
}
.pill.ok { background: #e6f4ea; color: var(--ok); }
.pill.bad { background: #fdecea; color: var(--bad); }
.layout {
  display: grid; grid-template-columns: 300px minmax(0, 1fr) 300px;
  gap: 14px; padding: 14px 20px; align-items: start;
}
@media (max-width: 1080px) {
  .layout { grid-template-columns: 1fr; }
}
.list-pane, .detail-pane, .action-pane {
  background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
  padding: 12px; min-height: 200px;
}
.list-filters { display: flex; gap: 8px; margin-bottom: 10px; }
select, input[type="text"] {
  font: inherit; padding: 6px 8px; border: 1px solid var(--border); border-radius: 6px;
  width: 100%;
}
.hotspot-list { list-style: none; margin: 0; padding: 0; }
.hotspot-list li {
  padding: 10px; border: 1px solid var(--border); border-radius: 6px; margin-bottom: 8px;
  cursor: pointer;
}
.hotspot-list li.active { border-color: var(--accent); box-shadow: 0 0 0 2px #dbe4ff; }
.hotspot-list .title { font-weight: 600; margin-bottom: 4px; }
.hotspot-list .meta { color: var(--muted); font-size: 12px; }
.badges { display: flex; gap: 6px; margin-top: 6px; flex-wrap: wrap; }
.badge {
  font-size: 12px; padding: 1px 8px; border-radius: 999px;
  background: #eef0f3; color: var(--muted);
}
.badge.hotspot { background: #e8efff; color: #1d4ed8; }
.badge.output { background: #ecfdf3; color: var(--ok); }
.badge.status-rejected, .badge.status-unverified_source { background: #fdecea; color: var(--bad); }
.badge.status-verified, .badge.status-promoted { background: #e6f4ea; color: var(--ok); }
.section { margin-bottom: 18px; }
.section h3 { margin: 0 0 8px; font-size: 14px; }
.quote {
  border-left: 3px solid var(--accent); padding: 6px 10px; margin-bottom: 10px;
  background: #fbfcfe;
}
.quote .who { font-size: 12px; color: var(--muted); }
.quote .src a { color: var(--accent); font-size: 12px; }
.seat {
  border: 1px solid var(--border); border-radius: 6px; padding: 8px;
  margin-bottom: 8px; font-size: 13px;
}
.seat .verdict { font-weight: 600; }
.score-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.score-card { border: 1px solid var(--border); border-radius: 6px; padding: 8px; }
.score-card .kind { font-size: 12px; color: var(--muted); }
.score-card .total { font-size: 22px; font-weight: 700; }
.empty { color: var(--muted); font-size: 13px; }
.error { color: var(--bad); font-size: 13px; white-space: pre-wrap; }
dialog {
  border: none; border-radius: 10px; padding: 20px; width: min(440px, 92vw);
  box-shadow: 0 12px 40px rgba(0,0,0,.18);
}
dialog::backdrop { background: rgba(0,0,0,.35); }
dialog h2 { margin: 0 0 12px; font-size: 16px; }
dialog label { display: block; margin-bottom: 10px; }
dialog fieldset { border: 1px solid var(--border); border-radius: 6px; margin: 0 0 12px; }
dialog menu { display: flex; justify-content: flex-end; gap: 8px; margin: 0; padding: 0; }
.publish-row { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; }
.job-state { font-size: 12px; color: var(--muted); }
```

- [ ] **Step 4: Write the client script**

`apps/hotspot-desk/src/app.js`:

```javascript
const state = { items: [], selected: null, detail: null, csrf: null, authRequired: false };

const $ = (selector) => document.querySelector(selector);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  for (const child of children) {
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
};

function setApiState(text, kind) {
  const pill = $("#api-state");
  pill.textContent = text;
  pill.className = `pill${kind ? " " + kind : ""}`;
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body) headers["Content-Type"] = "application/json";
  if (options.method && options.method !== "GET" && state.csrf) headers["X-CSRF-Token"] = state.csrf;
  const response = await fetch(path, { credentials: "same-origin", ...options, headers });
  if (response.status === 401) {
    setApiState("需要登录", "bad");
    throw new Error("请先在控制台登录后再使用热点雷达");
  }
  let payload = null;
  try { payload = await response.json(); } catch { payload = null; }
  if (!response.ok) {
    const detail = payload && payload.detail;
    const message = detail && (detail.message || detail.code) || `HTTP ${response.status}`;
    throw new Error(message);
  }
  return payload ? payload.data : null;
}

async function loadSession() {
  const data = await request("/internal/auth/session");
  state.authRequired = Boolean(data.authentication_required);
  state.csrf = data.csrf_token || null;
  if (state.authRequired && !data.authenticated) {
    throw new Error("请先在控制台登录后再使用热点雷达");
  }
}

async function loadList() {
  const params = new URLSearchParams({ limit: "100" });
  const status = $("#filter-status").value;
  const category = $("#filter-category").value;
  if (status) params.set("status", status);
  if (category) params.set("category", category);
  const data = await request(`/internal/hotspots?${params}`);
  state.items = data.items || [];
  renderList();
}

function scoreBadges(item) {
  const score = item.score || {};
  const wrap = el("div", { className: "badges" });
  wrap.append(el("span", { className: `badge status-${item.status}` }, statusLabel(item.status)));
  if (score.hotspot) {
    wrap.append(el("span", { className: "badge hotspot" },
      `热点 ${Math.round(average(score.hotspot.aggregate))}`));
  }
  if (score.output) {
    wrap.append(el("span", { className: "badge output" },
      `产出 ${Math.round(average(score.output.aggregate))}`));
  }
  return wrap;
}

function average(aggregate) {
  const values = Object.values(aggregate || {});
  return values.length ? values.reduce((a, b) => a + b, 0) / values.length : 0;
}

function statusLabel(status) {
  return ({
    detected: "待核验", verified: "已核验", unverified_source: "来源未过",
    rejected: "已拒绝", promoted: "已采用",
  })[status] || status;
}

function renderList() {
  const list = $("#hotspot-list");
  list.replaceChildren();
  if (!state.items.length) {
    list.append(el("li", {}, el("span", { className: "empty" }, "还没有热点，点右上角「扫描热点」")));
    return;
  }
  for (const item of state.items) {
    const node = el("li", {},
      el("div", { className: "title" }, item.title),
      el("div", { className: "meta" }, `${item.category} · ${item.detected_at.slice(0, 10)}`),
      scoreBadges(item),
    );
    if (state.selected === item.id) node.classList.add("active");
    node.addEventListener("click", () => selectHotspot(item.id));
    list.append(node);
  }
}

async function selectHotspot(id) {
  state.selected = id;
  renderList();
  try {
    state.detail = await request(`/internal/hotspots/${encodeURIComponent(id)}`);
  } catch (error) {
    state.detail = null;
    $("#detail").replaceChildren(el("p", { className: "error" }, error.message));
    return;
  }
  renderDetail();
  renderActions();
}

function renderDetail() {
  const pane = $("#detail");
  const data = state.detail;
  pane.replaceChildren();
  if (!data) return;
  const hotspot = data.hotspot;

  pane.append(el("div", { className: "section" },
    el("h2", {}, hotspot.title),
    el("p", {}, hotspot.summary),
    scoreBadges(hotspot.status ? { ...hotspot, score: data.score } : hotspot),
  ));

  const sources = el("div", { className: "section" }, el("h3", {}, "来源（服务器回抓核验）"));
  for (const source of hotspot.sources || []) {
    sources.append(el("div", { className: "quote" },
      el("div", { className: "src" },
        el("a", { href: source.url, target: "_blank", rel: "noreferrer" }, source.url)),
      el("div", { className: "who" },
        source.fetch_ok ? `已抓取 · ${source.fetched_at?.slice(0, 19) || ""}`
                        : `未通过 · ${source.fetch_error || "未核验"}`),
    ));
  }
  pane.append(sources);

  const experts = el("div", { className: "section" },
    el("h3", {}, "专家观点（逐字引用，可溯源）"));
  const verified = (data.evidence || []).filter((row) => row.quote_verified);
  if (!verified.length) experts.append(el("p", { className: "empty" }, "暂无通过逐字核验的专家引用"));
  for (const row of verified) {
    experts.append(el("div", { className: "quote" },
      el("div", {}, `“${row.claim_quote}”`),
      el("div", { className: "who" },
        `${row.speaker}${row.speaker_role ? " · " + row.speaker_role : ""}` +
        `${row.speaker_org ? " · " + row.speaker_org : ""}`),
      el("div", { className: "src" },
        el("a", { href: row.source_url, target: "_blank", rel: "noreferrer" }, row.source_url)),
    ));
  }
  pane.append(experts);

  const panelSection = el("div", { className: "section" },
    el("h3", {}, "编辑部圆桌（AI 生成，非真实专家）"));
  if (!data.panel) {
    panelSection.append(el("p", { className: "empty" }, "尚无 AI 圆桌结论"));
  } else {
    panelSection.append(el("p", {}, `共识：${data.panel.consensus}`));
    for (const seat of data.panel.seats) {
      panelSection.append(el("div", { className: "seat" },
        el("div", { className: "verdict" }, `${seat.persona || seat.seat_id} · ${seat.verdict}`),
        el("div", {}, seat.rationale),
        seat.dissent ? el("div", { className: "who" }, `分歧：${seat.dissent}`) : "",
      ));
    }
  }
  pane.append(panelSection);
}

function renderActions() {
  const pane = $("#actions");
  pane.replaceChildren();
  const data = state.detail;
  if (!data) return;
  const hotspot = data.hotspot;
  const scores = data.score || {};

  pane.append(el("div", { className: "section" },
    el("h3", {}, "评分"),
    el("div", { className: "score-grid" },
      scoreCard("热点价值", scores.hotspot),
      scoreCard("产出质量", scores.output),
    ),
  ));

  if (hotspot.status === "verified" || hotspot.status === "promoted") {
    pane.append(publishPanel(hotspot));
  }
  if (hotspot.status !== "rejected" && hotspot.status !== "promoted") {
    const reject = el("button", { type: "button", className: "ghost" }, "拒绝这条热点");
    reject.addEventListener("click", () => rejectHotspot(hotspot.id));
    pane.append(el("div", { className: "section" }, reject));
  }
}

function scoreCard(label, score) {
  const card = el("div", { className: "score-card" },
    el("div", { className: "kind" }, label));
  if (!score) {
    card.append(el("div", { className: "empty" }, "未评分"));
    return card;
  }
  card.append(el("div", { className: "total" }, Math.round(average(score.aggregate))));
  for (const [name, value] of Object.entries(score.aggregate)) {
    card.append(el("div", { className: "who" }, `${name} ${value}`));
  }
  return card;
}

function publishPanel(hotspot) {
  const section = el("div", { className: "section" }, el("h3", {}, "一键发布（停在发布前）"));
  const variant = (state.detail.draft && state.detail.draft.variants || [])[0];
  if (!variant) {
    section.append(el("p", { className: "empty" },
      "暂无产出稿；先运行一次扫描生成草稿"));
    return section;
  }
  const row = el("div", { className: "publish-row" });
  const select = el("select", {},
    el("option", { value: "小红书" }, "小红书"),
    el("option", { value: "抖音" }, "抖音"),
  );
  const button = el("button", { type: "button" }, "打开发布页");
  const status = el("div", { className: "job-state" }, "");
  button.addEventListener("click", async () => {
    button.disabled = true;
    status.textContent = "正在打开浏览器…";
    try {
      const result = await request(`/internal/hotspots/${encodeURIComponent(hotspot.id)}:publish`, {
        method: "POST",
        body: JSON.stringify({ platform: select.value, account_key: "default" }),
        headers: { "Idempotency-Key": crypto.randomUUID() },
      });
      status.textContent = `已打开 ${select.value} 创作者中心，内容已填入，请手动点发布。任务 ${result.job_id}`;
    } catch (error) {
      status.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
  row.append(select, button);
  section.append(row, status);
  return section;
}

async function rejectHotspot(id) {
  const reason = window.prompt("填写拒绝原因（会写入审计事件）");
  if (!reason) return;
  await request(`/internal/hotspots/${encodeURIComponent(id)}:reject`, {
    method: "POST",
    body: JSON.stringify({ reason }),
    headers: { "Idempotency-Key": crypto.randomUUID() },
  });
  await loadList();
  await selectHotspot(id);
}

async function runScan(query, platforms) {
  setApiState("扫描中…");
  try {
    const result = await request("/internal/hotspots:run", {
      method: "POST",
      body: JSON.stringify({ query, platforms }),
      headers: { "Idempotency-Key": crypto.randomUUID() },
    });
    if (result.status === "blocked") {
      setApiState(`已在「${result.stage}」阶段拦截`, "bad");
    } else {
      setApiState("已生成草稿", "ok");
    }
    await loadList();
    const id = result.candidate && result.candidate.id;
    if (id) await selectHotspot(id);
  } catch (error) {
    setApiState("扫描失败", "bad");
    window.alert(error.message);
  }
}

function wire() {
  $("#refresh-btn").addEventListener("click", () => loadList().catch((error) => window.alert(error.message)));
  $("#filter-status").addEventListener("change", loadList);
  $("#filter-category").addEventListener("change", loadList);
  const dialog = $("#run-dialog");
  $("#run-btn").addEventListener("click", () => dialog.showModal());
  $("#run-confirm").addEventListener("click", (event) => {
    event.preventDefault();
    const platforms = [...dialog.querySelectorAll("input[type=checkbox]:checked")].map((input) => input.value);
    dialog.close();
    runScan($("#run-query").value.trim(), platforms);
  });
}

async function boot() {
  wire();
  try {
    await loadSession();
    await loadList();
    setApiState("已连接", "ok");
  } catch (error) {
    setApiState("未连接", "bad");
    $("#detail").replaceChildren(el("p", { className: "error" }, error.message));
  }
}

boot();
```

- [ ] **Step 5: Build and verify the static output**

Run: `node apps/hotspot-desk/scripts/build.mjs --out-dir apps/hotspot-desk/dist`
Expected: `built hotspot-desk to .../apps/hotspot-desk/dist` and the directory contains `index.html`, `app.js`, `styles.css`, `manifest.json`.

- [ ] **Step 6: Commit**

```bash
git add apps/hotspot-desk
git commit -m "feat: add standalone hotspot desk page"
```

---

### Task 10: Server verification (non-destructive gates)

Two repo gates are already red and must not be "fixed" by regenerating baselines: `scripts/repo_inventory.py --check` (stale report) and `scripts/check_secrets.py` (1 existing finding). Run the gates that are green, and confirm neither redness got worse.

- [ ] **Step 1: Run the unit + integration hotspot suites**

Run: `python -m pytest tests/unit/hotspot tests/integration/test_hotspot_routes.py -q`
Expected: all pass.

- [ ] **Step 2: Run the adjacent topic suites (shared DB patterns, no regression)**

Run: `python -m pytest tests/unit/topic tests/integration/test_topic_evaluation_api.py -q`
Expected: all pass.

- [ ] **Step 3: Run the green repository gates**

```bash
python scripts/check_architecture.py
python scripts/check_json_schemas.py
python scripts/check_openapi_compatibility.py --strict
python scripts/check_event_compatibility.py --strict
python scripts/check_migrations.py --strict --json
```

Expected: `architecture_errors=0`, `schema_errors=0`, openapi `errors=0`, migrations `"ok": true`. `check_event_compatibility` prints WARNINGs for event types it sees in code but not in its baseline; confirm any new warning mentions only `hotspot.*` types that this branch introduced, not the pre-existing `entity.created` / `evidence.captured` / `topic_signal.rejected` ones.

- [ ] **Step 4: Confirm the two pre-existing reds are unchanged**

Run: `python scripts/repo_inventory.py --check` and `python scripts/check_secrets.py`
Expected: the same failures as at branch point (`inventory is stale`, `secret_findings=1` at `tests/integration/test_workspace_state_ui.py:152`). If either gained a new failure, stop and investigate before continuing.

- [ ] **Step 5: Build both frontends**

```bash
node apps/web-console/scripts/build.mjs --out-dir .local/web-console-dist
node apps/hotspot-desk/scripts/build.mjs --out-dir apps/hotspot-desk/dist
```
Expected: both print `built ... to ...`.

- [ ] **Step 6: Commit any build-fix or fixture changes**

```bash
git status --short
git add -A tests apps
git commit -m "test: verify hotspot desk gates and frontend builds"
```
Skip this commit if `git status --short` shows nothing to stage.

---

### Task 11: Wire the desk into the local launcher and console nav

**Files:**
- Modify: `scripts/start-workflow.ps1`
- Modify: `apps/web-console/src/index.html`

- [ ] **Step 1: Build the desk during startup**

In `scripts/start-workflow.ps1`, after the existing web-console build line:

```powershell
& node (Join-Path $root 'apps\web-console\scripts\build.mjs') --out-dir $webBuild
if ($LASTEXITCODE -ne 0) { throw 'Web console build failed.' }
```

add:

```powershell
& node (Join-Path $root 'apps\hotspot-desk\scripts\build.mjs') --out-dir (Join-Path $root 'apps\hotspot-desk\dist')
if ($LASTEXITCODE -ne 0) { throw 'Hotspot desk build failed.' }
```

The API serves `/hotspot-desk/` from `apps/hotspot-desk/dist/`, so the desk shares the API origin and its session cookie. It is not served by the static `http.server` on the web port, which avoids a cross-origin cookie problem.

- [ ] **Step 2: Add one nav entry to the console**

In `apps/web-console/src/index.html`, find the sidebar navigation block (search for `class="nav-btn"`). Add a link adjacent to the existing nav buttons:

```html
<a class="nav-btn" href="/hotspot-desk/" target="_blank" rel="noreferrer">热点雷达 ↗</a>
```

Use an `<a>`, not a `data-view` button, so it opens the standalone desk instead of switching a console view. Match the surrounding markup/indentation exactly.

- [ ] **Step 3: Verify the startup script's check-only mode still parses**

Run: `powershell -NoProfile -Command "& './scripts/start-workflow.ps1' -CheckOnly"`
Expected: JSON plan printed, exit code 0. (If PowerShell is unavailable in the current shell, run `pwsh -NoProfile -File scripts/start-workflow.ps1 -CheckOnly`.)

- [ ] **Step 4: Rebuild the console and confirm the link is present**

```bash
node apps/web-console/scripts/build.mjs --out-dir .local/web-console-dist
grep -c "hotspot-desk" .local/web-console-dist/index.html
```
Expected: `1` or more.

- [ ] **Step 5: Commit**

```bash
git add scripts/start-workflow.ps1 apps/web-console/src/index.html
git commit -m "feat: build hotspot desk at startup and link it from the console"
```

---

## Deviations from the spec (intentional)

- **Spec §8 listed per-stage endpoints** (`:discover`, `:verify`, `:gather`, `:panel`, `:score`, `:draft`). The plan exposes one `POST /internal/hotspots:run` that executes the six stages under a single idempotency key, plus `:reject` and `:publish`. Reason: per-stage endpoints let a client stop between `verify` and `gather` and leave a half-built record that a second client can misread; one keyed run keeps the gate atomic from the caller's view. If operators later need manual stage control (e.g. re-run only `panel` after editing evidence), add the per-stage routes then, each with its own idempotency key and status guard.
- **Spec §5 said `score` runs before `draft`.** The plan scores the hotspot before drafting and the output after drafting, so both scores exist but the output score always describes a concrete draft. This is a refinement, not a conflict.
- **Model identity.** `generate_structured` uses the single configured `MODEL_ID`; seat/judge `model` strings are recorded as declared intent. The panel and score payloads must not be read as proof that four distinct vendors were called until per-seat routing exists (see Task 8 note).

## Goodhart risk to watch

Both scores are produced by models scoring model output. A judge that rewards fluent-but-thin copy will push `readability` and `hook_strength` up while `accuracy` stays flat. Before trusting the numbers in a real workflow: keep a small hand-scored set of 10–20 drafts and check that judge medians track human ordering. If they diverge, weight `accuracy` and `expert_citation_density` higher in the UI average, or add a deterministic fact-coverage check (claim count in draft vs. verified evidence count) as a floor. Do not treat a rising score as proof of quality on its own.

## Self-review notes

- Every spec section maps to a task: fetch guard → 1, schema → 2, discover/verify → 3, evidence → 4, panel → 5, dual score → 6, pipeline → 7, routes → 8, UI → 9, gates → 10, launcher → 11.
- Out of scope and correctly absent: video output, post-publish reach metrics, `auto_publish=True`.
- Pre-existing red gates are called out and explicitly not to be regenerated.
