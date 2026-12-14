# Hotspot Desk

Static client for `/hotspot-desk/`, served by `apps/api/hotspot_routes.py`.

## Build

```bash
node apps/hotspot-desk/scripts/build.mjs --out-dir apps/hotspot-desk/dist
```

Copies `src/` (`index.html`, `app.js`, `url.js`, `styles.css`) into `dist/` and
writes `dist/manifest.json`. It prints a warning if the previous `dist/` had
drifted from `src/` (the drift is rebuilt, not an error).

## Test

```bash
cd apps/hotspot-desk && npm test
# or, from the repo root:
node --test "apps/hotspot-desk/tests/*.test.mjs"
```

`tests/url.test.mjs` covers `src/url.js` (`safeHttpUrl`), the scheme guard that
keeps model-supplied URLs from becoming `javascript:`/`data:` links. It uses
only `node:test` + `node:assert` and needs no DOM.

Note: on Node 24 a bare directory argument (`node --test tests/`) is treated as
a module path on Windows, hence the glob.
