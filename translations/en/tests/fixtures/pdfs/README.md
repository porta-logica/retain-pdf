> English translation of [tests/fixtures/pdfs/README.md](../../../../../tests/fixtures/pdfs/README.md). The Chinese original is authoritative.

# Golden PDF Sample Catalog

This section contains actual PDF regression samples for RetainPDF.

These PDFs are used to verify the stability of OCR, translation, and rendering, especially for:

- Editable document PDFs
- Multi-column document PDFs
- PDFs with many formulas
- Scanned image-based PDFs
- PDFs with black background and white text
- Programming/technical manuals
- PDFs with bookmarks

## Placement Rules

PDF files should be placed directly in the current directory.

Suggested filenames:

```text
editable-paper-formula.pdf
scan-image-only.pdf
dark-background.pdf
programming-manual.pdf
bookmarks.pdf
multi-column-paper.pdf
```

Filenames should ideally use only English letters, numbers, hyphens, and underscores. Avoid spaces and Chinese characters.

## Manifest

After adding a PDF, add a row to the `manifest.csv` file to indicate which risks the sample covers.

Field descriptions:

- `id`: Stable sample ID.
- `file`: PDF filename.
- `category`: Sample type.
- `pages`: Approximate number of pages.
- `focus`: Main regression points.
- `notes`: Additional notes.

## Git Conventions

All PDF files listed in the manifest have been committed to Git (most are over 1 MB) and are included in the source code archive ( `ops/release/build_source_archive.py` packages the `tests/fixtures` directory).
The CI system does not read any of the PDFs in this directory; they are only used by the manual scripts below.

Before adding a new sample, consider whether it should be included in the repository. Individual files should ideally be kept under 1 MB, and copyright permissions should be confirmed. PDFs that are not listed in the `manifest.csv` will not be used by any entry points and should not be added.

The `file` fields for the `dark-background`, `programming-manual`, `bookmarks`, and `multi-column-paper` rows in the `manifest.csv` are empty, representing placeholder types. The `--list-samples` command will mark these as unavailable.

## Table Sample

`editable-tables.pdf` (5 pages, approximately 190 KB) is a synthetic English report used to test table translation (set `translation.tables = "translate"` when creating a job).
The content is entirely fictional. The source file is `editable-tables.typ`. After making changes, regenerate it using `typst compile editable-tables.typ editable-tables.pdf`.
The 7 tables cover different scenarios: simple numerical data (Table 1), long sentences in cells (Table 2), a multi-column header with two levels (Table 3), a full-border table with a header spanning the first column (Table 4),
formulas and superscripts/subscripts (Table 5), a wide table with 8 columns (Table 6), and a multi-page table with a repeated header on the continuation page (Table 7, pages 4-5).

## Local Regression Scripts

To run OCR, translation, and rendering completely:

```bash
RETAIN_TRANSLATION_API_KEY=... uv run --project backend \
  python backend/pipeline/devtools/run_golden_flow.py \
  --sample-id editable-paper-formula
```

To list currently available samples:

```bash
uv run --project backend \
  python backend/pipeline/devtools/run_golden_flow.py --list-samples
```

To check only the sample manifest:

```bash
uv run --project backend \
  python backend/pipeline/devtools/run_golden_flow.py --check-manifest
```

To reuse an existing job for checking:

```bash
uv run --project backend python backend/pipeline/devtools/run_golden_flow.py \
  --job-root data/jobs/<job-id> \
  --skip-run
```

The script checks:

- That there are no unresolved items outside the whitelist in the translation diagnostics.
- That the final PDF exists and has the same number of pages as the source PDF.
- That the Typst placement coordinates of the sample items match the top-left corner of the OCR bbox (by default checks `p001-b013`).

## Rendering Speed Benchmark Suite

The 7 samples in the `manifest.csv` file with `focus` containing `background-render` form a rendering benchmark suite, covering 10-166 pages and Chinese/English documents. This is used to regress rendering time and initial success rate:

| id | Pages | Purpose |
|---|---|---|
| navier-stokes-166 | 166 | Large size; p143 failed initial compilation due to CJK commands (CJK pre-screening regression sample) |
| d3cs00837a-69 | 69 | Translation containing `\unicode` escape sequences caused initial compilation failure (unicode pre-screening regression sample) |
| cr5c00021-55 | 55 | Medium-sized rendering speed regression |
| tibetan-plateau-21 | 21 | Small-sized rendering speed regression |
| lda-lithiation-zh-17 | 17 | Chinese document CJK coverage |
| yakubenko-halogen-10 | 10 | Small-sized rendering speed regression |
| babeldoc-10 | 10 | Small-sized rendering speed regression |

The test cases are defined in `backend/pipeline/devtools/render_speed_cases.json` (PDF refers to this directory, translation output refers to each `data/jobs` directory, read-only). To run them all at once:

```bash
PYTHONPATH=backend/pipeline python backend/pipeline/devtools/run_render_speed_bench.py [--cases ID,...]
```

Each case creates a new job directory (without caching, ensuring a cold start comparison). The results are saved to `tmp/render-speed-bench/<stamp>/results.json`. The current baseline is M1 Max, with a cold start time of approximately 30 seconds for a 166-page document.