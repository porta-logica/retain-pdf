> English translation of [docs/api/00-接口目录/15-合集.md](../../../../../docs/api/00-接口目录/15-合集.md). The Chinese original is authoritative.

# Collection API

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

6 APIs.  Belongs to the [API Directory](../00-API%20Index.md); see there for the possible values for "Who can use," "Responsible party," and "Currently used by." The prefix `/api/v1` is omitted from the addresses.

| Method | Address | Who can use | Responsible party | Currently used by | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| POST | `/collections` | signed | library | web | Create a new collection |  | `collections::create_collection_route` |
| GET | `/collections` | signed | library | web | List collections |  | `collections::list_collections_route` |
| PATCH | `/collections/:collection_id` | signed | library | web | Modify a collection (name, order) |  | `collections::patch_collection_route` |
| DELETE | `/collections/:collection_id` | signed | library | web | Delete a collection |  | `collections::delete_collection_route` |
| POST | `/collections/:collection_id/documents` | signed | library | web | Add books to a collection |  | `collections::add_collection_documents_route` |
| DELETE | `/collections/:collection_id/documents/:document_id` | signed | library | web | Remove a book from a collection |  | `collections::remove_collection_document_route` |