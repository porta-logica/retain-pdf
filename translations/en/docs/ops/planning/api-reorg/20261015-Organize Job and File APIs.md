> English translation of [docs/ops/planning/api-reorg/20261015-任务与文件接口整理.md](../../../../../../docs/ops/planning/api-reorg/20261015-任务与文件接口整理.md). The Chinese original is authoritative.

# Task and File Interface Organization Plan (Draft)

> Date: 2026-10-15
> Related: [Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md)
> Status: **Plan Finalized** (All undecided items from Section 7 finalized on 2026-10-15). The file export (Section 3) has been implemented and can be found in the `refactor/api-files` branch; all other types of interfaces have not been modified.
> Correction (Implemented on 2026-10-15): The cover, thumbnail, and preview images are generated as JPEGs, and the file names use the `.jpg` extension, not `.png`.
> Scope: The 50 interfaces under `/jobs`, the file interfaces for books (documents), and their old aliases (`/ocr/jobs/*`, `/library/books/:id/cover|thumbnail`). Other interfaces are listed in the appendix at the end of this document and will be organized in the next iteration.
> The number of calls is based on access statistics from a multi-user development environment (2026-10-10 ~ 2026-10-15, primarily used by a single person).
> **0 calls does not necessarily mean no usage:** The links returned by the backend, AI services, command-line interfaces, and desktop applications may all be calling these endpoints. Verify each one before removing the old addresses.

## 1. Rules

1. **Organize into 9 categories based on "what the calling party wants to know"**, with a fixed prefix for each category. The first segment after `/jobs/:id/` must be one of these 9. (Interface list testing will enforce this).
2. **Paths should only contain nouns**, not actions like "download" or "preview". Action-related operations should be placed under the `actions/` directory.
3. **Files belong to the entity they are associated with:** Files related to a book (original text, cover, thumbnail, original page) are located under `/documents/:id`. Files generated as part of a task are located under `/jobs/:id`.
4. **All filenames must be in the format "content.format"**, including the extension. Similar files should be placed in subdirectories. Variants should use query parameters (`?dpi=150`) instead of creating separate addresses. Use `?download=1` to differentiate between browser viewing and downloads.
5. **Use lowercase letters and hyphens** (`side-by-side.pdf`). Underscores are no longer allowed (`normalized_document_json`).

## 2. Task Interfaces: 9 Categories

| Category | Question Answered | Prefix | Count |
|---|---|---|---|
| Task | What tasks are available? How to create one? How to view one? | `/jobs`, `/jobs/:id` | 3 |
| Action | What can be done with it? Perform an action. | `/jobs/:id/actions/…` | 7 |
| Progress | How far along is it (running)? | `/jobs/:id/progress/…` | 4 |
| File | What files have been generated? How to retrieve one? | `/jobs/:id/files/…` | See Section 3 |
| Report | What are the results? | `/jobs/:id/reports/…` | 8 |
| Reading | What information is needed for the reading page? | `/jobs/:id/reader/…` | 3 |
| Translation | View each item individually, manually edit, re-translate an item. | `/jobs/:id/translations/…` | 5 |
| Data | Generic query, retrieve a table by name. | `/jobs/:id/data/…` | 2 |
| AI | Content written by the AI assistant in this book. | `/jobs/:id/ai/…` | 4 |

### 2.1 Task

| Method | New Address | Old Address | Calls in Last 5 Days | Description |
|---|---|---|---|---|
| GET | `/jobs` | N/A | 14 | Task list |
| POST | `/jobs` | N/A | 21 | Create task |
| GET | `/jobs/:id` | N/A | 2556 | Task details |

### 2.2 Action

| Method | New Address | Old Address | Calls in Last 5 Days | Description |
|---|---|---|---|---|
| GET | `/jobs/:id/actions` | `/jobs/:id/stage-actions` | 206 | What actions are possible |
| GET | `/jobs/:id/actions/resume` | `/jobs/:id/resume-plan` | 68 | Where will resuming start |
| POST | `/jobs/:id/actions/cancel` | `/jobs/:id/cancel` | 1 | Cancel |
| POST | `/jobs/:id/actions/rerun` | `/jobs/:id/rerun` | 0 | Rerun the entire task (backend returns a link to this in the task details) |
| POST | `/jobs/:id/actions/resume` | `/jobs/:id/resume` | 4 | Resume from breakpoint |
| POST | `/jobs/:id/actions/retry-stage` | `/jobs/:id/retry-stage` | 7 | Retry a specific stage |
| POST | `/jobs/:id/actions/resolve-ocr-ambiguity` | `/jobs/:id/ocr/resolve-ambiguity` | 0 | User selects the correct option when OCR is uncertain |

### 2.3 Progress

| Method | New Address | Old Address | Calls in Last 5 Days | Description |
|---|---|---|---|---|
| GET | `/jobs/:id/progress/events` | `/jobs/:id/events` | 146 | Event list |
| GET | `/jobs/:id/progress/stream` | `/jobs/:id/live-events` | 0 | Real-time push |
| GET | `/jobs/:id/progress/layout` | `/jobs/:id/live-translation/layout` | 1 | Side-by-side viewing: layout |
| GET | `/jobs/:id/progress/pages/:page` | `/jobs/:id/live-translation/pages/:page_idx` | 0 | Side-by-side viewing: single page |

### 2.4 Report

| Method | New Address | Old Address | Calls in Last 5 Days | Description |
|---|---|---|---|---|
| GET | `/jobs/:id/reports/quality` | `/jobs/:id/quality-summary` | 1 | Quality check card |
| GET | `/jobs/:id/reports/quality/items` | `/jobs/:id/quality-items` | 0 | List of quality issues |
| GET | `/jobs/:id/reports/translation-qa` | `/jobs/:id/translation/qa` | 0 | Translation quality assurance (used by AI assistant and command line) |
| GET | `/jobs/:id/reports/translation` | `/jobs/:id/translation/diagnostics` | 0 | Translation diagnostics |
| GET | `/jobs/:id/reports/layout-fit` | `/jobs/:id/render/fit-report` | 0 | Layout and scaling information |
| GET | `/jobs/:id/reports/refine` | `/jobs/:id/translation/refine-report` | 0 | Refinement report |
| GET | `/jobs/:id/reports/failure` | `/jobs/:id/diagnostics` | 4 | Reason for failure |
| GET | `/jobs/:id/reports/usage` | `/jobs/:id/usage` | 0 | Model usage (currently registered in a backup route file) |

### 2.5 Reading

| Method | New Address | Old Address | Calls in Last 5 Days | Description |
|---|---|---|---|---|
| GET | `/jobs/:id/reader/regions` | N/A | 16 | Reading page region positions |
| GET | `/jobs/:id/reader/metadata` | N/A | 16 | Reading page metadata |
| GET | `/jobs/:id/reader/markdown` | `/jobs/:id/markdown/document` | 0 | JSON view of the original Markdown (image links have been changed to absolute URLs) |

The preview for the original page is moved to the book section (3.2).

### 2.6 Translation

| Method | New Address | Old Address | Calls in Last 5 Days | Description |
|---|---|---|---|---|
| GET | `/jobs/:id/translations` | `/jobs/:id/translation/items` | 0 | List of translation items |
| GET | `/jobs/:id/translations/:item` | `/jobs/:id/translation/items/:item_id` | 0 | A single translation item |
| PATCH | `/jobs/:id/translations/:item` | `/jobs/:id/translation/items/:item_id` | 0 | Manually edit a translation item |
| GET | `/jobs/:id/translations/:item/revisions` | `/jobs/:id/translation/items/:item_id/revisions` | 0 | Revision history |
| POST | `/jobs/:id/translations/:item/replay` | `/jobs/:id/translation/items/:item_id/replay` | 0 | Re-translate an item |

### 2.7 Data

| Method | New Address | Old Address | Calls in Last 5 Days | Description |
|---|---|---|---|---|
| GET | `/jobs/:id/data` | N/A | 0 | What data tables are available? |
| GET | `/jobs/:id/data/:dataset` | N/A | 482 | Query a table by name (fields, filtering, grouping, pagination) |

### 2.8 AI

| Method | New Address | Old Address | Calls in Last 5 Days | Description |
|---|---|---|---|---|
| GET | `/jobs/:id/ai/reading-path` | `/jobs/:id/reading-path` | 0 | Reading path |
| GET | `/jobs/:id/ai/canvas` | `/jobs/:id/canvas` | 0 | Concept map |
| GET | `/jobs/:id/ai/board` | `/jobs/:id/board` | 0 | List of board files |
| GET | `/jobs/:id/ai/board/:name` | `/jobs/:id/board/:name` | 0 | A file in a board |

Files written by the AI assistant are located in `<job>/ai/`. The AI can write to this directory, so only fixed filenames are allowed for reading. **This is not included in the file interface in section 3.**

## 3. Files

### 3.1 Task Files: Organized into Three Groups Based on "Who is Using Them"

| Group | Used By | Multi-user Mode Permissions |
|---|---|---|
| `output/` | Users: Download, view in browser | Website account (own tasks) |
| `pages/` | Interface: Preview image for translation pages | Website account (own tasks) |
| `internal/` | Troubleshooting, developers | **Only administrators** (website accounts can currently download) |

List: `GET /jobs/:id/files`. Returns the list in three groups. Website accounts cannot see the `internal` group.
Retrieve file: `GET /jobs/:id/files/<group>/<filename>`.

#### `output`: Finished Products

| New Address (`/jobs/:id/files/…`) | Content | How it's created | Old Address | Old Filename | Calls in Last 5 Days |
|---|---|---|---|---|---|
| `output/translated.pdf` | Translated PDF | Pipeline output | `/jobs/:id/pdf` | `translated_pdf` | 18 |
| `output/side-by-side.pdf` | Bilingual PDF | Generated on demand, initially slow | `/jobs/:id/pdf/side-by-side` | N/A | 1 |
| `output/translated.docx?dpi=150` | Translated Word document | Generated on demand, one for each DPI | `/jobs/:id/docx` | N/A | 1 |
| `output/ocr.md` | Original Markdown (OCR result, **not the translation**) | Pipeline output | `/jobs/:id/markdown` | `markdown_raw` | 0 |
| `output/ocr.zip` | Original Markdown + images | Packaged on demand | N/A | N/A | See `/artifacts/:key` |
| `output/ocr/images/<path>` | Images referenced in the Markdown | Pipeline output | `/jobs/:id/markdown/images/*path` | `markdown_images_dir` | 0 |
| `output/all.zip` | Packaged finished products | Packaged on demand | `/jobs/:id/download` | N/A | 0 |

#### `pages`: Previews

| New Address (`/jobs/:id/files/…`) | Content | How it's created | Old Address | Calls in Last 5 Days |
|---|---|---|---|---|
| `pages/3.jpg` | Translated page 3 | Generated on demand | `/jobs/:id/preview/pages/3?kind=translated` | 0 |

The preview for the original page is moved to the book section (3.2).

#### `internal`: Intermediate Products (Only for Administrators)

| New Address (`/jobs/:id/files/…`) | Content | Old Filename |
|---|---|---|
| `internal/normalized-document.json` | Normalized document structure | `normalized_document_json` (also has an old address: `/jobs/:id/normalized-document`) |
| `internal/normalization-report.json` | Normalization report | `normalization_report_json` (also has an old address: `/jobs/:id/normalization-report`) |
| `internal/render-config.json` | Rendering configuration | `render_config_json` |
| `internal/translation-manifest.json` | Translation manifest | `translation_manifest_json` |
| `internal/translation-checkpoint.json` | Translation checkpoint | `translation_checkpoint_json` |
| `internal/translation-requests.jsonl` | Translation request log (complete prompt and model response) | `translation_request_journal_jsonl` |
| `internal/translation-diagnostics.json` | Translation diagnostics raw file | `translation_diagnostics_json` |
| `internal/translation-debug-index.json` | Translation debug index | `translation_debug_index_json` |
| `internal/pipeline-summary.json` | Pipeline summary | `pipeline_summary` |
| `internal/events.jsonl` | Raw event log | `events_jsonl` |
| `internal/typst/source.typ` | Rendering source code | `typst_source` |
| `internal/typst/render.pdf` | PDF generated by the rendering engine | `typst_render_pdf` |
| `internal/ocr-provider/result.json` | Raw result from the OCR service | `provider_result_json` |
| `internal/ocr-provider/raw.zip` | Raw file package from the OCR service | `provider_bundle_zip` |

The following are no longer listed in the file list: `job_root`, `provider_raw_dir`, `translations_dir`, `markdown_images_dir`.
These are directories and were not directly downloadable (requests now return 409). The Markdown images can now be retrieved from `output/ocr/images/<path>`.

### 3.2 Book Files

| New Address (`/documents/:id/files/…`) | Content | Old Address | Calls in Last 5 Days |
|---|---|---|---|
| (List) `/documents/:id/files` | What files are available for the book? | N/A | — |
| `source.pdf` | Original PDF | `/documents/:id/source.pdf`; task-related product `source_pdf` | 1 |
| `cover.jpg` | Cover image | `/documents/:id/cover`, `/jobs/:id/cover`, `/library/books/:id/cover` | 0 |
| `thumbnail.jpg` | Thumbnail | `/documents/:id/thumbnail`, `/jobs/:id/thumbnail`, `/library/books/:id/thumbnail` | 31 |
| `pages/3.jpg` | Original page 3 | `/jobs/:id/preview/pages/3?kind=source` | 0 |

### 3.3 Generic Interfaces to be Replaced with New Addresses and Then Removed

| Old Address | Calls in Last 5 Days | Destination |
|---|---|---|
| `/jobs/:id/artifacts` | 335 | `/jobs/:id/files` |
| `/jobs/:id/artifacts-manifest` | 473 | `/jobs/:id/files` |
| `/jobs/:id/artifacts/:artifact_key` | 15 | `/jobs/:id/files/<group>/<filename>`, old filename corresponds to the table above |

## 4. How to Handle Old Addresses

1. After the new addresses are launched, the old addresses are temporarily retained and forwarded to the same code, and marked as "old" in the interface list.
2. Links in the task details and book details (e.g., `build_artifact_links`, action links) are updated to the new addresses.
   Most downloads are based on these links and will automatically follow them; the frontend needs to update its own address construction (reading page, Markdown, board, product list).
3. After confirming that the old addresses are not being used by anyone, they will be removed.
4. Old aliases will also be handled:
   - `/ocr/jobs/*` (10 endpoints, disabled for multi-user): Forward to the corresponding `/jobs/*` new address and delete after confirmation.
   - `/library/books/:id/cover|thumbnail`: Forward to the book's `cover.jpg` and `thumbnail.jpg`.

## 5. Permission Changes (The Only Behavioral Change)

The `internal/` directory has multi-user mode permissions that are only for administrators. This affects the following:

- The "product list" on the task details page in the frontend will list all intermediate products: Website accounts will no longer be able to see these, administrators will not be affected.
- The "normalization document" and "normalization report" items will no longer be displayed in the resource list on the book details page.
- The AI assistant directly reads the task directory on the disk (`retainpdf_ai/blocks.py`) and does not go through these interfaces, so **it is not affected**.

This does not affect single-user mode.

## 6. Code Organization

All files (routing registration, processing functions, business logic) are organized into files based on these 9 categories, with consistent naming:

```
routes/jobs/{lifecycle,actions,progress,files,reports,reader,translations,data,ai}.rs
services/jobs/{lifecycle,actions,progress,files,reports,reader,translations,data,ai}/
```

All file interfaces ultimately call the same function `open(task, filename)`: look up the product registration table by name;
Generated products are handed over to the existing generation functions. If the same product is requested multiple times, it is only generated once.
Code outside of `services/artifacts` no longer directly calls path functions like `resolve_output_pdf`. The script will enforce this.

## 7. Decisions on Undecided Items

All undecided items from 2026-10-15 have been finalized:

- [x] **"Report" and "Data" will not be merged.** "Report" is a fixed format and the frontend directly reads the fields; "Data" is a generic query.
    They will be merged only when all reports can be expressed as "data tables".
- [x] **Only `internal/ocr-provider/result.json` will be kept, and `internal/layout.json` will be removed.** There are 133 tasks locally that have both of these, and the paths are the same (`ocr/paddle_result.json`). The `layout_json` field in the task records will continue to be used internally, but it will no longer appear twice in the file list. All tasks locally use Paddle; the MinerU case will be verified when it is implemented.
- [x] **For tasks not associated with a book, the internal fallback will be retained, but the external address will not be retained.** 140 tasks locally are all associated with a book; the old data cannot be found on the desktop, so the internal fallback "if a book is not found, find the original text by task" will be retained, but the external only has `/documents/:id/files/…`.
- [x] **"What can be done" and "resume plan" will not be merged, only the address will be changed.** Both interfaces are called by the frontend (206 and 68 times in the last 5 days), and only the address will be unified this time, not the return format.

## Appendix: Status of Other Interfaces (To be organized in the next iteration)

There are 187 interfaces in total. This plan covers `/jobs` (50), `/ocr` (10), and the file interfaces for books and bookshelves. The rest are organized by prefix:

| Prefix | Count | Multi-user Mode |
|---|---|---|
| `/documents` | 17 (including 4 file interfaces in this plan) | Website account available (with `agent-versions` disabled) |
| `/ai` | 21 | Disabled |
| `/admin` | 19 | Only for administrators |
| `/internal` | 16 | Disabled (for internal AI services) |
| `/glossaries` | 8 | Website account available |
| `/collections` | 7 | Website account available |
| `/library` | 5 (including 2 file interfaces in this plan) | Website account available |
| `/auth` | 5 | No login required |
| `/credentials` | 5 | Only for administrators |
| `/providers` | 5 | Only for administrators (except `GET /providers/ocr`) |
| `/backups` | 4 | Only for administrators |
| `/sync` | 4 | Only for administrators |
| `/assets` | 2 | Disabled |
| `/fonts` | 2 | Website account available (uploading is only for administrators) |
| `/account`, `/search`, `/translate`, `/uploads`, `/usage` | 1 each | See `backend/api/docs/routes.txt` |
| `/health`, `/ready` | 1 each | No login required |

Complete list (including access policies for each endpoint): `backend/api/docs/routes.txt` (on the `refactor/api-freeze-baseline` branch, to be merged into the main branch).