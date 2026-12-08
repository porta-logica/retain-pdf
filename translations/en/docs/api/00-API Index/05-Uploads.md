> English translation of [docs/api/00-接口目录/05-上传.md](../../../../../docs/api/00-接口目录/05-上传.md). The Chinese original is authoritative.

# Upload

<!-- Generated from the API registry (backend/api/src/app/endpoints.rs) by route_manifest.rs (backend/api/src/api_tests/). Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

1 API endpoint. Belongs to the [API Directory](../00-API%20Index.md); see that file for the possible values for "Who can use," "Responsible party," and "Who is using." The address prefix `/api/v1` is omitted.

| Method | Address | Who can use | Responsible party | Who is using | Description | Old Address | Handling function |
|---|---|---|---|---|---|---|---|
| POST | `/uploads` | signed | ingest | web, cli, agent | Upload a PDF (request body size is not limited). Use the returned `upload_id` when creating a task. |  | `uploads::upload_pdf` |