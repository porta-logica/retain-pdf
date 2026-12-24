#!/usr/bin/env node
// User manual（frontend/web/guide/）Screenshots and operation animations：Use mock Data Opening Page，Reached guide/images/<Module>/。
//   - Screenshot STATES → <Name>.jpg（2 Multi-image）
//   - Animation CLIPS → <Name>.webp：Record a process（Add a mouse and click ripple effect），Convert to a dynamic, looping playback WebP
//   - Icon ICONS → guide/icons/<Name>.svg：Using the same set of icons from the software（lucide）Generate，The main text is written here ![＋](icons/plus.svg)
// The instruction manual is organized by module, with one page per module（guide/<Module>.md），Each image is also assigned to a specific module（module That's it features/ Subdirectory name）。
//   npm --prefix frontend/web run guide:media           # Do it all over again
//   npm --prefix frontend/web run guide:media -- ingest # Only include modules or names that contain ingest of
// Entire trip mock Pattern, not connected to the backend，Unable to capture real books Key. Please run the application again after the interface has been updated，Watch diff Please confirm and resubmit.
// First npm run build Once：The screenshot is of dist Wrap the package neatly. The animation needs to run on this machine ffmpeg And img2webp（brew install ffmpeg webp）。

import { execFileSync, spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chromium } from "playwright";

const FRONTEND_ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const OUTPUT_DIR = join(FRONTEND_ROOT, "guide/images");
const PORT = 40152;
const FIXED_TIME = new Date("2026-11-20T10:00:00+08:00");
// Do not include screenshots mock Hints and animations.
const HIDE_CSS = `
  #mock-mode-banner { display: none !important; }
  *, *::before, *::after { animation-duration: 0s !important; transition-duration: 0s !important; caret-color: transparent !important; }
`;

// A single-page document PDF，Add " PDF"Use the pop-up window to select a file"（mock The pattern will not actually be uploaded）。
const TINY_PDF = Buffer.from(
  "%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
  + "3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n",
);

const bookCard = (page) => page.locator("recent-job-card, .library-card, [data-job-id]").first();

const openSettingsTab = async (page, tab) => {
  await page.waitForTimeout(1200);
  await page.click("[aria-label='Settings']");
  await page.click(`[data-settings-tab='${tab}']`);
  await page.waitForSelector(`[data-settings-panel='${tab}']:not([hidden])`, { timeout: 10000 });
  await page.waitForTimeout(800);
};

const STATES = [
  {
    module: "library",
    name: "library",
    url: "/index.html?mock=done",
    prepare: async (page) => {
      await page.waitForTimeout(1500);
    },
  },
  {
    module: "collections",
    name: "collections",
    url: "/index.html?mock=done",
    prepare: async (page) => {
      await page.waitForTimeout(1200);
      await page.getByRole("tab", { name: "Compilation" }).first().click();
      await page.waitForTimeout(1000);
    },
  },
  {
    module: "credentials",
    name: "settings-api",
    url: "/index.html?mock=done",
    prepare: (page) => openSettingsTab(page, "api"),
  },
  {
    module: "glossaries",
    name: "glossaries",
    url: "/index.html?mock=done",
    prepare: async (page) => {
      await openSettingsTab(page, "glossary");
      await page.getByRole("button", { name: "Open the glossary" }).first().click();
      await page.waitForTimeout(1000);
    },
  },
  {
    module: "usage",
    name: "usage",
    url: "/index.html?mock=done",
    prepare: (page) => openSettingsTab(page, "usage"),
  },
  {
    module: "sync",
    name: "sync",
    url: "/index.html?mock=done",
    prepare: (page) => openSettingsTab(page, "sync"),
  },
  {
    module: "backup",
    name: "backup",
    url: "/index.html?mock=done",
    prepare: (page) => openSettingsTab(page, "backup"),
  },
  {
    module: "settings",
    name: "appearance",
    url: "/index.html?mock=done",
    prepare: (page) => openSettingsTab(page, "appearance"),
  },
  {
    module: "ingest",
    name: "add-pdf",
    url: "/index.html?mock=done",
    prepare: async (page) => {
      await page.waitForTimeout(1200);
      await page.click("[aria-label='Add PDF']");
      await page.waitForTimeout(600);
      await page.locator("input[type='file']").first().setInputFiles({ name: "example.pdf", mimeType: "application/pdf", buffer: TINY_PDF });
      await page.waitForTimeout(1200);
    },
  },
  {
    module: "ingest",
    name: "add-pdf-options",
    url: "/index.html?mock=done",
    prepare: async (page) => {
      await page.waitForTimeout(1200);
      await page.click("[aria-label='Add PDF']");
      await page.waitForTimeout(600);
      await page.getByRole("button", { name: /More options/ }).first().click();
      await page.waitForTimeout(800);
    },
  },
  {
    module: "book-detail",
    name: "book-detail",
    url: "/index.html?mock=done",
    prepare: async (page) => {
      await page.waitForTimeout(1500);
      await bookCard(page).click();
      await page.waitForTimeout(1200);
    },
  },
  {
    module: "task-center",
    name: "task-center",
    url: "/index.html?mock=parallel",
    prepare: async (page) => {
      await page.waitForTimeout(1500);
      await page.click("[aria-label='Task Center']");
      await page.waitForTimeout(1000);
    },
  },
];


// —— Animation operation ——
// When recording, draw a mouse cursor and click to create a ripple effect，You can clearly see where the problem is. Please make the window smaller，Shrunk GIF The characters are still legible even at this width.
const CLIP_VIEWPORT = { width: 1100, height: 700 };
const CLIP_WIDTH = 880;
const CURSOR_SCRIPT = `(() => {
  const style = document.createElement("style");
  style.textContent = [
    "#mock-mode-banner{display:none!important}",
    ".guide-cursor{position:fixed;z-index:2147483647;width:22px;height:22px;margin:-2px 0 0 -2px;pointer-events:none;background:no-repeat url(\\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='M4 3l7 17 2.5-7.5L21 10z' fill='black' stroke='white' stroke-width='1.6' stroke-linejoin='round'/></svg>\\")}",
    ".guide-ripple{position:fixed;z-index:2147483646;width:36px;height:36px;margin:-18px 0 0 -18px;border-radius:50%;background:rgba(37,99,235,.35);pointer-events:none;animation:guide-ripple .5s ease-out forwards}",
    "@keyframes guide-ripple{from{transform:scale(.3);opacity:1}to{transform:scale(1.4);opacity:0}}",
  ].join("");
  const install = () => {
    document.head.appendChild(style);
    const cursor = document.createElement("div");
    cursor.className = "guide-cursor";
    cursor.style.left = "550px";
    cursor.style.top = "420px";
    document.body.appendChild(cursor);
    addEventListener("mousemove", (event) => { cursor.style.left = event.clientX + "px"; cursor.style.top = event.clientY + "px"; }, true);
    addEventListener("mousedown", (event) => {
      const ripple = document.createElement("div");
      ripple.className = "guide-ripple";
      ripple.style.left = event.clientX + "px";
      ripple.style.top = event.clientY + "px";
      document.body.appendChild(ripple);
      setTimeout(() => ripple.remove(), 600);
    }, true);
  };
  if (document.readyState === "loading") addEventListener("DOMContentLoaded", install); else install();
})();`;

/** Slowly move the mouse to the center of the element. */
async function moveTo(page, locator) {
  const box = await locator.boundingBox();
  if (!box) throw new Error(`The target element could not be found：${locator}`);
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 20 });
  await page.waitForTimeout(250);
}

/** Move it over, tap it, and pause for a moment to see the results clearly. */
async function clickOn(page, locator, pause = 700) {
  await moveTo(page, locator);
  await page.mouse.down();
  await page.mouse.up();
  await page.waitForTimeout(pause);
}

const CLIPS = [
  {
    module: "ingest",
    name: "add-pdf",
    url: "/index.html?mock=done",
    run: async (page) => {
      await page.waitForTimeout(1000);
      await clickOn(page, page.locator("[aria-label='Add PDF']"));
      await moveTo(page, page.locator("#upload-fill"));
      await page.locator("input[type='file']").first().setInputFiles({ name: "Paper.pdf", mimeType: "application/pdf", buffer: TINY_PDF });
      await page.waitForTimeout(1200);
      await moveTo(page, page.locator("[data-engine='agent']").first());
      await moveTo(page, page.getByRole("button", { name: /Direct translation/ }).first());
      await page.waitForTimeout(800);
    },
  },
  {
    module: "book-detail",
    name: "translate-progress",
    url: "/index.html?mock=demo",
    run: async (page) => {
      await page.waitForTimeout(1000);
      // In the demonstration data, the second book is a "archive" book that has only been collected, but not translated.
      await clickOn(page, page.locator("recent-job-card, .library-card, [data-job-id]").nth(1), 1200);
      await clickOn(page, page.getByRole("tab", { name: /Progress/ }).first());
      await clickOn(page, page.getByRole("button", { name: /Translate the entire book/ }).first(), 5500);
    },
  },
];

/** Record an animation：Screen recording → Frame extraction → img2webp Dynamic looping playback WebP。 */
async function recordClip(browser, clip) {
  const workDir = mkdtempSync(join(tmpdir(), "guide-clip-"));
  try {
    const context = await browser.newContext({ viewport: CLIP_VIEWPORT, recordVideo: { dir: workDir, size: CLIP_VIEWPORT } });
    await context.addInitScript(CURSOR_SCRIPT);
    const page = await context.newPage();
    await page.emulateMedia({ colorScheme: "light" });
    await page.goto(`http://127.0.0.1:${PORT}${clip.url}`, { waitUntil: "networkidle" });
    await clip.run(page);
    await context.close();
    const video = readdirSync(workDir).find((name) => name.endsWith(".webm"));
    const frames = join(workDir, "frames");
    mkdirSync(frames);
    execFileSync("ffmpeg", ["-loglevel", "error", "-i", join(workDir, video), "-vf", `fps=8,scale=${CLIP_WIDTH}:-1:flags=lanczos`, join(frames, "f%04d.png")]);
    const files = readdirSync(frames).sort().map((name) => join(frames, name));
    // GUIDE_MEDIA_FRAMES=<Table of Contents>：Keep a copy of the extracted frame，This makes it easy to review individual frames of the animation to check for errors.
    if (process.env.GUIDE_MEDIA_FRAMES) {
      const keep = join(process.env.GUIDE_MEDIA_FRAMES, `${clip.module}-${clip.name}`);
      rmSync(keep, { recursive: true, force: true });
      mkdirSync(keep, { recursive: true });
      for (const file of files) execFileSync("cp", [file, keep]);
    }
    const dir = join(OUTPUT_DIR, clip.module);
    mkdirSync(dir, { recursive: true });
    // Per second 8 Frame；-mixed Select each frame individually to determine whether it is damaged or not（The interface colors are consistent，Pure acid can corrode the block）。 A 10 Approximately 1 second 250–450KB；The last frame is paused for a long time 2 Restart from the beginning.
    const args = ["-loop", "0", "-mixed", "-q", "80", "-m", "6", "-d", "125"];
    files.forEach((file, index) => {
      if (index === files.length - 1) args.push("-d", "2000");
      args.push(file);
    });
    execFileSync("img2webp", [...args, "-o", join(dir, `${clip.name}.webp`)], { stdio: "ignore" });
  } finally {
    rmSync(workDir, { recursive: true, force: true });
  }
}


// —— Icon ——
// The small icons used in the instruction manual，Use the same software interface（lucide-react，Version in the software）. Name → lucide Icon name.
// Gray outlined，It can be seen in both light and dark themes.
const ICONS = {
  plus: "plus",
  "task-center": "activity",
  help: "circle-help",
  settings: "settings",
  search: "search",
  translate: "languages",
  options: "sliders-horizontal",
  "read-compare": "book-open",
  "read-original": "eye",
  download: "download",
  redo: "rotate-cw",
  agent: "bot",
  ocr: "scan-text",
  upload: "file-up",
  close: "x",
  batch: "list-checks",
  collections: "layers",
  library: "library-big",
  sync: "refresh-cw",
  backup: "archive",
  notify: "bell",
  "lan-share": "wifi",
  appearance: "palette",
  terminal: "square-terminal",
  glossary: "book-a",
  usage: "chart-column",
  key: "key-round",
  copy: "copy",
  qr: "qr-code",
  bookmark: "bookmark",
  edit: "pencil",
  folder: "folder-open",
  filter: "filter",
  sort: "arrow-up-down",
  grid: "layout-grid",
};

/** lucide The icon data. Some of the names are aliases（circle-help → circle-question-mark），That file only exports to default，Find the main body. */
async function lucideIconNode(name) {
  const file = join(FRONTEND_ROOT, "node_modules/lucide-react/dist/esm/icons", `${name}.mjs`);
  const module = await import(pathToFileURL(file).href);
  if (module.__iconNode) return module.__iconNode;
  const alias = /from '\.\/([\w-]+)\.mjs'/.exec(readFileSync(file, "utf8"));
  if (!alias) throw new Error(`lucide Icon ${name} Unable to read the data`);
  return lucideIconNode(alias[1]);
}

async function writeIcons() {
  const dir = join(FRONTEND_ROOT, "guide/icons");
  mkdirSync(dir, { recursive: true });
  for (const [name, lucide] of Object.entries(ICONS)) {
    const __iconNode = await lucideIconNode(lucide);
    const body = __iconNode
      .map(([tag, attrs]) => `<${tag} ${Object.entries(attrs).filter(([key]) => key !== "key").map(([key, value]) => `${key}="${value}"`).join(" ")}/>`)
      .join("");
    writeFileSync(
      join(dir, `${name}.svg`),
      `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#6b7280" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${body}</svg>\n`,
    );
  }
  console.log(`● icons ×${Object.keys(ICONS).length}`);
}

const only = process.argv.slice(2).filter((arg) => !arg.startsWith("-"));
const pick = (list) => (only.length ? list.filter((item) => only.some((name) => item.module.includes(name) || item.name.includes(name))) : list);
const states = pick(STATES);
const clips = pick(CLIPS);
if (!only.length || only.includes("icons")) await writeIcons();

const server = spawn(
  "python3",
  ["scripts/serve_static.py", "--host", "127.0.0.1", "--port", String(PORT), "--root", "."],
  { cwd: FRONTEND_ROOT, stdio: "ignore" },
);
await new Promise((resolve) => setTimeout(resolve, 1200));

const browser = await chromium.launch();
let failures = 0;
try {
  for (const state of states) {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 2 });
    await page.clock.install({ time: FIXED_TIME });
    await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "light" });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    try {
      await page.goto(`http://127.0.0.1:${PORT}${state.url}`, { waitUntil: "networkidle" });
      await page.addStyleTag({ content: HIDE_CSS });
      await state.prepare(page);
      // 2 The image is clear enough to read；Use JPEG To ensure that every image in the warehouse is accounted for 200KB（PNG Need 400KB Above）。
      const dir = join(OUTPUT_DIR, state.module);
      mkdirSync(dir, { recursive: true });
      await page.screenshot({ path: join(dir, `${state.name}.jpg`), type: "jpeg", quality: 85 });
      if (errors.length) throw new Error(errors[0]);
      console.log(`● ${state.module}/${state.name}`);
    } catch (error) {
      console.error(`✖ ${state.module}/${state.name}: ${error.message}`);
      failures += 1;
    } finally {
      await page.close();
    }
  }
  for (const clip of clips) {
    try {
      await recordClip(browser, clip);
      console.log(`● ${clip.module}/${clip.name}.webp`);
    } catch (error) {
      console.error(`✖ ${clip.module}/${clip.name}.webp: ${error.message}`);
      failures += 1;
    }
  }
} finally {
  await browser.close();
  server.kill();
}

if (failures) process.exit(1);
