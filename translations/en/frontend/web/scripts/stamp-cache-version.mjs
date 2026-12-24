// For three pages HTML References CSS / *.bundle.js Add content hash ?v= Cache string.
//
// CSS Split into pages：
//   index  → dist/css/home.css
//   detail → dist/css/detail.css
//   reader → dist/css/reader.css
// （styles.css Only for home Compatible copy，Generally, it is no longer HTML Quote.）
//
// The correct answer:After the product is built,Hash the content of each resource ?v=<hash>——Content remains the same → URL Constant
// (Cache hit),The content has changed → URL Change(Force return to origin)。

import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const FRONTEND_ROOT = dirname(dirname(fileURLToPath(import.meta.url)));

// Per page HTML Cited Resources(Relative frontend Root),stamp I will use these href/src On ?v=
// Rewrite the content hash corresponding to the target file.
const PAGES = [
  { html: "index.html", assets: ["dist/css/home.css", "dist/app.bundle.js"] },
  { html: "detail.html", assets: ["dist/css/detail.css", "dist/detail.bundle.js"] },
  { html: "admin.html", assets: ["dist/css/admin.css", "dist/admin.bundle.js"] },
  { html: "editorial.html", assets: ["dist/css/editorial.css", "dist/editorial.bundle.js"] },
  { html: "whiteboard.html", assets: ["dist/css/whiteboard.css", "dist/whiteboard.bundle.js"] },
  { html: "reader.html", assets: ["dist/css/reader.css", "dist/reader.bundle.js"] },
];

function contentHash(absPath) {
  const buf = readFileSync(absPath);
  return createHash("sha256").update(buf).digest("hex").slice(0, 10);
}

// Take html Regarding a specific asset The quotation(href/src="./asset" Or "./asset?v=Previous value")Unified
// Rewritten "./asset?v=<hash>"。asset in . And / You need to escape the special characters before using them in a regular expression.
function stampAssetRef(htmlText, asset, hash) {
  const escaped = asset.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(`(["']\\.\\/${escaped})(\\?v=[^"']*)?(["'])`, "g");
  return htmlText.replace(pattern, `$1?v=${hash}$3`);
}

let changed = 0;
for (const page of PAGES) {
  const htmlPath = join(FRONTEND_ROOT, page.html);
  if (!existsSync(htmlPath)) {
    continue;
  }
  let htmlText = readFileSync(htmlPath, "utf8");
  const before = htmlText;
  for (const asset of page.assets) {
    const assetPath = join(FRONTEND_ROOT, asset);
    if (!existsSync(assetPath)) {
      continue;
    }
    htmlText = stampAssetRef(htmlText, asset, contentHash(assetPath));
  }
  if (htmlText !== before) {
    writeFileSync(htmlPath, htmlText);
    changed += 1;
  }
}

console.log(`[stamp-cache-version] Updated ${changed} One HTML Resource caching string`);
