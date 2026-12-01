> English translation of [docs/api/00-接口目录/21-备份和用量.md](../../../../../docs/api/00-接口目录/21-备份和用量.md). The Chinese original is authoritative.

# Backups and Model Usage

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not edit manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

9 endpoints.  Belongs to the [Endpoint Directory](../00-Endpoint Directory.md); see there for the values of "Who can use," "Responsible party," and "Who is using." The prefix `/api/v1` is omitted from the addresses.

| Method | Address | Who can use | Responsible party | Who is using | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/usage` | signed | jobs | web | Total model usage |  | `token_usage::all_usage_route` |
| GET | `/documents/:document_id/usage` | signed | jobs | web | Model usage for a specific book |  | `token_usage::document_usage_route` |
| POST | `/usage/prices` | signed | jobs | none | Batch price lookup by endpoint address and model |  | `token_usage::price_lookup_route` |
| GET | `/usage/estimate` | signed | jobs | none | Estimate the number of untranslated books per page in a library |  | `token_usage::library_usage_estimate_route` |
| GET | `/documents/:document_id/usage/estimate` | signed | jobs | web | Estimate the cost of re-translating a book with a different model |  | `token_usage::document_usage_estimate_route` |
| GET | `/backups` | admin | platform | web, cli | Backup list |  | `backups::list_backups_route` |
| POST | `/backups` | admin | platform | web, cli | Create a backup immediately |  | `backups::create_backup_route` |
| DELETE | `/backups/:backup_id` | admin | platform | web, cli | Delete a backup |  | `backups::delete_backup_route` |
| POST | `/backups/:backup_id/restore` | admin | platform | web, cli | Restore from a backup |  | `backups::restore_backup_route` |