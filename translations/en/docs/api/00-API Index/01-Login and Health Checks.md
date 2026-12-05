> English translation of [docs/api/00-接口目录/01-登录和健康检查.md](../../../../../docs/api/00-接口目录/01-登录和健康检查.md). The Chinese original is authoritative.

# Login and Health Check (No Login Required)

<!-- Generated from the API registry (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

5 APIs.  Belongs to the [API Directory](../00-API%20Index.md); see that file for the possible values for "Who can use," "Responsible party," and "Who is using."  The prefix `/api/v1` is omitted from the addresses.

| Method | Address | Who can use | Responsible party | Who is using | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/health` | public | platform | desktop, cli, ops | Checks if the process is running (no key required). |  | `health::health` |
| GET | `/ready` | public | platform | cli, ops | Checks if the service is ready to accept requests (the library is usable; supervised jobsd are also ready). Returns 503 if not ready; check the HTTP status code (no key required). |  | `health::ready` |
| GET | `/auth/session` | public | accounts | web | Determines the current mode and login status (the frontend uses this to decide whether to display the login page). |  | `accounts::session_route` |
| POST | `/auth/login` | public | accounts | multiuser | Login. |  | `accounts::login_route` |
| POST | `/auth/register` | public | accounts | multiuser | Registration. |  | `accounts::register_route` |