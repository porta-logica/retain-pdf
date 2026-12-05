> English translation of [docs/api/00-接口目录/11-任务-阅读.md](../../../../../docs/api/00-接口目录/11-任务-阅读.md). The Chinese original is authoritative.

# Task: Reading

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

3 APIs.  Belongs to the [API Directory](../00-API%20Index.md); see that document for the possible values for "Who can use it", "Responsible party", and "Who is using it".  The prefix `/api/v1` has been omitted from the addresses.

| Method | Address | Who can use it | Responsible | Who is using it | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/jobs/:job_id/reader/regions` | signed | jobs | web, agent | Region information for the reading page (correspondence between original text blocks and translated text); the built-in agent for asking questions on the reading page also reads from here. |  | `reader::get_reader_regions` |
| GET | `/jobs/:job_id/reader/metadata` | signed | jobs | web | Metadata for the reading page (number of pages and page size for the original text and translated PDF). |  | `reader::get_reader_metadata` |
| GET | `/jobs/:job_id/reader/markdown` | signed | jobs | web | JSON view of the original text in Markdown format (image links have been replaced with absolute URLs). |  | `reader::get_markdown_document` |