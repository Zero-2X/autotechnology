/*
 * URL scheme guard for the hotspot desk.
 *
 * Source URLs come from the search model.  `_normalize_candidate` on the
 * server only enforces type/length, so a model-supplied `javascript:` or
 * `data:` URL would otherwise be emitted verbatim as an href.  CSP is one
 * layer of defence; this guard is the other, and it keeps working if the
 * page is ever served without that CSP.
 *
 * Only http(s) links are allowed.  A bare word ("not a url") is not treated
 * as a relative path here; the caller only ever hands us absolute source
 * URLs, and resolving arbitrary text against the origin would turn junk into
 * a clickable link.  Everything that does not become an http(s) URL resolves
 * to null and the caller must render it as plain text.
 */
export function safeHttpUrl(value, base) {
  const text = typeof value === "string" ? value.trim() : "";
  if (!text) return null;
  // Accept absolute URLs and root/protocol-relative paths only; reject bare
  // text before it can be resolved as an origin-relative path.
  const hasScheme = /^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(text);
  if (!hasScheme && !text.startsWith("/")) return null;
  const origin = base === undefined ? defaultBase() : base;
  try {
    const url = origin ? new URL(text, origin) : new URL(text);
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

function defaultBase() {
  if (typeof window !== "undefined" && window.location && window.location.origin) {
    return window.location.origin;
  }
  return undefined;
}
