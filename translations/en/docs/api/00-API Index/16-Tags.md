> English translation of [docs/api/00-接口目录/16-标签.md](../../../../../docs/api/00-接口目录/16-标签.md). The Chinese original is authoritative.

# Tags

<!-- Generated from the API registry (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

4 APIs.  Belongs to the [API Directory](../00-API%20Index.md); see there for the values of "Who can use," "Responsible," and "Who is using." The address prefix `/api/v1` has been omitted.

| Method | Address | Who can use | Responsible | Who is using | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/tags` | signed | library | cli, agent | List of tags (with the number of books associated with each tag) |  | `tags::list_tags_route` |
| POST | `/tags` | signed | library | cli, agent | Create a new tag (returns the existing tag if a tag with the same name already exists) |  | `tags::create_tag_route` |
| PATCH | `/tags/:tag_id` | signed | library | none | Modify a tag (name, color) |  | `tags::patch_tag_route` |
| DELETE | `/tags/:tag_id` | signed | library | none | Delete a tag (removes the tag from any books it is associated with) |  | `tags::delete_tag_route` |