> English translation of [docs/api/00-接口目录/19-运行资源.md](../../../../../docs/api/00-接口目录/19-运行资源.md). The Chinese original is authoritative.

# Runtime Resources (Fonts, Typst - Download on Demand)

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

2 APIs. Belongs to the [API Directory](../00-API%20Index.md); See there for the values of "Who can use", "Responsible party", and "Who is using". The address prefix `/api/v1` has been omitted.

| Method | Address | Who can use | Responsible party | Who is using | Description | Old Address | Handling Function |
|---|---|---|---|---|---|---|---|
| GET | `/runtime-assets` | signed | platform | none | Download status and progress of fonts and Typst. |  | `runtime_assets::get_runtime_assets` |
| POST | `/runtime-assets/download` | admin | platform | none | Re-download missing or failed downloads (background process, progress can be viewed in the GET endpoint above). |  | `runtime_assets::download_runtime_assets` |