#!/usr/bin/env node
// Equivalent verification of style refactoring：Split / Before and after moving，Are the generated style sheets equivalent?
//
//   node scripts/css-equivalence.mjs snapshot <Benchmark.json>   # Before the change：Create and record benchmarks
//   node scripts/css-equivalence.mjs compare  <Benchmark.json>   # After the changes：Build and compare against benchmarks
//
// Comparison dist/css/{home,detail,reader}.css Compilation results（Not the source file），Using "Context"（@layer / @media
// / @supports Chain）+ "Selectors" are evaluated one by one, compared to declarations：
//
// 1. The order is exactly the same → Simply moving，The interface cannot be changed.
// 2. Otherwise, list the additions / Delete / Modified rules.
// 3. It's not enough to just have a set：Two rules with the same priority have the same attribute set，Who comes first and who comes second. So, find out "who was switched first"
//    Also, the rule "same attribute" is set for —— If they both hit the same element，The interface will change. Please evaluate each one individually.
//
// Exit code：Completely equivalent 0；There are differences 1（Are you willing to accept a human judgment?，The script is solely responsible for ensuring that nothing is missed）。

import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import postcss from "postcss";

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const BUNDLES = ["home", "detail", "reader"];

function build() {
  execFileSync("npm", ["run", "-s", "build:css"], { cwd: ROOT, stdio: ["ignore", "ignore", "inherit"] });
}

/** Compiled stylesheet → A list of ordered rules：[{ key, decls: {prop: value} }]。 */
export function ruleList(css) {
  const rules = [];
  postcss.parse(css).walkRules((rule) => {
    const context = [];
    for (let node = rule.parent; node && node.type !== "root"; node = node.parent) {
      if (node.type === "atrule") context.unshift(`@${node.name} ${node.params}`.trim());
    }
    const decls = {};
    for (const child of rule.nodes || []) {
      if (child.type === "decl") decls[child.prop] = `${child.value}${child.important ? " !important" : ""}`.replace(/\s+/g, " ");
    }
    const selector = rule.selectors.map((s) => s.replace(/\s+/g, " ").trim()).join(", ");
    rules.push({ key: `${context.join(" > ")} || ${selector}`, decls });
  });
  return rules;
}

function snapshot() {
  build();
  return Object.fromEntries(BUNDLES.map((name) => [name, ruleList(readFileSync(join(ROOT, "dist/css", `${name}.css`), "utf8"))]));
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

/** Differences between two ordered rule lists. Pure function，Directly test. */
export function compareRules(before, after) {
  if (same(before, after)) return { identical: true, added: [], removed: [], changed: [], reordered: [] };
  const index = (list) => {
    const map = new Map();
    list.forEach((rule, position) => map.set(rule.key, [...(map.get(rule.key) || []), { ...rule, position }]));
    return map;
  };
  const b = index(before);
  const a = index(after);
  const added = [...a.keys()].filter((key) => !b.has(key));
  const removed = [...b.keys()].filter((key) => !a.has(key));
  const changed = [];
  for (const [key, rules] of b) {
    if (!a.has(key)) continue;
    const merged = (list) => Object.assign({}, ...list.map((rule) => rule.decls));
    if (!same(merged(rules), merged(a.get(key)))) changed.push(key);
  }
  // Rules that have been swapped and set with the same attribute（Only consider rules where the condition appears exactly once in both the forward and backward directions，Location is what matters）。
  const single = [...b.keys()].filter((key) => b.get(key).length === 1 && a.get(key)?.length === 1);
  const reordered = [];
  for (let i = 0; i < single.length; i += 1) {
    for (let j = i + 1; j < single.length; j += 1) {
      const [x, y] = [single[i], single[j]];
      const beforeOrder = b.get(x)[0].position < b.get(y)[0].position;
      const afterOrder = a.get(x)[0].position < a.get(y)[0].position;
      if (beforeOrder === afterOrder) continue;
      const contextOf = (key) => key.split(" || ")[0];
      if (contextOf(x) !== contextOf(y)) continue;
      const shared = Object.keys(b.get(x)[0].decls).filter((prop) => prop in b.get(y)[0].decls);
      if (shared.length) reordered.push({ first: x, second: y, props: shared });
    }
  }
  return { identical: false, added, removed, changed, reordered };
}

function report(name, diff) {
  if (diff.identical) {
    console.log(`✓ ${name}.css Identical to the benchmark（The rules, the statements, and the order are all the same）`);
    return true;
  }
  console.log(`✗ ${name}.css Different from the benchmark：`);
  for (const [label, list] of [["Increase", diff.added], ["Delete", diff.removed], ["Statement Changes", diff.changed]]) {
    if (list.length) console.log(`  ${label} ${list.length} Line：\n    ${list.join("\n    ")}`);
  }
  if (diff.reordered.length) {
    console.log(`  Swap and set the same attribute ${diff.reordered.length} Regarding（If the same element is hit，The interface will change）：`);
    for (const pair of diff.reordered.slice(0, 20)) console.log(`    ${pair.first}\n      ↕ ${pair.second}  [${pair.props.join(", ")}]`);
    if (diff.reordered.length > 20) console.log(`    …… Also, there is ${diff.reordered.length - 20} Yes. Moving the entire set of rules will create a large number of these pairings：Try to maintain the original order of separation.`);
  }
  if (!diff.added.length && !diff.removed.length && !diff.changed.length && !diff.reordered.length) {
    console.log("  Only changes in order that do not involve the same attribute，Does not affect the interface");
    return true;
  }
  return false;
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1];
if (isMain) {
  const [command, file] = process.argv.slice(2);
  if (!["snapshot", "compare"].includes(command) || !file) {
    console.error("Usage：css-equivalence.mjs snapshot|compare <Benchmark.json>");
    process.exit(2);
  }
  if (command === "snapshot") {
    writeFileSync(file, JSON.stringify(snapshot()));
    console.log(`The benchmark has been written ${file}`);
  } else {
    const baseline = JSON.parse(readFileSync(file, "utf8"));
    const current = snapshot();
    const ok = BUNDLES.map((name) => report(name, compareRules(baseline[name], current[name]))).every(Boolean);
    process.exit(ok ? 0 : 1);
  }
}
