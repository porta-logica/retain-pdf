> English translation of [docs/api/00-接口目录/09-任务-文件.md](../../../../../docs/api/00-接口目录/09-任务-文件.md). The Chinese original is authoritative.

# Task · Files

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

4 APIs. Belongs to the [API Directory](../00-API%20Index.md); See that document for the possible values for "Who can use," "Responsible party," and "Who is using." The prefix `/api/v1` is omitted from the addresses.

| Method | Address | Who can use | Responsible | Who is using | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/jobs/:job_id/files` | signed | jobs | web | File list: Lists the files for this task, grouped by output, pages, and internal. |  | `files::list_job_files` |
| GET | `/jobs/:job_id/files/output/*name` | signed | jobs | web, cli, agent | Retrieves a final product: translated.pdf, side-by-side.pdf, translated.docx, ocr.md, ocr.zip, ocr/images/…, all.zip |  | `files::job_output_file` |
| GET | `/jobs/:job_id/files/pages/:page` | signed | jobs | agent | Retrieves a preview image of a specific page of the translation (e.g., pages/3.jpg). |  | `files::job_page_file` |
| GET | `/jobs/:job_id/files/internal/*name` | admin | jobs | ops | Retrieves an intermediate product (e.g., normalized document, translation list, request log). Only available to administrators in a multi-user environment. |  | `files::job_internal_file` |