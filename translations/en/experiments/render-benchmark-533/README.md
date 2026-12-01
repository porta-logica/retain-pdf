> English translation of [experiments/render-benchmark-533/README.md](../../../../../experiments/render-benchmark-533/README.md). The Chinese original is authoritative.

# RetainPDF 533-Page Rendering Benchmark

This document describes a real-world job (`20260514183142-dec42e`) that has been abstracted into a reproducible benchmark for large document rendering.

This is not a toy problem. The sample comes from a real 533-page scientific book PDF, and includes body text, headings, footnotes, figure captions, inline formulas, in-line formulas, complex PDF backgrounds, Typst overlays, and PDF merging. This benchmark is used to measure the performance of real-world document translation and rendering algorithms, rather than isolated function performance.

## What to Optimize

*   **Layout Strategies:** Font, line spacing, bounding boxes, visual density, and strategies for body text, headings, and footnotes/figure captions.
*   **Typst Source Builder:** Speed and structure of generating `.typ` files from translation JSON.
*   **Typst Compilation:** Compilation time for a fixed `.typ` input.
*   **Source Preparation:** Bounding box text stripping, preheating, and background PDF preparation.
*   **PDF Overlay:** Overlay merging and saving.
*   **End-to-End Render-Only Performance:** Overall rendering speed.

## Current Baseline

On the current development machine, the following warm benchmark results have been observed:

```text
case: quantum_chem_533
pages: 533
render elapsed: 20.66s
overlay diagnostics total: 18.94s
payload prepare: 3.08s
Typst source prepare: 7.36s
Typst compile: 6.18s
PDF merge: 2.13s
source cleanup: 0.00s
```

Compiling the exported Typst case separately:

```text
Typst compile only: 6.28s
```

These numbers are not final targets, but rather a reference baseline for the current code and machine.

## One-Minute Workflow

If you have the source job locally:

```bash
python3 experiments/render-benchmark-533/scripts/materialize.py --overwrite
python3 experiments/render-benchmark-533/scripts/check_env.py
python3 experiments/render-benchmark-533/scripts/run_render_benchmark.py --run-id my-run --overwrite
```

To view the results:

```bash
cat experiments/render-benchmark-533/runs/my-run/report.json
```

To export and test Typst separately:

```bash
python3 experiments/render-benchmark-533/scripts/export_typst_case.py --run-id my-run --overwrite
python3 experiments/render-benchmark-533/scripts/compile_typst_case.py --typst-case my-run --run-id compile-1 --overwrite
```

## Data Requirements

You cannot run this 533-page benchmark simply by cloning the code.

This is because the benchmark depends on the real PDF, OCR JSON, translation JSON, and preheated artifacts. These data sets are large, and the original PDF may involve distribution licenses, so they are not included directly in the code repository by default.

To run the benchmark, you need to meet one of the following conditions:

1.  Have the source job locally:

    ```text
    data/jobs/20260514183142-dec42e/
    ```

2.  Or obtain the benchmark data package and unzip it into:

    ```text
    experiments/render-benchmark-533/case-data/quantum_chem_533/job/
    ```

The source job primarily uses the following directories:

```text
source/
translated/
ocr/normalized/
specs/
artifacts/render_prewarm/
```

The `translated/` directory is approximately 54MB, `ocr/normalized/` is approximately 87MB, `source/` is approximately 10MB, and `artifacts/render_prewarm/` is approximately 11MB. The complete source job will be larger.

## Environment Requirements

Recommended environment:

*   Linux x86\_64
*   Python 3.10+
*   RetainPDF repository source code
*   Backend Python dependencies installed
*   Typst CLI installed
*   PyMuPDF / `fitz` importable
*   A suitable Chinese font (currently, `Source Han Serif SC` is the default)

Quick check:

```bash
python3 experiments/render-benchmark-533/scripts/check_env.py
```

Example on the current development machine:

```text
Python 3.10.12
Typst 0.14.2
PyMuPDF OK
```

Notes:

*   For render-only mode, you do not need the OCR API or translation API.
*   If the Typst compilation fails and triggers an LLM repair fallback, it may read the `RETAIN_TRANSLATION_API_KEY`.
*   When running a public competition, it is recommended to disable network fallbacks or specify that any fallback trigger results in a failed run to avoid incomparable results.
*   For external participants, it is best to provide a Docker image or installation script, as font and Typst versions can affect the results.

## Directory Structure

```text
experiments/render-benchmark-533/
  case.json                  # Case metadata, hash, reference baseline
  README.md
  scripts/
    materialize.py           # Generates a local case-data from the source job
    check_env.py             # Checks dependencies and case data
    run_render_benchmark.py  # Runs the complete render-only benchmark
    export_typst_case.py     # Exports the Typst artifacts from a run
    compile_typst_case.py    # Compiles the exported Typst source
  case-data/                 # Local artifacts (default git ignore)
  runs/                      # Outputs from each complete benchmark (default git ignore)
  typst-cases/               # Exported Typst sub-benchmarks (default git ignore)
```

## Data Preparation

Materialize from the source job:

```bash
python3 experiments/render-benchmark-533/scripts/materialize.py
```

Overwrite an existing case:

```bash
python3 experiments/render-benchmark-533/scripts/materialize.py --overwrite
```

Output:

```text
experiments/render-benchmark-533/case-data/quantum_chem_533/job/
```

The script attempts to use hard links by default to avoid redundant disk usage; if the file system does not support hard links, it falls back to copying.

The script also rewrites the source PDF paths and mtime fingerprints in `artifacts/render_prewarm/render_source_prewarm_manifest.json`. Otherwise, the preheating in an isolated run will miss, and the warm benchmark will degrade to a cold benchmark.

## Running the Complete Benchmark

Run by default:

```bash
python3 experiments/render-benchmark-533/scripts/run_render_benchmark.py
```

Specify a run ID:

```bash
python3 experiments/render-benchmark-533/scripts/run_render_benchmark.py --run-id my-test --overwrite
```

With cProfile:

```bash
python3 experiments/render-benchmark-533/scripts/run_render_benchmark.py --run-id prof-1 --profile
```

Each run creates an isolated directory:

```text
experiments/render-benchmark-533/runs/<run_id>/
```

Core output:

```text
runs/<run_id>/report.json
runs/<run_id>/render.stdout.log
runs/<run_id>/render.stderr.log
runs/<run_id>/job/rendered/*.pdf
```

`report.json` contains:

*   `success`
*   `wall_seconds`
*   `render_elapsed_seconds`
*   `effective_render_mode`
*   `pages_processed`
*   `render_diagnostics`
*   Output PDF path
*   stdout/stderr path
*   Input hash
*   Actual command executed

## Viewing Key Timing Information

You can use the following command:

```python
python3 - <<'PY'
import json
from pathlib import Path

report = json.loads(Path("experiments/render-benchmark-533/runs/my-test/report.json").read_text())
diag = report["render_diagnostics"]
print("success:", report["success"])
print("wall:", report["wall_seconds"])
print("render:", report["render_elapsed_seconds"])
print("prepare:", diag.get("payload_prepare_elapsed_seconds"))
print("typst source:", diag.get("typst_source_prepare_elapsed_seconds"))
print("typst compile:", diag.get("compile_elapsed_seconds"))
print("merge:", diag.get("overlay_merge_elapsed_seconds"))
print("source cleanup:", diag.get("source_cleanup_elapsed_seconds"))
PY
```

## Testing Typst Separately

The complete render benchmark includes source preparation, layout, Typst source generation, Typst compilation, PDF overlay merging, and saving. If you only want to study Typst compilation, you can export the Typst case.

Export from a complete run:

```bash
python3 experiments/render-benchmark-533/scripts/export_typst_case.py --run-id my-test --overwrite
```

Export directory:

```text
experiments/render-benchmark-533/typst-cases/my-test/
```

Contents:

```text
book-overlay.typ
book-overlay.typ.prebuilt
book-overlay.pdf
typst-case.json
source-run-report.json
```

Compile only Typst:

```bash
python3 experiments/render-benchmark-533/scripts/compile_typst_case.py \
  --typst-case my-test \
  --run-id compile-1 \
  --overwrite
```

Output:

```text
typst-cases/my-test/compile-runs/compile-1/compile-report.json
typst-cases/my-test/compile-runs/compile-1/book-overlay.pdf
typst-cases/my-test/compile-runs/compile-1/typst.stderr.log
```

This process does not re-run OCR, translation, source preparation, layout, or PDF merging; it only tests the Typst CLI compilation with a fixed `.typ` input.

## Warm vs. Cold

The complete benchmark currently runs in a warm-ish mode by default:

*   It copies `artifacts/render_prewarm/`.
*   It automatically corrects the source PDF fingerprints in the prewarm manifest.
*   Source, bbox-text stripped PDF, and payload preheating can be hit.

To test in cold mode, you can delete the following from the run job:

```text
artifacts/render_prewarm/
```

It is recommended to make cold/warm an explicit parameter in the future, such as:

```bash
--mode warm
--mode cold
```

## Scoring Recommendations

Do not rank solely by speed. Focusing only on speed encourages shortcuts, sacrifices quality, and skips complex pages.

Recommended rules:

1.  A PDF must be successfully generated.
2.  It must pass a quality threshold.
3.  Only after passing the quality threshold should it be ranked by time.

Quality thresholds should be gradually added:

*   Text overflow
*   Text overlap
*   Inline formula protection
*   Font size jumps
*   Page visual density
*   PDF file size
*   Sample page screenshot diff
*   Manual review of sample pages

For the first version, you can start with a hard threshold:

```text
success == true
pages_processed == 533
output_pdf exists
Typst compile did not have a fatal error
```

Then, expand to visual quality scoring.

## Publishing Data Package Recommendations

If you want to provide it to external algorithm developers, it is recommended to publish two packages:

1.  Lightweight package: Contains only `typst-cases/<case>/`, for Typst source/compile optimization.
2.  Complete package: Contains `case-data/quantum_chem_533/job/`, for complete render-only optimization.

The complete package should include:

```text
source/
translated/
ocr/normalized/
specs/
artifacts/render_prewarm/
case.json
README.md
scripts/
```

It is not recommended to publish the complete `data/jobs/<job_id>/` because it contains a large number of logs, historical artifacts, and debugging files, which will make the benchmark input less clean.

## Current Limitations

*   There is currently no automatic visual quality scoring.
*   Cold/warm is not an explicit parameter.
*   The current benchmark depends on the backend code of this repository and is not an independent Python package.
*   The absolute time is currently affected by the font, Typst version, and system environment.
*   Whether the real PDF can be publicly distributed needs to be confirmed separately.