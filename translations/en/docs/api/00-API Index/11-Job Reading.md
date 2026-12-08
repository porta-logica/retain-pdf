> English translation of [docs/api/00-接口目录/11-任务-阅读.md](../../../../../docs/api/00-接口目录/11-任务-阅读.md). The Chinese original is authoritative.

# Task: Reading

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

10 APIs.  Belongs to the [API Directory](../00-API%20Index.md); see that document for the possible values for "Who can use it", "Responsible party", and "Who is using it".  The prefix `/api/v1` has been omitted from the addresses.

| Method | Address | Who can use it | Responsible | Who is using it | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/jobs/:job_id/reader/regions` | signed | jobs | web, agent | Region information for the reading page (correspondence between original text blocks and translated text); the built-in agent for asking questions on the reading page also reads from here. |  | `reader::get_reader_regions` |
| GET | `/jobs/:job_id/reader/citations` | signed | jobs | web | The source sentences, the boxes on the page and the full translated paragraph that a citation in an AI answer ([[p012-b0003#2]]) resolves to. |  | `reader::get_reader_citations` |
| GET | `/jobs/:job_id/reader/sentences` | signed | jobs | agent | Sentence-split positions for each original text block: the built-in agent and pi use them to number sentences in the "material first" context; the same scheme as book reading via the control tree and citation lookup. |  | `reader::get_reader_sentences` |
| GET | `/jobs/:job_id/reader/metadata` | signed | jobs | web | Metadata for the reading page (number of pages and page size for the original text and translated PDF). |  | `reader::get_reader_metadata` |
| GET | `/jobs/:job_id/reader/layout` | signed | jobs | web | The layout manifest typeset by rpr_fit (HTML pages are drawn from it; when absent, available: false plus the request to typeset it after the fact). |  | `reader::get_reader_layout` |
| GET | `/jobs/:job_id/reader/layout/pages/:page_idx` | signed | jobs | web | The layout of one page (one page of rpr_layout_v1: covers, blocks), with an ETag. |  | `reader::get_reader_layout_page` |
| GET | `/jobs/:job_id/reader/layout/background` | signed | jobs | web | The background PDF for the layout (original pages with the original text removed, containing only pages that have a layout; scanned documents have none). |  | `reader::get_reader_layout_background` |
| GET | `/jobs/:job_id/reader/layout/fonts/:name` | signed | jobs | web | Font subsets used by the layout (woff2, subset per book); the manifest's fonts[].url points to it. |  | `reader::get_reader_layout_font` |
| GET | `/jobs/:job_id/reader/layout/math/:name` | signed | jobs | web | MathJax SVG for formulas in the layout; the svg of a layout formula item points to it. |  | `reader::get_reader_layout_math` |
| GET | `/jobs/:job_id/reader/markdown` | signed | jobs | web | JSON view of the original text in Markdown format (image links have been replaced with absolute URLs). |  | `reader::get_markdown_document` |