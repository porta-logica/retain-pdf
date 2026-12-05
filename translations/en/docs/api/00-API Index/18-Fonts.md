> English translation of [docs/api/00-接口目录/18-字体.md](../../../../../docs/api/00-接口目录/18-字体.md). The Chinese original is authoritative.

# Fonts

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

1 API endpoint.  Belongs to the [API Directory](../00-API%20Index.md); see that document for the possible values for "Who can use it," "Responsible party," and "Currently used by." The address prefix `/api/v1` is omitted.

| Method | Address | Who can use it | Responsible party | Currently used by | Description | Old Address | Handling Function |
|---|---|---|---|---|---|---|---|
| GET | `/fonts` | signed | platform | web | Available fonts |  | `fonts::list_fonts` |