/** Source CSS Content fingerprint —— Write it down during construction，Recalculate and compare during testing.
 *
 * # Why do we need it?
 *
 * `tests/layout/*` The two browser access control quantities measure:**Building the product** `dist/css/reader.css`（Source segmentation
 * It's fine to view it by itself，The problem arises after the layers are stacked together）. And：
 *
 *   - `npm test` of pretest Run only prepare:workspace，**Do not touch dist/css**
 *   - CI of frontend job I only run packages build，Never run bundle:css
 *   - `dist/css/reader.css` Yes**被 git Tracking**of
 *
 * So, after changing the source CSS No running `build:css`，The two access cards still use the product submitted last time，Still green ——
 * "But I forgot to change it after." build"This is the easiest step to take."
 *
 * Do not use mtime Comparison：git checkout Do not retain mtime，CI All files are checkout Time,
 * The order is not fixed，The output may appear older than the source file → Fake red. The content hash issue is not related to this.
 *
 * Not applicable pretest Rebuild it directly：`bundle:css` Actual test 17.75 Second，The kit itself costs approximately 50 Second ——
 * In order to 2 Each access control system provides npm test Add 35% It's not cost-effective. Access control is much cheaper than the construction steps.
 */
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const WEB_ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const REPO_ROOT = dirname(dirname(WEB_ROOT));

/** reader.css Source：The entry point, and the host slice introduced using a relative path，And also, add it @import That tree reader Style tree.
 *
 * Another one inside the entrance @import Yes `tailwindcss` —— It comes with node_modules Go，By lockfile Pipe，I'm not going to chase after you here. */
export const CSS_SOURCES = [
  { kind: "file", path: join(WEB_ROOT, "src/styles/entries/reader.css") },
  { kind: "dir", path: join(REPO_ROOT, "frontend/packages/reader/styles") },
];

export const FINGERPRINT_PATH = join(WEB_ROOT, "dist/css/.reader-sources.sha256");

function cssFilesUnder(dir) {
  const out = [];
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) out.push(...cssFilesUnder(full));
    else if (entry.endsWith(".css")) out.push(full);
  }
  return out;
}

/** Use relative paths on the entry page @import Host segmentation（features/reader/ui/*.css Waiting）。
 *  They are not reader In the package directory，If you don't follow, the shard fingerprint will remain unchanged，The access control system is still using outdated technology. */
function entryRelativeImports(entry) {
  const out = [];
  for (const match of readFileSync(entry, "utf8").matchAll(/@import\s+"(\.{1,2}\/[^"]+\.css)"/g)) {
    out.push(join(dirname(entry), match[1]));
  }
  return out;
}

/** List all source files，Sort by relative path within the repository —— The sorting must be stable，Otherwise, the fingerprints will drift along with the file system. */
export function readerCssSourceFiles() {
  const files = new Set();
  for (const source of CSS_SOURCES) {
    if (source.kind === "file") {
      files.add(source.path);
      for (const imported of entryRelativeImports(source.path)) files.add(imported);
    } else {
      for (const file of cssFilesUnder(source.path)) {
        files.add(file);
        // Inside packaging style @import Sharing styles outside the package（@retainpdf/ui of error-boundary / ornaments、@retainpdf/ask of ask.css）：Pursue all at once，
        // And keep pursuing it all the way——ask.css Organize by component @import completed ask/ The following documents（2026-11-27 Open）。
        const queue = entryRelativeImports(file);
        while (queue.length) {
          const imported = queue.shift();
          if (files.has(imported) || !existsSync(imported)) continue;
          files.add(imported);
          queue.push(...entryRelativeImports(imported));
        }
      }
    }
  }
  return [...files].sort();
}

/** Add a path to the fingerprint，This means "Add new"/Deleting a slice will also change —— If you only hash the content，
 *  Simply renaming a file without making any changes to its contents will not be detected. */
export function computeReaderCssFingerprint() {
  const hash = createHash("sha256");
  for (const file of readerCssSourceFiles()) {
    hash.update(relative(REPO_ROOT, file).split("\\").join("/"));
    hash.update("\0");
    hash.update(readFileSync(file));
    hash.update("\0");
  }
  return hash.digest("hex");
}
