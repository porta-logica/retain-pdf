// Only related to the running and the changes made this time（npm run test:changed）。
//
// 2026-11-22 User：Changing a link also requires a full re-run 2000 Multiple tests, taking about 10-15 minutes when the machine is busy，Unreasonable.
// Everything will continue as before CI In main Starting run；Use this before merging locally.
//
// How to choose：
// 1. Which files were modified?：And --base（Default origin/main The merge point）Compare，Plus, files that have been created but not submitted or tracked within the workspace.
// 2. Following import Look backward：Test import Source code, source code again import Other，Whoever used the modified files first, wins.
//    @/ Aliases, relative paths,.js→.ts/.tsx、Table of Contents index All agree；@retainpdf/<Package> Points to the entire package directory
//    （The test used a package dist，Any changes made to any file within the package will be counted）。
// 3. I also ran the tests directly using the modified file paths（Tests that read source code text by path）。
// 4. Whenever I modify the source code or the style, it always crashes tests/architecture（They scan the entire codebase，Soon）。
// 5. If you're unsure, go with the full-scale approach：I've updated the test loaderpackage.json、lockfile、tsconfig、Build package script，
//    Alternatively, it could be 70% of those selected.
//
// Usage：
//   npm run test:changed                 First prepare:workspace，Run further tests on the selected candidates
//   node scripts/pick-tests.mjs --list   Please only list the items you selected, and the reasons why，No running
//
// The filename cannot be named test-*.mjs：node --test By default, it will treat it as a test file（2026-11-22 Call test-changed.mjs Time，
// Full npm test It will also run it, followed by another round of testing）. I also stopped at the next intersection：Not executed when loaded in the test runner.
//   --base <ref>                         Which commit is better?（Default origin/main，If there isn't one main）
//   --all                                Run the full version directly
import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, extname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { importSpecifiers } from "../tests/helpers/source-text.mjs";

const WEB_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const REPO_ROOT = resolve(WEB_ROOT, "../..");

/** After making these changes, run a full backup：If the testing loading, dependencies, or build settings change,，Any test could be affected. */
export const FULL_RUN_TRIGGERS = [
  /^frontend\/web\/tests\/helpers\/(register-jsx|jsx-loader)\.mjs$/,
  /^frontend\/web\/package\.json$/,
  /^package(-lock)?\.json$/,
  /^frontend\/web\/tsconfig[^/]*\.json$/,
  /^frontend\/web\/scripts\/build-workspace-packages\.mjs$/,
  /^frontend\/packages\/[^/]+\/(package\.json|tsconfig[^/]*\.json)$/,
];

/** The proportion of items selected from the entire test set，Just run the full process directly. */
export const FULL_RUN_RATIO = 0.7;

const CODE_EXT = /\.(ts|tsx|js|jsx|mjs)$/;
const RESOLVE_ORDER = {
  ".js": [".ts", ".tsx", ".js", ".jsx"],
  ".jsx": [".tsx", ".jsx"],
  ".mjs": [".mjs", ".mts"],
  ".ts": [".ts", ".tsx"],
  ".tsx": [".tsx"],
  "": [".ts", ".tsx", ".js", ".jsx", ".mjs"],
};

const toPosix = (path) => path.split(sep).join("/");
const repoPath = (abs, root = REPO_ROOT) => toPosix(relative(root, abs));

function walk(dir, out = []) {
  if (!existsSync(dir)) return out;
  for (const name of readdirSync(dir)) {
    if (name === "node_modules" || name === "dist" || name.startsWith(".")) continue;
    const full = join(dir, name);
    if (statSync(full).isDirectory()) walk(full, out);
    else if (CODE_EXT.test(name)) out.push(full);
  }
  return out;
}

/** Lunch bags in the work area：@retainpdf/<Name> → Package directory（Warehouse relative）。 */
export function workspacePackages(root = REPO_ROOT) {
  const dirs = [
    ...readdirSync(join(root, "frontend/packages")).map((name) => join(root, "frontend/packages", name)),
    join(root, "contracts"),
  ];
  const packages = new Map();
  for (const dir of dirs) {
    const manifest = join(dir, "package.json");
    if (!existsSync(manifest)) continue;
    const name = JSON.parse(readFileSync(manifest, "utf8")).name;
    if (name) packages.set(name, repoPath(dir, root));
  }
  return packages;
}

function resolveFile(base) {
  const ext = extname(base);
  const stem = ext && RESOLVE_ORDER[ext] ? base.slice(0, -ext.length) : base;
  for (const candidate of RESOLVE_ORDER[RESOLVE_ORDER[ext] ? ext : ""]) {
    const hit = `${stem}${candidate}`;
    if (existsSync(hit) && statSync(hit).isFile()) return hit;
  }
  if (existsSync(base) && statSync(base).isFile()) return base;
  if (existsSync(base) && statSync(base).isDirectory()) {
    for (const index of ["index.ts", "index.tsx", "index.js", "index.mjs"]) {
      if (existsSync(join(base, index))) return join(base, index);
    }
  }
  return null;
}

/**
 * One import What do the indicators point to?：Relative file path in the repository，Or "pkg:<Package directory>"（The entire workspace package）。
 * Third-party packages,node: Built-in, unrecognized return null。
 */
export function resolveSpecifier(specifier, fromFile, { root = REPO_ROOT, packages = workspacePackages(root) } = {}) {
  if (specifier.startsWith("@/")) {
    const hit = resolveFile(join(root, "frontend/web/src", specifier.slice(2)));
    return hit ? repoPath(hit, root) : null;
  }
  if (specifier.startsWith("./") || specifier.startsWith("../")) {
    const hit = resolveFile(resolve(dirname(fromFile), specifier));
    return hit ? repoPath(hit, root) : null;
  }
  const scoped = specifier.match(/^(@retainpdf\/[^/]+)/);
  if (scoped && packages.has(scoped[1])) return `pkg:${packages.get(scoped[1])}`;
  return null;
}

/** Who does each file directly depend on?（File path or pkg:<Table of Contents>）。 Sweep web of src、tests And the source code for all the work packages. */
export function buildDependencyIndex(root = REPO_ROOT) {
  const packages = workspacePackages(root);
  const files = [
    ...walk(join(root, "frontend/web/src")),
    ...walk(join(root, "frontend/web/tests")),
    ...[...packages.values()].flatMap((dir) => walk(join(root, dir, "src"))),
  ];
  const deps = new Map();
  for (const file of files) {
    const targets = new Set();
    for (const specifier of importSpecifiers(readFileSync(file, "utf8"))) {
      const target = resolveSpecifier(specifier, file, { root, packages });
      if (target) targets.add(target);
    }
    deps.set(repoPath(file, root), targets);
  }
  return { deps, packages };
}

/** Which dependent nodes would recognize a modified file?：It's self-sufficient，And the workspace package it belongs to. */
function nodesForChange(path, packages) {
  const nodes = [path];
  for (const dir of packages.values()) {
    if (path === dir || path.startsWith(`${dir}/`)) nodes.push(`pkg:${dir}`);
  }
  return nodes;
}

/** Here are some writing styles to recognize in the test text:：Relative path to the warehouse,web Relative path（src/...），Whether or not it has an extension counts. */
function mentionKeys(path) {
  const keys = new Set([path]);
  if (path.startsWith("frontend/web/")) keys.add(path.slice("frontend/web/".length));
  for (const key of [...keys]) {
    const ext = extname(key);
    if (ext) keys.add(key.slice(0, -ext.length));
  }
  return [...keys].filter((key) => key.includes("/"));
}

/**
 * Test based on changes. Return { mode: "full" | "selected" | "none", tests, reasons }。
 * tests It refers to a relative path within a repository；reasons Yes Test → Why choose it.
 */
export function selectTests(changed, { root = REPO_ROOT, index = buildDependencyIndex(root), readText } = {}) {
  const read = readText || ((path) => readFileSync(join(root, path), "utf8"));
  const { deps, packages } = index;
  const allTests = [...deps.keys()].filter((path) => path.startsWith("frontend/web/tests/") && path.endsWith(".test.mjs")).sort();
  const trigger = changed.find((path) => FULL_RUN_TRIGGERS.some((pattern) => pattern.test(path)));
  if (trigger) return { mode: "full", tests: allTests, reasons: new Map(), why: `Modified ${trigger}` };

  // Reverse graph：Who depends on this node? Package node pkg:<Table of Contents> It relies on each file within the specified directory.
  const dependents = new Map();
  const link = (from, to) => {
    if (!dependents.has(to)) dependents.set(to, new Set());
    dependents.get(to).add(from);
  };
  for (const [file, targets] of deps) {
    for (const target of targets) link(file, target);
    for (const node of nodesForChange(file, packages)) if (node !== file) link(node, file);
  }

  const reasons = new Map();
  const note = (test, why) => { if (!reasons.has(test)) reasons.set(test, why); };
  for (const path of changed) {
    if (allTests.includes(path)) note(path, "The test itself has been modified");
    const seen = new Set();
    const queue = nodesForChange(path, packages);
    while (queue.length) {
      const node = queue.shift();
      if (seen.has(node)) continue;
      seen.add(node);
      if (allTests.includes(node) && node !== path) note(node, `import The chain is used for ${path}`);
      for (const parent of dependents.get(node) || []) queue.push(parent);
    }
  }

  const textChanged = changed.filter((path) => !allTests.includes(path));
  if (textChanged.length) {
    for (const test of allTests) {
      if (reasons.has(test)) continue;
      const text = read(test);
      const hit = textChanged.find((path) => mentionKeys(path).some((key) => text.includes(key)));
      if (hit) note(test, `I wrote it in the test ${hit} The path`);
    }
  }

  const touchesFrontend = changed.some((path) => /^frontend\/(web\/src|packages\/[^/]+\/(src|styles))\//.test(path)
    || /^frontend\/web\/styles?\b/.test(path));
  if (touchesFrontend) {
    for (const test of allTests.filter((path) => path.startsWith("frontend/web/tests/architecture/"))) {
      note(test, "Modified the source code or style，Overall access control system running");
    }
  }

  const tests = [...reasons.keys()].sort();
  if (!tests.length) return { mode: "none", tests, reasons };
  if (tests.length > allTests.length * FULL_RUN_RATIO) {
    return { mode: "full", tests: allTests, reasons, why: `Select ${tests.length}/${allTests.length} One，More than 70%` };
  }
  return { mode: "selected", tests, reasons };
}

function git(args) {
  return execFileSync("git", args, { cwd: REPO_ROOT, encoding: "utf8" }).trim();
}

/** And base Compared to the modified file，Plus, tasks that haven't been submitted or tracked within the workspace（Repository relative path，Also, deleted items are counted）。 */
export function changedFiles(base) {
  const ref = base || (spawnSync("git", ["rev-parse", "--verify", "-q", "origin/main"], { cwd: REPO_ROOT }).status === 0 ? "origin/main" : "main");
  const mergeBase = git(["merge-base", ref, "HEAD"]);
  const lines = [
    git(["diff", "--name-only", `${mergeBase}...HEAD`]),
    git(["diff", "--name-only", "HEAD"]),
    git(["ls-files", "--others", "--exclude-standard"]),
  ].join("\n");
  return { ref, files: [...new Set(lines.split("\n").map((line) => line.trim()).filter(Boolean))].sort() };
}

function main(argv) {
  const list = argv.includes("--list");
  const baseIndex = argv.indexOf("--base");
  const base = baseIndex >= 0 ? argv[baseIndex + 1] : "";
  const { ref, files } = changedFiles(base);
  const result = argv.includes("--all")
    ? { mode: "full", tests: selectTests([], {}).tests, reasons: new Map(), why: "--all" }
    : selectTests(files);
  const all = result.mode === "full";
  console.log(`And ${ref} I have changed it ${files.length} one file；${all ? `Run the full dataset（${result.why}）` : `Select ${result.tests.length} A test file`}`);
  if (list || !all) {
    for (const test of result.tests) {
      const why = result.reasons.get(test);
      if (!all || list) console.log(`  ${relative(WEB_ROOT, join(REPO_ROOT, test))}${why ? `  ← ${why}` : ""}`);
    }
  }
  if (list) return 0;
  if (result.mode === "none") {
    console.log("There are no frontend tests to run.");
    return 0;
  }
  const args = ["--import", "./tests/helpers/register-jsx.mjs", "--test", "--test-force-exit", "--test-concurrency=4"];
  const targets = all ? [] : result.tests.map((test) => relative(WEB_ROOT, join(REPO_ROOT, test)));
  const run = spawnSync(process.execPath, [...args, ...targets], { cwd: WEB_ROOT, stdio: "inherit" });
  return run.status ?? 1;
}

if (!process.env.NODE_TEST_CONTEXT && process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exit(main(process.argv.slice(2)));
}
