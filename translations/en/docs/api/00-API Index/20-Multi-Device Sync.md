> English translation of [docs/api/00-接口目录/20-多设备同步.md](../../../../../docs/api/00-接口目录/20-多设备同步.md). The Chinese original is authoritative.

# Multi-Device Synchronization

<!-- Generated from the API registry (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

4 APIs.  Belongs to the [API Directory](../00-API%20Index.md); see that document for the values of "Who can use", "Responsible party", and "Who is using".  The prefix `/api/v1` has been omitted from the addresses.

| Method | Address | Who can use | Responsible party | Who is using | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/sync` | admin | platform | web, cli | Synchronizes settings and retrieves the results of the last synchronization. |  | `sync::get_sync_route` |
| PUT | `/sync` | admin | platform | web, cli | Saves synchronization settings. |  | `sync::update_sync_route` |
| POST | `/sync/run` | admin | platform | web, cli | Performs a synchronization immediately. |  | `sync::run_sync_route` |
| POST | `/sync/test` | admin | platform | web, cli | Tests whether the synchronization folder is accessible. |  | `sync::test_sync_route` |