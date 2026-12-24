// Compile by page CSS：home / detail / reader Independent product，Cut off "a piece of" styles.css "Establishing a strong foundation."
// Mount Comparison（HTML → Source → Product，?v= By stamp-cache-version.mjs Rewrite based on content hash）：
//   index.html  → src/styles/entries/home.css   → dist/css/home.css
//   detail.html → src/styles/entries/detail.css → dist/css/detail.css
//   reader.html → src/styles/entries/reader.css → dist/css/reader.css (Only react-pdf，legacy 已删除)
// Corresponding JS bundle See build-js-bundle.mjs；Three entry Shared boot shell src/app/shell-boot.ts。
//
// Compatible：Still, write one styles.css = home A copy of，Avoid external scripts/The old path to the document immediately ceased to function.

import { spawnSync } from "node:child_process";
import { copyFileSync, mkdirSync, existsSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { computeReaderCssFingerprint, FINGERPRINT_PATH } from "./css-source-fingerprint.mjs";

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const ENTRIES = [
  { in: "src/styles/entries/home.css", out: "dist/css/home.css" },
  { in: "src/styles/entries/detail.css", out: "dist/css/detail.css" },
  { in: "src/styles/entries/reader.css", out: "dist/css/reader.css" },
  // admin.html → src/styles/entries/admin.css → dist/css/admin.css
  { in: "src/styles/entries/admin.css", out: "dist/css/admin.css" },
  // editorial.html（Translation and Editing Department Demonstration）→ src/styles/entries/editorial.css → dist/css/editorial.css
  { in: "src/styles/entries/editorial.css", out: "dist/css/editorial.css" },
  // whiteboard.html（Whiteboard explanation and demonstration）→ src/styles/entries/whiteboard.css → dist/css/whiteboard.css
  { in: "src/styles/entries/whiteboard.css", out: "dist/css/whiteboard.css" },
];

mkdirSync(join(ROOT, "dist/css"), { recursive: true });

const minify = !process.argv.includes("--no-minify");
const watch = process.argv.includes("--watch");


function runOne(entry, { watchMode = false } = {}) {
  const tailwindBin = join(ROOT, "node_modules/.bin/tailwindcss");
  const useDirect = existsSync(tailwindBin);
  const baseArgs = ["-i", join(ROOT, entry.in), "-o", join(ROOT, entry.out)];
  if (minify && !watchMode) baseArgs.push("--minify");
  if (watchMode) baseArgs.push("--watch");
  const args = useDirect ? baseArgs : ["tailwindcss", ...baseArgs];
  const cmd = useDirect ? tailwindBin : "npx";
  console.log(`[build-css] ${entry.in} → ${entry.out}${useDirect ? " (direct)" : ""}`);
  const r = spawnSync(cmd, args, {
    cwd: ROOT,
    stdio: "inherit",
    shell: process.platform === "win32",
  });
  if (r.status !== 0) {
    process.exit(r.status || 1);
  }
}

if (watch) {
  // Parallel watch Three entrances
  const tailwindBin = join(ROOT, "node_modules/.bin/tailwindcss");
  const useDirect = existsSync(tailwindBin);
  const kids = ENTRIES.map((entry) => {
    const baseArgs = ["-i", join(ROOT, entry.in), "-o", join(ROOT, entry.out), "--watch"];
    const args = useDirect ? baseArgs : ["tailwindcss", ...baseArgs];
    const cmd = useDirect ? tailwindBin : "npx";
    console.log(`[build-css:watch] ${entry.in} → ${entry.out}${useDirect ? " (direct)" : ""}`);
    return spawnSync(cmd, args, {
      cwd: ROOT,
      stdio: "inherit",
      shell: process.platform === "win32",
    });
  });
  process.exit(kids.some((k) => k.status !== 0) ? 1 : 0);
}

for (const entry of ENTRIES) {
  runOne(entry);
}

// Compatible with old paths styles.css（= Homepage Package）
const homeOut = join(ROOT, "dist/css/home.css");
const legacyOut = join(ROOT, "styles.css");
if (existsSync(homeOut)) {
  copyFileSync(homeOut, legacyOut);
  console.log("[build-css] styles.css ← dist/css/home.css (compat)");
}


// Source CSS The content fingerprint.tests/layout/* The measurement is dist/css/reader.css，And npm test And CI
// None of them will rebuild it —— Access control relies on this fingerprint to determine if the "product is from the last time" build "That one."
// Please see details scripts/css-source-fingerprint.mjs The file header.
writeFileSync(FINGERPRINT_PATH, `${computeReaderCssFingerprint()}\n`);
console.log("[build-css] reader The source fingerprint has been written");

console.log("[build-css] done");
