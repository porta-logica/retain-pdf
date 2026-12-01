> English translation of [docs/api/00-接口目录/17-术语表.md](../../../../../docs/api/00-接口目录/17-术语表.md). The Chinese original is authoritative.

# Glossary of Terms

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

7 APIs.  Belongs to the [API Directory](../00-API Directory.md); see that section for the possible values for "Who can use it," "Responsible party," and "Currently in use."  The prefix `/api/v1` has been omitted from the addresses.

| Method | Address | Who can use it | Responsible party | Currently in use | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| POST | `/glossaries/parse-csv` | signed | glossaries | web | Parses a CSV file (without saving) and previews the import results. |  | `glossaries::parse_glossary_csv_route` |
| POST | `/glossaries` | signed | glossaries | web | Creates a new glossary. |  | `glossaries::create_glossary_route` |
| GET | `/glossaries` | signed | glossaries | web | Lists glossaries (no pagination; `?enabled=true` lists only enabled glossaries). |  | `glossaries::list_glossaries_route` |
| GET | `/glossaries/:glossary_id` | signed | glossaries | web | Retrieves a specific glossary. |  | `glossaries::get_glossary_route` |
| PUT | `/glossaries/:glossary_id` | signed | glossaries | web | Updates an entire glossary (descriptions, languages, and enabled status will retain their original values unless specified; can include `expected_updated_at`). |  | `glossaries::update_glossary_route` |
| DELETE | `/glossaries/:glossary_id` | signed | glossaries | web | Deletes a glossary. |  | `glossaries::delete_glossary_route` |
| GET | `/glossaries/:glossary_id/export.csv` | signed | glossaries | web | Exports the glossary as a CSV file. |  | `glossaries::export_glossary_csv_route` |