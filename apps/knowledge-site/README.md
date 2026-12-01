# apps/knowledge-site

First-party knowledge-site build boundary. It reads through public API/contracts and does not become a separate domain service.

`scripts/site_page.py` implements the SITE-001 application projection rules. It
normalizes canonical paths and immutable page metadata through a repository
port; it does not contain SQL or reach into domain storage.

`scripts/site_render.py` implements the SITE-002 deterministic renderer. It
accepts tenant-scoped `SitePageVersion` snapshots and emits escaped SSR HTML,
canonical and hreflang links, sitemap XML, RSS, Atom, and robots text. The
renderer is offline and side-effect free; `InMemorySiteRenderStore` is only an
idempotency/audit fixture. It never emits JSON-LD.

For GEO_REGION-002 the renderer accepts an optional `eligibility_port` (or
`region_filter` alias). Pages are checked before route selection, so blocked,
expired, missing-version and manual-review pages cannot enter HTML alternates,
`x-default`, sitemap, RSS or Atom. Without the port, SITE-002 behavior remains
compatible with existing callers.

`scripts/site_structured_data.py` implements SITE-003. It projects the same
tenant-scoped page snapshot into deterministic Article or TechArticle,
Organization, and Person JSON-LD. VideoObject stays behind the phase-6 and
approved-asset gate. Script text escapes HTML delimiters, and the service has
no database, network, credential, or publishing access.

`scripts/site_quality.py` implements SITE-004 as an offline audit boundary.
It checks page/link HTTP observations, bounded redirects, performance budgets,
image alt text, media captions, SSR content and optional dynamic DOM parity.
Observations come from the caller or an explicitly injected probe port; the
default service performs no network or browser work. Reports retain stable
codes, metrics and hashes only, while `site_quality_reports` stores an
append-only tenant-scoped projection without raw HTML or DOM content.

## Boundaries

- Depend on registered contracts and public use cases.
- Keep credentials, raw tokens and provider-specific facts out of this directory.
- Do not implement adjacent tasks before their task card is active.
- Keep rendered output reproducible from the source snapshot, origin, renderer version, and fixed clock.

## Workbench site release

In the content library, open **自有双语站**. A reviewer selects the saved Chinese and English text versions, a stable article slug, and a public byline. The operator enters the intended origin and downloads the complete `knowledge-site.zip`. The site exporter uses `scripts/owned_release.py` and the existing SITE-002 renderer. The default `package.json` build still provides the original repository smoke-test entry. Use the workbench ZIP for an actual article release.

Extract the package into a clean directory and serve that directory at the origin root. For a local preview, export with the exact loopback origin being served, such as `http://127.0.0.1:8788`.

```powershell
py -3.12 -m http.server 8788 --bind 127.0.0.1 --directory <extracted-directory>
```

Reader feeds are `/rss.xml` and `/atom.xml` for the full site, or `/zh/rss.xml`, `/zh/atom.xml`, `/en/rss.xml`, and `/en/atom.xml` for one language. The package includes `manifest.json` with SHA-256 hashes of each public file. Use a fresh directory for every release and switch the hosted root to that directory so withdrawn pages disappear alongside the corresponding feed entries. Rebuild with the final HTTPS origin before deploying to that host.
