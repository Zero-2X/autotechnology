import { test } from "node:test";
import assert from "node:assert/strict";

import { safeHttpUrl } from "../src/url.js";

const ORIGIN = "https://desk.test";

test("javascript: scheme is rejected", () => {
  assert.equal(safeHttpUrl("javascript:alert(1)", ORIGIN), null);
});

test("data: scheme is rejected", () => {
  assert.equal(safeHttpUrl("data:text/html,<script>alert(1)</script>", ORIGIN), null);
});

test("protocol-relative URL is resolved against the origin", () => {
  // //evil.test/x resolves to https://evil.test/x under an https origin.
  // That parses to http(s), so it is allowed; the guard only checks scheme.
  assert.equal(safeHttpUrl("//evil.test/x", ORIGIN), "https://evil.test/x");
});

test("https URL is allowed unchanged", () => {
  assert.equal(safeHttpUrl("https://example.com/a", ORIGIN), "https://example.com/a");
});

test("http URL is allowed", () => {
  assert.equal(safeHttpUrl("http://example.com", ORIGIN), "http://example.com/");
});

test("non-URL text is rejected", () => {
  assert.equal(safeHttpUrl("not a url", ORIGIN), null);
});

test("empty and non-string input is rejected", () => {
  assert.equal(safeHttpUrl("", ORIGIN), null);
  assert.equal(safeHttpUrl(undefined, ORIGIN), null);
  assert.equal(safeHttpUrl(null, ORIGIN), null);
});

test("relative path resolves against the origin", () => {
  assert.equal(safeHttpUrl("/docs/a", ORIGIN), "https://desk.test/docs/a");
});

test("file: scheme is rejected", () => {
  assert.equal(safeHttpUrl("file:///etc/passwd", ORIGIN), null);
});

test("without a base, only absolute http(s) URLs are allowed", () => {
  assert.equal(safeHttpUrl("https://example.com/b"), "https://example.com/b");
  assert.equal(safeHttpUrl("/relative"), null);
  assert.equal(safeHttpUrl("javascript:alert(1)"), null);
});
