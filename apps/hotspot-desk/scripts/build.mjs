import { cp, mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const outIndex = process.argv.indexOf("--out-dir");
// Resolve a supplied output dir against the invocation directory, so
// `--out-dir apps/hotspot-desk/dist` from the repo root lands in the repo.
const output = outIndex >= 0
  ? resolve(process.cwd(), process.argv[outIndex + 1])
  : resolve(root, "dist");
const source = resolve(root, "src");
await mkdir(output, { recursive: true });
for (const file of ["index.html", "app.js", "styles.css"]) {
  await cp(resolve(source, file), resolve(output, file));
}
const pkg = JSON.parse(await readFile(resolve(root, "package.json"), "utf8"));
await writeFile(resolve(output, "manifest.json"), JSON.stringify({
  entry: "hotspot-desk",
  version: pkg.version,
  source: "apps/hotspot-desk/src/index.html",
  business_runtime: false,
}, null, 2) + "\n", "utf8");
console.log(`built hotspot-desk to ${output}`);
