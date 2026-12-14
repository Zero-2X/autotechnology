import { cp, mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const outIndex = process.argv.indexOf("--out-dir");
if (outIndex >= 0 && outIndex + 1 >= process.argv.length) {
  console.error("error: --out-dir requires a directory value");
  process.exit(1);
}
// Resolve a supplied output dir against the invocation directory, so
// `--out-dir apps/hotspot-desk/dist` from the repo root lands in the repo.
const output = outIndex >= 0
  ? resolve(process.cwd(), process.argv[outIndex + 1])
  : resolve(root, "dist");
const source = resolve(root, "src");
const FILES = ["index.html", "app.js", "url.js", "styles.css"];

// Snapshot the existing dist before copying so we can flag a stale build.
// Comparing after the copy would always match; this catches the case where
// the committed dist had drifted from src.
const previous = new Map();
for (const file of FILES) {
  try {
    previous.set(file, await readFile(resolve(output, file)));
  } catch {
    previous.set(file, null);
  }
}

await mkdir(output, { recursive: true });
for (const file of FILES) {
  await cp(resolve(source, file), resolve(output, file));
}
const pkg = JSON.parse(await readFile(resolve(root, "package.json"), "utf8"));
await writeFile(resolve(output, "manifest.json"), JSON.stringify({
  entry: "hotspot-desk",
  version: pkg.version,
  source: "apps/hotspot-desk/src/index.html",
  business_runtime: false,
}, null, 2) + "\n", "utf8");

// Cheap dist-in-sync check: a stale dist silently ships old code, so warn
// (do not fail) when any file had drifted from its source before this build.
const drifted = [];
for (const file of FILES) {
  const prior = previous.get(file);
  if (prior === null) continue;
  const src = await readFile(resolve(source, file));
  if (!prior.equals(src)) drifted.push(file);
}
if (drifted.length) {
  console.warn(`warning: dist was out of sync (rebuilt) for: ${drifted.join(", ")}`);
}
console.log(`built hotspot-desk to ${output}`);
