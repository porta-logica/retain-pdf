#!/usr/bin/env node
// Visual Regression：Each skin × Take a screenshot of each page state，Compare with the baseline pixel by pixel. Throughout the entire process mock Mode, freeze clock, disconnect from backend.
//
//   npm run visual:check -- --base main      # Recommended：Grab main The build artifacts submitted previously will serve as the baseline，Compared to the current build
//   npm run visual:check                     # Compared to the baseline stored locally（tests/visual/baseline/，No progress git）
//   npm run visual:update                    # Save the current build to the on-premise baseline
//
// Options：
//   --base <git Citation>   Benchmark using this submission frontend/web（dist Submit to the repository，Do not build）
//   --themes a,b        Please only extract these skins（Default all：frontend/packages/ui/src/theme/registry.ts）
//   --states a,b        Please only extract these states（Names are listed below STATES）
//   --mobile            Add another set 390×844 The width of the phone
//   --keep              Keep the temporary directory of the baseline（Troubleshooting）
//
// First `npm run build`：The screenshot is of dist Wrap the items neatly. Create a difference chart tests/visual/output/（git Ignore）。
// Only the changes that are intended to alter the appearance，The expected difference is the one that emerges；Any other differences must be clarified and resolved before merging.
// 2026-11-24 Replace the old version（The previous benchmark is 9 The "month," along with several other statuses, have been deleted AI Panel，Not working）。

import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import pixelmatch from "pixelmatch";
import { PNG } from "pngjs";

const FRONTEND_ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const REPO_ROOT = dirname(dirname(FRONTEND_ROOT));
const BASELINE_DIR = join(FRONTEND_ROOT, "tests/visual/baseline");
const OUTPUT_DIR = join(FRONTEND_ROOT, "tests/visual/output");
const FIXED_TIME = new Date("2026-11-20T10:00:00+08:00");
// If the percentage of differing pixels exceeds this value, then it is considered different. Running the same code twice produces 0（2026-11-24 Actual test 30 Zhang），Only a small amount of anti-aliasing margin is left here.
const DIFF_RATIO_THRESHOLD = 0.0005;
const CONCURRENCY = 3;

const args = process.argv.slice(2);
const flag = (name) => args.includes(name);
const option = (name) => {
  const index = args.indexOf(name);
  return index >= 0 ? args[index + 1] : undefined;
};
const update = flag("--update");
const baseRef = option("--base");

const HIDE_CSS = `
  #mock-mode-banner { display: none !important; }
  *, *::before, *::after { animation: none !important; transition: none !important; caret-color: transparent !important; }
`;
const bookCard = (page) => page.locator("recent-job-card, .library-card, [data-job-id]").first();

const STATES = [
  { name: "home", url: "/index.html?mock=done", run: async () => {} },
  {
    name: "home-list",
    url: "/index.html?mock=done",
    run: async (page) => {
      await page.getByRole("radio", { name: /List/ }).first().click();
      await page.waitForTimeout(500);
    },
  },
  {
    name: "collections",
    url: "/index.html?mock=done",
    run: async (page) => {
      await page.click("#library-top-tab-categories");
      await page.waitForTimeout(700);
    },
  },
  {
    name: "detail",
    url: "/index.html?mock=done",
    run: async (page) => {
      await bookCard(page).click();
      await page.waitForTimeout(900);
    },
  },
  {
    name: "detail-progress",
    url: "/index.html?mock=translate",
    run: async (page) => {
      await bookCard(page).click();
      await page.waitForTimeout(700);
      await page.getByRole("tab", { name: /Progress/ }).first().click();
      await page.waitForTimeout(700);
    },
  },
  {
    name: "settings",
    url: "/index.html?mock=done",
    run: async (page) => {
      await page.click("[aria-label='Settings']");
      await page.waitForTimeout(900);
    },
  },
  {
    name: "settings-appearance",
    url: "/index.html?mock=done",
    run: async (page) => {
      await page.click("[aria-label='Settings']");
      await page.click("[data-settings-tab='appearance']");
      await page.waitForTimeout(900);
    },
  },
  {
    // Open reading page while translating：mock Real-time translation 0→2→1→3 One page at a time，Wait until all four pages have arrived before taking screenshots，To compare the front and the back
    name: "reader",
    url: "/index.html?mock=translate",
    reader: true,
    run: async (page) => {
      await bookCard(page).click();
      await page.waitForTimeout(700);
      await page.getByRole("tab", { name: /Progress/ }).first().click();
      await page.waitForTimeout(500);
      await page.getByRole("button", { name: /Real-time translation/ }).first().click();
    },
  },
  {
    // Systematic Whiteboard Explanation Demo Page：The final step: Do not include the animation（?still=1），Formulas, etc. MathJax Organize
    name: "whiteboard",
    page: "whiteboard.html",
    url: "/whiteboard.html?mode=script&script=energy&step=5&still=1",
    run: async (page) => {
      await page.waitForSelector(".wb-board .wb-math svg");
      await page.waitForTimeout(300);
    },
  },
  {
    name: "whiteboard-board",
    // Unlimited whiteboard：Three example cards（Markdown + Formula），Do not read the local save file
    page: "src/app/whiteboard/board-sample.ts",
    url: "/whiteboard.html?board=sample",
    run: async (page) => {
      await page.waitForSelector(".wbb-card .wbm-math svg");
      await page.waitForTimeout(300);
    },
  },
  {
    name: "whiteboard-levels",
    page: "whiteboard.html",
    url: "/whiteboard.html?mode=script&script=koopmans&step=3&still=1",
    run: async (page) => {
      await page.waitForSelector(".wb-board .wb-levels");
      await page.waitForTimeout(300);
    },
  },
];

function themeIdsFrom(registrySource) {
  const block = registrySource.slice(registrySource.indexOf("THEME_REGISTRY"));
  return [...block.matchAll(/^\s{4}id: "([a-z0-9-]+)",/gm)].map((match) => match[1]);
}

function serve(root, port) {
  return spawn("python3", ["scripts/serve_static.py", "--host", "127.0.0.1", "--port", String(port), "--root", "."], {
    cwd: root,
    stdio: "ignore",
  });
}

async function shoot(browser, port, theme, state, viewport) {
  let context = null;
  const errors = [];
  try {
    context = await browser.newContext({ viewport });
    await context.addInitScript((id) => {
      try { localStorage.setItem("retainpdf.theme", id); } catch {}
    }, theme);
    const page = await context.newPage();
    page.on("pageerror", (error) => errors.push(error.message));
    await page.clock.install({ time: FIXED_TIME });
    await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "light" });
    await page.goto(`http://127.0.0.1:${port}${state.url}`, { waitUntil: "networkidle" });
    await page.addStyleTag({ content: HIDE_CSS });
    await page.waitForTimeout(1200);
    await state.run(page);
    let target = page;
    if (state.reader) {
      await page.waitForTimeout(1200);
      target = context.pages()[context.pages().length - 1];
      await target.addStyleTag({ content: HIDE_CSS }).catch(() => {});
      await target.getByText(/Translated 4 \/ 4 Page/).first().waitFor({ timeout: 20000 }).catch(() => {});
      await target.waitForTimeout(800);
    }
    const shot = await target.screenshot();
    return { shot, error: errors[0] || "" };
  } catch (error) {
    return { shot: null, error: error.message.split("\n")[0] };
  } finally {
    await context?.close().catch(() => {});
  }
}

async function captureAll(root, port, jobs) {
  const server = serve(root, port);
  await new Promise((resolve) => setTimeout(resolve, 1200));
  // The browser process may occasionally terminate unexpectedly（2026-11-24 Running 48 Zhang Shi has encountered），Subsequently, each one will report Target closed。
  // If you exit, you need to restart，Please take another screenshot of the one that failed；Still, if there is an error, the calculation is considered a failure，Don't interpret this as "skipping over."
  let browser = await chromium.launch();
  let relaunching = null;
  const live = async () => {
    if (browser.isConnected()) return browser;
    relaunching ??= chromium.launch().then((fresh) => {
      console.log("· The browser has exited，Rebooted");
      browser = fresh;
      relaunching = null;
      return fresh;
    });
    return relaunching;
  };
  const results = new Map();
  try {
    let next = 0;
    const worker = async () => {
      while (next < jobs.length) {
        const job = jobs[next++];
        let result = await shoot(await live(), port, job.theme, job.state, job.viewport);
        if (!result.shot) result = await shoot(await live(), port, job.theme, job.state, job.viewport);
        results.set(job.key, result);
      }
    };
    await Promise.all(Array.from({ length: CONCURRENCY }, worker));
  } finally {
    await browser.close().catch(() => {});
    server.kill();
  }
  return results;
}

function compare(basePng, currentPng) {
  const base = PNG.sync.read(basePng);
  const current = PNG.sync.read(currentPng);
  if (base.width !== current.width || base.height !== current.height) return { sizeChanged: true };
  const diff = new PNG({ width: base.width, height: base.height });
  const pixels = pixelmatch(base.data, current.data, diff.data, base.width, base.height, { threshold: 0.1 });
  return { ratio: pixels / (base.width * base.height), diff: PNG.sync.write(diff) };
}

// —— What screenshots to take ——
const currentThemes = themeIdsFrom(readFileSync(join(REPO_ROOT, "frontend/packages/ui/src/theme/registry.ts"), "utf8"));
const themes = option("--themes")?.split(",") ?? currentThemes;
const stateFilter = option("--states")?.split(",");
const states = stateFilter ? STATES.filter((state) => stateFilter.includes(state.name)) : STATES;
const viewports = [{ suffix: "", size: { width: 1280, height: 800 } }];
if (flag("--mobile")) viewports.push({ suffix: "@mobile", size: { width: 390, height: 844 } });
const jobs = [];
for (const theme of themes) {
  for (const state of states) {
    for (const viewport of viewports) {
      jobs.push({ key: `${theme}-${state.name}${viewport.suffix}`, theme, state, viewport: viewport.size });
    }
  }
}
rmSync(OUTPUT_DIR, { recursive: true, force: true });
mkdirSync(OUTPUT_DIR, { recursive: true });

// —— Benchmark ——
let baseShots = null;
let baseThemes = currentThemes;
let baseDir = null;
/** Newly added page（state.page）There is no "at-time" or "comparison" feature in the baseline submission. */
const baseHasPage = (job) => !baseDir || !job.state.page || existsSync(join(baseDir, "frontend/web", job.state.page));
if (baseRef) {
  baseDir = mkdtempSync(join(tmpdir(), "retainpdf-visual-base-"));
  // git archive Export only the file，Do not build worktree；dist、vendor、decor All have been submitted to the repository，You can directly start providing the service once it's exported
  execFileSync("sh", [
    "-c",
    `git -C "$1" archive "$2" frontend/web frontend/packages/ui/src/theme/registry.ts | tar -x -C "$3"`,
    "sh", REPO_ROOT, baseRef, baseDir,
  ]);
  baseThemes = themeIdsFrom(readFileSync(join(baseDir, "frontend/packages/ui/src/theme/registry.ts"), "utf8"));
  console.log(`Benchmark：${baseRef}`);
  baseShots = await captureAll(join(baseDir, "frontend/web"), 40171, jobs.filter((job) => baseThemes.includes(job.theme) && baseHasPage(job)));
}

// —— Current ——
console.log(`Current：The artifacts produced during the workspace's construction（${jobs.length} Zhang）`);
const currentShots = await captureAll(FRONTEND_ROOT, 40172, jobs);

let failures = 0;
let skipped = 0;
if (update) mkdirSync(BASELINE_DIR, { recursive: true });
for (const job of jobs) {
  const current = currentShots.get(job.key);
  if (!current?.shot || current.error) {
    console.error(`✖ ${job.key}: Current screenshot failed ${current?.error || "I didn't manage to capture it"}`);
    failures += 1;
    continue;
  }
  if (update) {
    writeFileSync(join(BASELINE_DIR, `${job.key}.png`), current.shot);
    continue;
  }
  let basePng = null;
  if (baseShots) {
    if (!baseThemes.includes(job.theme)) {
      console.log(`· ${job.key}: This skin is not available in the base game（Newly added），Skip`);
      skipped += 1;
      continue;
    }
    if (!baseHasPage(job)) {
      console.log(`· ${job.key}: There is no benchmark yet ${job.state.page}（Newly added page），Skip`);
      skipped += 1;
      continue;
    }
    const base = baseShots.get(job.key);
    if (!base?.shot || base.error) {
      // If you fail to achieve the benchmark, you cannot consider it a passing grade：Actual calculation failed，It's about whether the issue lies with the base or the script
      console.error(`✖ ${job.key}: Benchmark screenshot failed ${base?.error || "I didn't manage to capture it"}`);
      failures += 1;
      continue;
    }
    basePng = base.shot;
  } else {
    const path = join(BASELINE_DIR, `${job.key}.png`);
    if (!existsSync(path)) {
      console.log(`· ${job.key}: No local baseline，First, run visual:update Or use --base main`);
      skipped += 1;
      continue;
    }
    basePng = readFileSync(path);
  }
  const result = compare(basePng, current.shot);
  if (result.sizeChanged || result.ratio > DIFF_RATIO_THRESHOLD) {
    writeFileSync(join(OUTPUT_DIR, `${job.key}.base.png`), basePng);
    writeFileSync(join(OUTPUT_DIR, `${job.key}.current.png`), current.shot);
    if (result.diff) writeFileSync(join(OUTPUT_DIR, `${job.key}.diff.png`), result.diff);
    console.error(`✖ ${job.key}: ${result.sizeChanged ? "The dimensions have changed" : `Differences ${(result.ratio * 100).toFixed(3)}%`}`);
    failures += 1;
  } else {
    console.log(`✔ ${job.key}`);
  }
}

if (baseDir && !flag("--keep")) rmSync(baseDir, { recursive: true, force: true });
if (update) {
  console.log(`\nThe local baseline has been updated：${jobs.length - failures} Zhang，In tests/visual/baseline/（git Ignore）`);
} else {
  console.log(`\n${jobs.length} Zhang：${jobs.length - failures - skipped} Zhang Yi，${failures} Zhang is different，${skipped} Zhang jumped over it.`);
  if (failures) console.log("The comparison chart is in tests/visual/output/（<Name>.base / .current / .diff.png）。");
}
process.exit(failures ? 1 : 0);
