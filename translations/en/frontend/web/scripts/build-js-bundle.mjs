import { build, context } from "esbuild";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const frontendRoot = path.resolve(__dirname, "..");
const outdir = path.join(frontendRoot, "dist");

// --watch: esbuild context Incremental reconstruction(Development Phase:sourcemap Started,minify Lock)
const watchMode = process.argv.includes("--watch");

// Interactive block for the question window OpenUI Component Library（@openuidev/intelligent-ui-library）The formula components are in JS Inside import completed KaTeX of CSS（Bring a collection of fonts）。
// Ours KaTeX Styles and woff2 The font is hosted by the host（web/vendor/katex，When the question window opens, insert the following: <link>），Here, I'm referring to this specific place import Treat it as empty.
function ignoreKatexCssImportPlugin() {
  return {
    name: "ignore-katex-css-import",
    setup(build) {
      build.onResolve({ filter: /^katex\/dist\/katex(\.min)?\.css$/ }, (args) => ({ path: args.path, namespace: "ignored-katex-css" }));
      build.onLoad({ filter: /.*/, namespace: "ignored-katex-css" }, () => ({ contents: "", loader: "js" }));
    },
  };
}

// The import path is still written .js/.jsx（Compatibility with existing systems import），Mapping during parsing: .ts/.tsx。
// TypeScript bundler Agreement：import "./foo.js" Can correspond foo.ts。
function jsToTsResolvePlugin() {
  const map = new Map([
    [".js", [".ts", ".tsx", ".js"]],
    [".jsx", [".tsx", ".jsx"]],
    [".mjs", [".mts", ".mjs"]],
  ]);
  return {
    name: "js-to-ts-resolve",
    setup(buildApi) {
      buildApi.onResolve({ filter: /\.(jsx?|mjs)$/ }, (args) => {
        if (args.namespace !== "file" && args.namespace !== "") return;
        if (args.path.startsWith("http") || args.path.startsWith("data:")) return;
        const candidates = map.get(path.extname(args.path));
        if (!candidates) return;

        let dir = args.resolveDir;
        if (args.importer) {
          dir = path.dirname(args.importer);
        }
        const absBase = path.isAbsolute(args.path)
          ? args.path
          : path.join(dir, args.path);
        // Return dependencies esbuild Native parsing. This plugin is only for"Project source code import Write .js、
        // Actually, it is .ts"This feature ensures compatibility with existing systems，node_modules There is no such situation here.
        //
        // Must be skipped：onResolve Return { path } Bypass esbuild Regarding package.json
        // Reading，Lose together sideEffects: false，Therefore, the file was considered to have side effects,
        // Impossible tree-shake。lucide-react It's all internal `./icons/xxx.mjs` Relative import，
        // Perfectly aligns with the functionality of this plugin filter，Results 1787 Each icon was incorporated into the product, one by one——
        // Actual measurement of the same sentence `import { Save, Check } from "lucide-react"`，Intercepting
        // 572.7 KB，Skip to 10.7 KB。
        if (absBase.includes("node_modules")) {
          return undefined;
        }
        const withoutExt = absBase.replace(/\.(jsx?|mjs)$/, "");
        for (const ext of candidates) {
          const candidate = `${withoutExt}${ext}`;
          if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
            return { path: candidate };
          }
        }
        return undefined;
      });
    },
  };
}

// Three pages MPA Entry table for each package——home/detail/reader All have been switched to React New World.
// Mount Comparison（HTML → entry → Product，?v= By stamp-cache-version.mjs Rewrite based on content hash）：
//   index.html  → src/app/home/entry.tsx   → dist/app.bundle.js
//   detail.html → src/app/detail/entry.tsx → dist/detail.bundle.js
//   reader.html → src/app/reader/entry.tsx → dist/reader.bundle.js
// Runtime order：Various HTML Inside runtime-config.js → runtime-config.local.js（Synchronize script，
// First, write window.__FRONT_RUNTIME_CONFIG__）→ Corresponding bundle（type=module Delayed execution）。
// Three entry Shared startup template example src/app/shell-boot.ts（adapters → bootTheme →
// Find a root → createRoot，Not open StrictMode）。
// Each page is built independently(See below splitting Instructions),Keep the name of the product at the entry point `<out>.js`,
// Original HTML Quote and stamp-cache-version The resource files do not need to be modified.
const PAGE_BUNDLES = [
  {
    name: "home",
    entry: path.join(frontendRoot, "src/app/home/entry.tsx"),
    out: "app.bundle",
  },
  {
    name: "detail",
    entry: path.join(frontendRoot, "src/app/detail/entry.tsx"),
    out: "detail.bundle",
  },
  {
    name: "reader",
    entry: path.join(frontendRoot, "src/app/reader/entry.tsx"),
    out: "reader.bundle",
  },
  // Admin panel（Multi-user mode, administrator）：admin.html → src/app/admin/entry.tsx → dist/admin.bundle.js
  {
    name: "admin",
    entry: path.join(frontendRoot, "src/app/admin/entry.tsx"),
    out: "admin.bundle",
  },
  // Translation and Editing Department Demonstration（Simulated event replay）：editorial.html → src/app/editorial/entry.tsx → dist/editorial.bundle.js
  {
    name: "editorial",
    entry: path.join(frontendRoot, "src/app/editorial/entry.tsx"),
    out: "editorial.bundle",
  },
  // Whiteboard explanation and demonstration（Learning System，Pre-written lecture script）：whiteboard.html → src/app/whiteboard/entry.tsx → dist/whiteboard.bundle.js
  {
    name: "whiteboard",
    entry: path.join(frontendRoot, "src/app/whiteboard/entry.tsx"),
    out: "whiteboard.bundle",
  },
];

// mathjax-full/js/components/version.js Undefined PACKAGE_VERSION At this time
// eval('require') Read package.json —— Browser ESM Directly hit it，This causes all formulas to revert.
// Previously bundle Unified Accounting define Injection PACKAGE_VERSION（Source: mathjax-full of
// package.json Version，Unable to revert 3.2.1），HTML The side doesn't need to be managed anymore.
function resolveMathJaxPackageVersion() {
  try {
    const pkgPath = path.join(
      frontendRoot,
      "node_modules/mathjax-full/package.json",
    );
    const pkg = JSON.parse(fs.readFileSync(pkgPath, "utf8"));
    return typeof pkg.version === "string" ? pkg.version : "3.2.1";
  } catch {
    return "3.2.1";
  }
}

// splitting It is essential,Not an optimization option:packages/reader Use lazy()/Dynamic import()
// Take AI Panel,Markdown Panel and mathjax-full Displayed outside the top screen,Single outfile Build will...
// These dynamics import Go back to the main package for all in-line returns —— Light mathjax-full That's it 1.7MB(Occupied reader
// Package 40%),However, if the document doesn't contain any formulas, then every single line is unused. When enabled, it... reader First screen 4.3MB → 1.2MB,
// The total output remains essentially unchanged,Simply change it to on-demand access.
//
// Each page is built individuallychunk Proceed individually dist/chunks/<Page>/:Three-page combined approval process esbuild Generate across-page
// Shared chunk,detail There are no lazy loading points,However, this resulted in them being dragged into it home Code that can be used by others
// (Actual test +13%)。 After isolation, each page should be divided based on its dependency graph;Repeating across pages React Wait until the consolidated approval is received
// Each has been packaged separately,The isolated state is not worse than the original state.
//
// The name of the entrance is entryPoints of { in, out } Specify,Still, I continued to write dist/<Page>.bundle.js;
// chunk Name-based content hash,Natural cache security,No need stamp。
function bundleOptions({ entry, out }) {
  return {
    entryPoints: [{ in: entry, out }],
    outdir,
    splitting: true,
    chunkNames: `chunks/${out.replace(/\.bundle$/, "")}/[name]-[hash]`,
    bundle: true,
    format: "esm",
    platform: "browser",
    target: ["es2022"],
    // Markstream The chart/Enhancing code block execution optional peers。This product is currently only enabled
    // KaTeX + plain <pre>，Optional modules that have not been installed remain dynamic external，I cannot do it just to please
    // esbuild Successfully parsed and saved the Mermaid/D2/Infographic The entire package is included in the base package.
    external: [
      "@antv/infographic",
      "@terrastruct/d2",
      "mermaid",
      "stream-diffs",
    ],
    jsx: "automatic",
    alias: {
      "@": path.join(frontendRoot, "src"),
    },
    // Workspace package peers resolve through the host's installed dependency tree.
    nodePaths: [path.join(frontendRoot, "node_modules")],
    // Reader Compared to others workspace The package is delivered only through package.json exports Consumption；
    // Do not maintain a second copy within the host build subpath→Source code path mapping.
    plugins: [jsToTsResolvePlugin(), ignoreKatexCssImportPlugin()],
    define: {
      PACKAGE_VERSION: JSON.stringify(resolveMathJaxPackageVersion()),
    },
    loader: {
      ".html": "text",
      ".ts": "ts",
      ".tsx": "tsx",
    },
    minify: !watchMode,
    // When compressing, retain function and class names：React The component stack that throws the error is the only way to determine which component is causing the issue（Troubleshooting in the desktop log #185 These types of problems can be solved using），
    // The downside is that it's larger（2026-11-24）。
    keepNames: true,
    sourcemap: watchMode ? "inline" : false,
    logLevel: "info",
    legalComments: "none",
  };
}

// Just clean JS Product，Keep dist/css/（build:css Write independently；Complete Table of Contents rm It will cause the homepage style to disappear）
// chunks/ The entire reconstruction：chunk Name-based content hash，If not cleared, the old versions will accumulate and become junk.
fs.mkdirSync(outdir, { recursive: true });
for (const page of PAGE_BUNDLES) {
  try {
    fs.rmSync(path.join(outdir, `${page.out}.js`), { force: true });
  } catch {
    // ignore
  }
}
try {
  fs.rmSync(path.join(outdir, "chunks"), { recursive: true, force: true });
} catch {
  // ignore
}

if (watchMode) {
  const contexts = await Promise.all(
    PAGE_BUNDLES.map((page) => context(bundleOptions(page))),
  );
  await Promise.all(contexts.map((ctx) => ctx.watch()));
  console.log(`[watch] Listening...:${PAGE_BUNDLES.map((p) => p.name).join(", ")}(Ctrl+C Exit)`);
} else {
  for (const page of PAGE_BUNDLES) {
    await build(bundleOptions(page));
  }
}
