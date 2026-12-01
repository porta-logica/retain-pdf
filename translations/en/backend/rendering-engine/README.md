> English translation of [backend/rendering-engine/README.md](../../../../../backend/rendering-engine/README.md). The Chinese original is authoritative.

# rpr Layout Engine (render.engine = "rpr_fit")

The `engine/` directory is a **copy** of the files from [retain-pdf-rendering](https://github.com/wxyhgk/retain-pdf-rendering) (MIT),
pinned to the commit specified in `UPSTREAM`. It does not rely on npm git dependencies or submodules: building Docker images and desktop packages cannot depend on connecting to GitHub.

| File | Description |
| --- | --- |
| `engine/` | Minimal set of engine source code (`bin/rpr-retain.js`, `bin/rpr-fit.js`, `bin/rpr-table.js` (table layout: re-renders tables according to the original boxes, the `render/output/tables` is used), `bin/rpr-math-check.js` (formula check service, uses `backend/math`'s `retainpdf_math` to determine if the translated formula can be rendered), `src/`, `data/fonts` (width tables and fallback fonts; the Source Han Serif uses the version in `resources/fonts` of this repository, and `sync.sh` does not copy it), `package.json`, `LICENSE`) and `COMMIT` |
| `package.json` / `package-lock.json` | Runtime npm dependencies: `mathjax-full` (locked to 3.2.1, for formulas) and `fontkit` (locked to 2.0.4, used to embed and format fonts when the engine directly writes PDF) |
| `UPSTREAM` | Source repository, reference, commit hash, synchronization time |
| `sync.sh` | Re-copies the `engine/` directory from the engine repository, starting from the specified commit |

**Do not directly modify files in the `engine/` directory.** Instead, modify the engine repository and then use `./sync.sh <commit>` to synchronize the changes.

## Development Environment

Requires Node ≥ 22.8. The engine itself writes PDF files and does not require Typst (only uses Typst 0.15.1 when `RETAIN_RPR_ENGINE_OUTPUT=typst` is set for comparison).

```sh
cd backend/rendering-engine
npm ci --omit=dev --ignore-scripts   # Installs mathjax-full and fontkit into ./node_modules (which is ignored by git)
```

If these dependencies are not installed, the engine will fall back to Typst (`pipeline_summary.render_engine.fallback_reason = engine_dependencies_missing`), but the task will not fail.

To synchronize a new version of the engine:

```sh
backend/rendering-engine/sync.sh                      # By default, synchronizes from the main branch of ~/Code/retain-pdf-rendering
backend/rendering-engine/sync.sh <ref> <engine repository path>
```

## Finding it in the Python Code

See `backend/pipeline/retainpdf_pipeline/render/output/rpr/engine_cli.py`:

- Engine directory: `RETAIN_RPR_ENGINE_DIR` (defaults to the current directory in the repository if not set)
- Node: `RETAINPDF_NODE_BIN` (points to the Electron executable for the desktop environment, and should be used with `ELECTRON_RUN_AS_NODE=1`) → `node` in the PATH
- Fonts: The directory is the same as the Typst path (`RETAIN_PDF_TYPST_FONT_DIRS`, including the Source Han Serif in `resources/fonts`), and is passed to the engine using `--font-path`
- Output: By default, `--output pdf` (the engine directly writes to a PDF file). Using `RETAIN_RPR_ENGINE_OUTPUT=typst` will switch to the engine's Typst output (requires `TYPST_BIN` in the PATH), which is only used for comparison.

During packaging, both the Docker image (`ops/deployment/docker/backend/Dockerfile.app` at the `rprengine` stage, copied to `/app/services/rendering-engine`) and the desktop application (`frontend/desktop/scripts/prepare-app.mjs`, copied to `app/backend/rendering-engine`) remove unnecessary files from `mathjax-full`, specifically the `es5/`, `ts/`, and `components/` directories.

## CLI Contract

```
node engine/bin/rpr-fit.js --input in.json --out-dir DIR [--output pdf|typst] [--typst BIN] [--font-path DIR]...
```

Input: `rpr_fit_input_v1`, Output: `DIR/overlay.pdf` + `DIR/report.json` (`rpr_fit_report_v1`). `bin/rpr-retain.js` (`rpr_retain_input_v1`, for retain-pdf fixed font sizes) is also in the engine package, but is no longer called by retain-pdf since 2026-11-02.
See the "retain-pdf Integration (CLI)" section in the engine repository's README for more details.
Exit code 0 indicates success; 2 indicates input error; 1 indicates other errors, with the error message in `stderr` in the format `{"error": "..."}`.

## Debugging: layout.json

When the engine directly writes PDF files, a `layout.json` file (schema `rpr_layout_v1`) is written in the output directory (for `rpr-fit`: `rendered/typst/rpr-fit-engine/out/`, for `rpr`: `rendered/typst/rpr-engine/out/`). This file contains the layout information used to generate the PDF. It records each line of text, the baseline, the x-coordinate and text for each glyph cluster, the LaTeX and bounding box for each formula, with coordinates in points (pt), with the origin at the top-left corner, and y increasing downwards (same coordinate system as OCR boxes).
You can view, compare, or manually modify this file and then regenerate the PDF:

```bash
node engine/bin/rpr-layout-pdf.js --layout <out>/layout.json --out /tmp/overlay.pdf --font-path resources/fonts
```

Regenerating the file will produce a PDF with identical byte values. The regenerated file is an overlay; to view the final result, overlay it on top of the base image (for `rpr-fit`: `rpr-fit-base.pdf`).