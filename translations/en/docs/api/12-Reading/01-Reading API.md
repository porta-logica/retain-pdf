> English translation of [docs/api/12-阅读/01-阅读接口.md](../../../../../docs/api/12-阅读/01-阅读接口.md). The Chinese original is authoritative.

# Reading Interface

This section describes the API endpoints used for reading pages (and other reading hosts). This content was merged from `backend/api/docs/api-spec/reader-read-model.md`, `artifacts.md`, and `docs/core/api/index.md` (sections 7 and 8) on 2026-11-24. The structure of the returned data conforms to the contract defined in [`contracts/reader-data.v1.schema.json`](../../../../../contracts/reader-data.v1.schema.json).

Reading hosts should only use the public API endpoints and the structured return format. **Do not** access task directories, relative paths to artifacts, checkpoints, raw results or credentials from the service provider; nor should you handle errors based on `message` text; instead, check `error.code`.

## Which Endpoint to Use

| What is Needed                      | Endpoint                                            | Return Type        | Description                                                                                                                                       |
|------------------------------------|------------------------------------------------------|--------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|
| Current snapshot of a task          | `GET /api/v1/jobs/{job_id}`                          | Task details       | Specify the `job_id` to retrieve the snapshot of that specific task; do not use this endpoint to retrieve snapshots of tasks related to a different book. |
| Artifact links                     | Task details, `artifacts` field                     | `ArtifactLinksView` | See "Artifact Links" below. Use `ready` status and the returned links to determine availability, not filenames.                           |
| File list                           | `GET /api/v1/jobs/{job_id}/files`                      | `JobFilesView`     | See [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md).                                                                                                 |
| Markdown (JSON)                   | `GET /api/v1/jobs/{job_id}/reader/markdown`          | `MarkdownDocumentView`| See below.                                                                                                                                     |
| Raw Markdown, read by paragraph   | `GET /api/v1/jobs/{job_id}/files/output/ocr.md`      | Raw text           | Supports `Range` and `ETag`. See [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md#长-markdown-分段读).                                     |
| Corresponding regions of original and translated text | `GET /api/v1/jobs/{job_id}/reader/regions`        | `ReaderRegionsView` | See below.                                                                                                                                     |
| PDF page count and dimensions     | `GET /api/v1/jobs/{job_id}/reader/metadata`         | `ReaderMetadataView`| See below.                                                                                                                                     |
| Citations in AI answers | `GET /api/v1/jobs/{job_id}/reader/citations?refs=…` | `ReaderCitationsView` | See "Citations" below. |
| Sentence split positions of each original block (for agents) | `GET /api/v1/jobs/{job_id}/reader/sentences` | `ReaderSentencesView` | See "Sentence positions" below. |
| Layout set by the typesetting engine (the HTML page is drawn from it) | `GET /api/v1/jobs/{job_id}/reader/layout`, `…/reader/layout/pages/{page_idx}`, `…/reader/layout/background`, `…/reader/layout/fonts/{name}`, `…/reader/layout/math/{name}` | `ReaderLayoutView`, `ReaderLayoutPage`, background PDF, woff2 fonts, formula SVGs | See below. |
| Side-by-side reading                | `progress/layout`, `progress/pages/{page}`, `progress/stream` |                    | See [Side-by-side reading](../02-Progress%20Events/04-Live%20Translation.md).                                                                                         |

The book itself (original PDF, cover, original page previews) is located at `/documents/{document_id}/files/…`. See [Download Overview](../07-Artifact%20Downloads/01-Download%20Overview.md#书的文件).

## Identity and Coordinates

- `document_id` is the stable identifier for a book in the library; the task history is associated with it. `job_id` refers to a specific task snapshot.
- `item_id` is normalized by the backend: The same `item_id` refers to the same region in the region list, the layout in side-by-side reading, or a snapshot of a page in side-by-side reading.
- For `reader/regions`, `source.page` and `translated.page` **start from 1**. The bounding box is `[x0, y0, x1, y1]` in `pdf_point` units, with the origin at the `top_left` corner.
- For side-by-side reading, `page_idx` **starts from 0**, and the bounding box is also in PDF points, with the origin at the top-left corner. Only convert once at the UI boundary; do not mix these.
- For `reader/metadata`, the dimensions refer to the **visible page** (consistent with PDF.js `scale=1` viewport): the non-empty intersection of CropBox and MediaBox, including inherited page boxes, rotation, and the user unit of the current page. If the crop box is empty or invalid, use the MediaBox. Region coordinates are relative to the top-left corner of the visible page; do not subtract the CropBox offset again, nor scale based on the uncropped MediaBox.

## Regions: `reader/regions`

```json
{
  "items": [
    {
      "item_id": "p001-b0003",
      "source": { "page": 1, "bbox": [59, 176, 304, 445], "unit": "pdf_point", "origin": "top_left", "text": "…" },
      "translated": { "page": 1, "bbox": [59, 176, 304, 445], "unit": "pdf_point", "origin": "top_left", "text": "…" },
      "markdown": "…",
      "region_type": "text",
      "status": "translated",
      "asset_ids": [],
      "asset_urls": [],
      "reading_order": 3,
      "sub_type": "body"
    }
  ]
}
```

- The backend provides normalized original text blocks and published translations, so the reading page does not need to parse OCR or translation artifacts. The frontend uses `item_id` to map the translation to the original text block, and `text` / `markdown` is used directly for copying.
- `items` are sorted by `(source.page, reading_order)`, with only original text blocks interspersed.
- `sub_type`: Normalized document subtype (`body`, `heading`, `title`, `page_number`, `reference_entry`, `figure_caption`, `image_body`, `display_formula`, etc.; values depend on the OCR provider); `heading_level` (1-6) is only present for heading blocks.
- `continuation_group_id`: Used for segments that span blocks and pages during translation. In this case, `translated.text` is the entire segment, while `translated_block_text` is the portion assigned to this block.
- `asset_ids` / `asset_urls`: The image referenced by this block; `asset_urls` refers to `files/output/ocr/images/…`; tasks that reuse OCR are also linked under their own `job_id`.
- Tables (starting 2026-11-22): When a task is created, if `translation.tables` is selected as `translate`, the table agent translates the entire table. In this case, the `translated.text` and `markdown` for this block are the HTML of the entire translated table (`<table>…</table>`), `status` is `translated`; the position remains the same as the original (the `translated.bbox` is the same as `source.bbox`). For tables that have not been translated, or for original tables, or for tables with unreliable structure that were not sent, the value is still `source_only`. The reading endpoint uses the `tables.v1.json` file in the translation directory. The ETag changes after the table is translated.
- Caching (starting 2026-11-03): Responses include a weak ETag (`W/"…"`) and `Cache-Control: private, no-cache`. If you send the previous ETag (`If-None-Match`) and the normalized document, translated files, OCR images, and server version have not changed, you will receive a `304` (Not Modified) without any data. If the task is re-translated or re-identified, the ETag will change. Browsers typically perform this behavior by default with `fetch`. The backend keeps the results of the most recently calculated books in memory. Responses larger than 8KB are still gzipped (see [Response Format](../00-Conventions/01-Response%20Format.md#压缩)).
- `GET /api/v1/jobs/{job_id}/reader/regions/{item_id}` for retrieving a single region has been removed as of 2026-11-14. To retrieve a single region, use `reader/regions`.

To open the reading page and jump to a specific region: `reader.html?job_id={job_id}&page_idx={source.page - 1}&block_id={item_id}`.

## Page Metadata: `reader/metadata`

```json
{
  "source": { "page_count": 533, "pages": [{ "page": 1, "width": 595, "height": 842 }] },
  "translated": { "page_count": 533, "pages": [{ "page": 1, "width": 595, "height": 842 }] }
}
```

Each side can be `null` (if the PDF for that side is not yet available). This information is used only for the overlay layer and does not indicate whether the PDF is accessible.

Regions and metadata are optional overlays. If retrieval fails, the already opened original PDF should not also fail; display an error message and continue reading.

## Citations: `reader/citations`

Since 2026-11-30 (plan [Sentence-precise citations in answers](../../ops/planning/reader-ask/20261130-Accurately%20citing%20the%20source%20of%20each%20sentence.md)). For a citation written in an AI answer,
`[[p012-b0003#2]]` (see [Reader page questions](../16-AI/01-Ask%20Questions%20on%20the%20Reading%20Page.md#回答里的出处)), the frontend uses this endpoint when drawing the floating card to look up those sentences' original text, their position on the page and the translation. Contract
`reader-data.v1`'s `ReaderCitationsView`, `client_name: getReaderCitations`.

```http
GET /api/v1/jobs/{job_id}/reader/citations?refs=p012-b0003%232,p012-b0003%232-4,p013-b0001&v=sentences.v1
```

- `refs`: comma-separated, at most 50; each is `block id` (whole block), `block id#n` (sentence n) or `block id#a-b` (sentences a to b), sentence numbers start at 1. `#` must be encoded as `%23`;
  the surrounding `[[ ]]` may be included or not. Empty, more than 50, unknown `v`, or extra parameters: 400.
- `v`: version of the sentence-splitting rules; if omitted, the current `sentences.v1`.
- Block id doesn't exist, sentence number out of range, malformed: that item is `found: false`, with only `ref` and `translated_range: null` left among its fields; **no error**.

```json
{
  "version": "sentences.v1",
  "citations": [{
    "ref": "p012-b0003#2",
    "found": true,
    "item_id": "p012-b0003",
    "sentences": [2, 2],
    "sentence_count": 3,
    "page": 12,
    "block_bbox": [72.0, 140.2, 540.1, 260.8],
    "sentence_boxes": [[310.6, 180.1, 540.1, 192.4], [72.0, 194.0, 310.6, 206.3]],
    "box_precision": "line_estimate",
    "source_text": "整段原文",
    "source_range": [58, 131],
    "sentence_text": "第 2 句原文",
    "translated_text": "整段译文",
    "translated_range": [40, 77],
    "translated_page": 12
  }]
}
```

(Placeholder values: `整段原文` = whole original paragraph, `第 2 句原文` = original text of sentence 2, `整段译文` = whole translated paragraph.)

- **Original**: `source_text` is the `source.text` of that item in `reader/regions` with leading and trailing whitespace stripped, the same text the AI read.
  `source_range` is `[start, end)` of those sentences, **in UTF-16 code units** (JS string indices; characters like 𝑥 take two).
- **Boxes**: `sentence_boxes` are on the original page (PDF points, top-left origin, as in `reader/regions`); `box_precision` has three values:
  - `line`: the sentences exactly fill some lines; the boxes of those lines are given.
  - `line_estimate`: some lines are only partly covered; the horizontal extent is cut proportionally by character count.
  - `block`: no reliable lines available (the normalized document has no lines, the lines' characters joined don't match the original text, or line boxes extend outside the block box); the whole block's box is given.
  If the PDF has a text layer, searching for `sentence_text` in the text layer can draw more precisely.
- **Translation**: `translated_text` is the whole translated paragraph (for paragraphs spanning blocks, this block's portion is used if there is one). `translated_range` corresponds to those sentences:
  - whole-block citation: the whole paragraph;
  - citing one or a few sentences: the translation is split by the same rules; if it has as many sentences as the original, the corresponding range is given, otherwise `null` (the frontend shows the whole paragraph rather than forcing a match);
  - no translation: `null`, and `translated_text` and `translated_page` are absent.
- **Sentence splitting**: in one place only (the jobs package's `reader/sentences.rs`); the `⟨n⟩` marks the control tree adds when reading the book and the lookups here use the same rules, described at the top of that file.
  Changing the rules means a new version; old answers are looked up by `v`.

## Sentence positions: `reader/sentences`

Since 2026-11-30. For agents only (registered `by(agent)`, not used by the frontend): the built-in agent and pi mark the original text with `⟨n⟩` in the 「材料先给」 ("material first") context,
using the same sentence splitting as the control tree's book reading and `reader/citations` (the jobs package's `reader/sentences.rs`); clients don't split themselves.

```json
{ "version": "sentences.v1", "items": { "p012-b0003": [[0, 58], [59, 131], [132, 170]] } }
```

- Keys are block ids; values are each sentence's `[start, end)` in the original text (the `source.text` of that item in `reader/regions`, leading and trailing whitespace stripped), **in Unicode characters (code points)**
  (Python string indices; in JS use `Array.from(text)` first — different from the UTF-16 of `reader/citations`).
- Only blocks with two or more sentences are listed (single-sentence blocks aren't marked). Formula, table, figure and code blocks are listed too; whether to mark them is up to the client based on block type (these are cited as whole blocks and not marked).

## Typesetting engine layout: `reader/layout`

Added 2026-11-28. The translated PDF is typeset by the rpr_fit typesetting engine: the engine first writes a layout (`rpr_layout_v1`), and the overlay is drawn only from it.
The reading page's HTML page uses the original page as the base and places the text at the same positions according to this layout, so it looks the same as the translated PDF, while every character is DOM that can be animated and selected.

**Manifest** `GET /api/v1/jobs/{job_id}/reader/layout` → `ReaderLayoutView`:

| Field | Description |
|---|---|
| `available` | Whether there is a layout |
| `reason` | Why there isn't one; `null` when there is a layout. `no_translated_pdf` no translated PDF yet; `not_engine_route` this run was typeset by Typst; `unsupported_render` settings the engine can't typeset (side-by-side two columns, font other than Source Han Serif); `merged_reading` virtual job of merged reading; `not_kept` typeset by the engine but the layout wasn't kept (jobs before 2026-11-28, or this run fell back to Typst); `backfill_queued` the old book is queued for automatic re-typesetting (see "Automatic backfill for old books" below); `job_active` the job is queued or running (e.g. being re-typeset); check again when it finishes. Values may be added later; treat unknown ones as `not_kept` |
| `schema` | Layout format, currently `rpr_layout_v1` |
| `engine_version`, `engine_commit` | Version and commit of the engine that produced this layout |
| `page_count`, `pages[]` | Pages with a layout: `{index, width, height, etag, blocks, tables, url}` (`tables` is how many tables this page has). `index` is the original page number, **starting from 0**; pages without a translation (full-page images, untranslated references) are not included and are drawn as the original page |
| `background` | Background `{url, pages}`: the base of the translated PDF, i.e. the original pages with the original text removed (things like the original English headings are already deleted here; the layout draws no white blocks for them). Only contains the pages in `pages`; page n of the background is original page `pages[n]`. `url` is a PDF and supports `Range`. `null` when the render source is the original itself (scans, text not removed); then use the original page as the base |
| `fonts[]` | Fonts for drawing text `{key, family, weight, url}`: the same files the engine uses to draw the PDF, subset to the characters this book uses and converted to woff2. Exception: since 2026-11-28 the translated PDF's body text uses the one-step-lighter `RetainPDFSerifSC-W300` (PDF viewers draw text bolder); for this `key` the regular weight is given (`family` Source Han Serif, `weight` 400), so the HTML page keeps the regular weight while character positions are laid out with the light weight's widths; Latin letters can be off by a fraction of a pixel. The main font comes first; use this order as the font stack. A glyph cluster's `font` in the layout is a `key` here. `url` carries `?v=`, which changes on re-render, so it can be cached long. Empty when the backend has no fontTools installed (pipeline extra `reader-fonts`) |
| `features` | Extra items in the pages (layouts stored since 2026-11-28): `erase` the original text to erase, which removes the need to download the background; `tables` tables. An empty array means an older stored layout: use the background as before, and tables are the original. Values may be added later |
| `generate` | When re-typesetting is possible, the request `{method, url, body}`; send it as is: re-renders this job in place (`actions/retry-stage`, `stage=render`, `create_new_job=false`; the first version on 2026-11-28 missed `create_new_job`, and sending it created a new job), no model calls, no cost; when it finishes this job's manifest has a layout. If the job was originally on the Typst route, `body` also carries `overrides.render.engine = "rpr_fit"`. `null` for running jobs and cases that can't be backfilled |

No layout is not an error; it still returns 200.

**When there is a layout**: since 2026-11-28, every engine typesetting run keeps the layout, background, fonts and formula images, including new jobs, re-renders and re-typesetting after editing translations.
The following never have one, with `reason` stating why:
- Typst route (`not_engine_route`): the job chose Typst, or was typeset when Typst was the default before 2026-11-02. Typst doesn't go through the engine and has no such layout.
  `generate` backfills by switching engines; the translated PDF will change noticeably, so it isn't backfilled automatically.
- Settings the engine can't typeset (`unsupported_render`): side-by-side two columns, or a font other than Source Han Serif (the engine only has Source Han Serif's width tables).
- Merged reading (`merged_reading`).
- The engine failed this time and fell back to Typst: `not_kept`; one re-typesetting usually yields one; the reason is in the job's `pipeline_summary.render_engine.fallback_reason`.

**Automatic backfill for old books** (decided by the user 2026-11-28): when the manifest finds the book was typeset by the engine, the layout wasn't kept (`not_kept`), and it can be backfilled, the backend registers automatic re-typesetting
and returns `backfill_queued` without `generate`.
- In the background one book at a time is re-rendered in place (no model calls, no cost); once running it is `job_active`, and when done the manifest has a layout. Meanwhile the reading page draws from OCR boxes and asks the manifest again a little later.
- Each book is tried automatically only once within this backend process: if there is still no layout after backfilling, it returns `not_kept` and `generate`, left for the button.
- Backfill all old books on this machine at once: `python3 ops/development/backfill_reader_layout.py` (`--limit N` to backfill a few first, `--include-typst` to also switch Typst-typeset ones to the engine).

**One page** `GET /api/v1/jobs/{job_id}/reader/layout/pages/{page_idx}` → `ReaderLayoutPage`, exactly the page as the engine wrote it:

```text
{ index, width, height,
  erase: [{ rect: [x0, y0, x1, y1], fill: [r, g, b] }],                // drawn first when the original page is the base: original text erased
  covers: [{ block, rect: [x0, y0, x1, y1], fill: [r, g, b] }],        // covers the original text
  tables: [{ id, cover: { rect, fill }, rules: [{ rect, fill }], blocks: [<same as the blocks below>] }],
  blocks: [{ id, fontSize, weight: "regular" | "bold", color: [r, g, b],
    lines: [{ text, x, baseline, width, justified,
      items: [{ x, t, font } | { x, t, mode: "dflt", font } | { x, tex, display, w, h, d, svg }] }] }] }
```

- Coordinates are in pt, origin at the top-left of the page, y downward (same as OCR boxes); color components are 0–1.
- `covers` are drawn first. `fill` is the estimated original page background color of this block; failing that the page's background color, failing that white; on colored backgrounds it is an approximation, not per-pixel.
- Block `id` uses the same scheme as `reader/regions`' `item_id` (normalized to `p001-b0002`); each piece of a paragraph continued across pages or columns is its own block.
- Glyph clusters `{x, t}` are drawn on this line's baseline; `mode: "dflt"` is a run of only punctuation and digits, shaped as Western text. A formula `{x, tex, display, w, h, d}`'s
  box is measured in ems of the font size: width `w`, `h` above the baseline, `d` below. A line's `text` is only for reading and searching (formulas written as `$...$`); what is drawn is `items`.
- Drawing order (when the manifest's `features` has `erase` and `tables`, use only the original PDF): original page → `erase` → `covers` → each table's `cover`, `rules` →
  body and table text. Older stored layouts (`features` empty): background (`background`, or the original page if there is none) → `covers` → text; tables are the original.
- `erase` (since 2026-11-28 the reading page only loads the original PDF): original text removed before rendering that isn't under `covers`, e.g. the English subheading "INTRODUCTION", one box per line;
  `fill` takes the most common color of that area of the background. The backend derives it by comparing the original page and the background line by line (the line's text is gone in the background and the pixels changed); the original page drawn with `erase` and `covers`
  and the background drawn with `covers` match pixel for pixel (in the 10-page JACS book, only one page differed by 3 pixels). On colored or gradient backgrounds it is an approximate color. The background is still generated; with `erase` it needn't be downloaded.
- `tables`: table translations (overlaid onto the translated PDF by `rpr-table` in a separate pass after the body is typeset, `render/output/tables/`). `cover` covers the original table's text and lines:
  the original table's box expanded by 2pt, with `fill` taking the most common color of that area of the original page (images inside the original table are covered too, while the translated PDF keeps them; rare); `rules` are the newly drawn table lines
  (thin, solid rectangles); `blocks` are drawn like body blocks, with `id` being `<table block id>:r<row>c<column>`; formulas in cells also have `svg`. Only tables where the body was typeset and
  the table fit into the original table box appear here; tables that didn't fit are the original table in the translated PDF as well and aren't here. Pages with only tables and no body layout also appear in `pages` (`blocks: 0`).
- For blocks whose formulas failed checking and were reverted to the original, the background has that area covered back with the original, as in the translated PDF; when the original page is the base, that area is already the original and needs nothing.
- A glyph cluster's `font` is a manifest `fonts[].key`: the font that draws it; `mode: "dflt"` runs and fallback fonts the engine used for missing glyphs are stated too, so the frontend needn't guess.
- A formula's `svg` looks like `math/<16 hex digits>.svg`; fetch `GET /api/v1/jobs/{job_id}/reader/layout/math/<16 hex digits>.svg` (`image/svg+xml`, long cache);
  the color is `currentColor`; place it according to the box `w/h/d`. It is the same MathJax output as the formulas in the PDF.
- Engine-typeset layouts from before 2026-11-28 have no `font` or `svg`, and the manifest's `fonts` is empty too: one re-typesetting (`generate`) adds them. Those without `erase` or `tables`
  (manifest `features` empty) likewise get them after one re-typesetting.
- In future, fields will only be added; old fields won't change.
- Carries a weak ETag, equal to this page's `etag` in the manifest; with a matching `If-None-Match` it returns 304. After re-rendering the whole layout is replaced and the ETag changes. 404 if the page doesn't exist.

The layout is stored next to the translated PDF (written during rendering, `render/output/rpr_fit/reader_layout.py`) and read only through these two endpoints. During re-rendering the previous PDF is moved aside,
so the manifest returns `available: false` (`reason` is `no_translated_pdf`); when it finishes there is a new one. Meanwhile fall back to drawing from OCR boxes.

## Markdown JSON View: `reader/markdown`

Used for reading and preview. Returns the published Markdown, with local `images/...` links replaced with absolute URLs, along with a list of images:

```json
{
  "job_id": "20260327190500-ef3456",
  "ready": true,
  "content": "# title … (published Markdown as is, images are relative paths images/page-1/imgs/chart.png)",
  "content_with_absolute_image_urls": "# title\n\n![Image](http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/page-1/imgs/chart.png)\n",
  "markdown_path": "/api/v1/jobs/20260327190500-ef3456/reader/markdown",
  "markdown_url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/reader/markdown",
  "raw_path": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr.md",
  "raw_url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/ocr.md",
  "images_base_path": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/",
  "images_base_url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/",
  "images": [
    {
      "path": "images/page-1/imgs/chart.png",
      "url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/page-1/imgs/chart.png",
      "content_type": "image/png",
      "size_bytes": 12345
    }
  ]
}
```

If the Markdown is not yet published, you will receive a `404` error with `error.details.reason = "not_ready"` (`markdown not ready`); a standard `404` error is returned if the task does not exist. The original file is `files/output/ocr.md`, and images are located at `files/output/ocr/images/{path}`. The old `GET /jobs/{job_id}/markdown` and `/markdown/document` endpoints were removed on 2026-10-18.

## Artifact Links: Task Details `artifacts`

The `artifacts` field ( `ArtifactLinksView`) in the task details provides a structured link for the frontend, and does not expose local paths; the `render_config_json` key contains the snapshot of the rendering configuration. The standalone `GET /jobs/{job_id}/artifacts` endpoint was removed on 2026-10-18; use `GET /jobs/{job_id}/files` for the file list.

```json
{
  "pdf_ready": true,
  "markdown_ready": true,
  "bundle_ready": true,
  "pdf_url": "/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf",
  "markdown_url": "/api/v1/jobs/20260327190500-ef3456/reader/markdown",
  "markdown_images_base_url": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/",
  "bundle_url": "/api/v1/jobs/20260327190500-ef3456/files/output/all.zip?download=1",
  "actions": {
    "open_job": {"enabled": true, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456", "url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456"},
    "open_artifacts": {"enabled": true, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456/files", "url": "…"},
    "download_pdf": {"enabled": true, "method": "GET", "path": "/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf", "url": "…"}
  },
  "pdf": {
    "ready": true,
    "path": "/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf",
    "url": "http://127.0.0.1:41000/api/v1/jobs/20260327190500-ef3456/files/output/translated.pdf",
    "method": "GET",
    "content_type": "application/pdf",
    "file_name": "paper-translated.pdf",
    "size_bytes": 1048576
  },
  "markdown": {
    "ready": true,
    "json_path": "/api/v1/jobs/20260327190500-ef3456/reader/markdown",
    "raw_path": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr.md",
    "images_base_path": "/api/v1/jobs/20260327190500-ef3456/files/output/ocr/images/",
    "file_name": "full.md",
    "size_bytes": 18234
  },
  "bundle": {
    "ready": true,
    "path": "/api/v1/jobs/20260327190500-ef3456/files/output/all.zip?download=1",
    "method": "GET",
    "content_type": "application/zip",
    "file_name": "20260327190500-ef3456.zip",
    "size_bytes": null
  }
}
```

`actions` also includes `cancel`, `open_markdown`, `open_markdown_raw`, and `download_bundle`; `markdown` and `bundle` also have corresponding `*_url` values, which are omitted above.
The frontend reads the button status from `actions.*.enabled`, `artifacts.*.ready`, `artifacts_display[].ready`, and the `ready` status of each item in `/files`.

## Deprecated

The reading question answering endpoints (`/api/v1/ai/ask`, sessions, and public document operations) were removed on 2026-11-03 along with RetainPDF's own AI service.