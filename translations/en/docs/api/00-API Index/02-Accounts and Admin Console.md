> English translation of [docs/api/00-接口目录/02-账号和管理后台.md](../../../../../docs/api/00-接口目录/02-账号和管理后台.md). The Chinese original is authoritative.

# Accounts and Management Backend

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs. Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

22 APIs.  Belongs to the [API Directory](../00-API Directory.md); See there for the values of "Who can use it," "Responsible party," and "Who is using it." The address prefix `/api/v1` is omitted.

| Method | Address | Who can use it | Responsible | Who is using it | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| POST | `/auth/logout` | signed | accounts | multiuser | Logout |  | `accounts::logout_route` |
| POST | `/auth/password` | signed | accounts | multiuser | Change your own password |  | `accounts::change_password_route` |
| GET | `/account/pages` | signed | accounts | multiuser | Your page quota and usage |  | `accounts::my_pages_route` |
| GET | `/admin/users` | admin | accounts | multiuser | User list |  | `admin_users::list_users_route` |
| POST | `/admin/users` | admin | accounts | multiuser | Create a new user |  | `accounts::create_user_route` |
| GET | `/admin/users/:user_id` | admin | accounts | multiuser | Details of a user |  | `admin_users::user_detail_route` |
| DELETE | `/admin/users/:user_id` | admin | accounts | multiuser | Delete a user (can be recovered) |  | `admin_users::delete_user_route` |
| GET | `/admin/users/:user_id/jobs` | admin | accounts | multiuser | Jobs for a user |  | `admin_users::user_jobs_route` |
| POST | `/admin/users/:user_id/role` | admin | accounts | multiuser | Change a user's role |  | `admin_users::set_role_route` |
| POST | `/admin/users/:user_id/restore` | admin | accounts | multiuser | Restore a deleted user |  | `admin_users::restore_user_route` |
| POST | `/admin/users/:user_id/reset-password` | admin | accounts | multiuser | Reset a user's password |  | `accounts::reset_password_route` |
| POST | `/admin/users/:user_id/disable` | admin | accounts | multiuser | Disable a user |  | `accounts::disable_user_route` |
| POST | `/admin/users/:user_id/enable` | admin | accounts | multiuser | Enable a user |  | `accounts::enable_user_route` |
| GET | `/admin/users/:user_id/pages` | admin | accounts | multiuser | Page quota for a user |  | `accounts::user_pages_route` |
| POST | `/admin/users/:user_id/pages` | admin | accounts | multiuser | Grant a user page quota |  | `accounts::grant_pages_route` |
| GET | `/admin/invites` | admin | accounts | multiuser | List of invitation codes |  | `admin_invites::list_invites_route` |
| POST | `/admin/invites` | admin | accounts | multiuser | Create an invitation code |  | `admin_invites::create_invite_route` |
| GET | `/admin/invites/:invite_id` | admin | accounts | multiuser | Details of an invitation code and usage records |  | `admin_invites::invite_detail_route` |
| POST | `/admin/invites/:invite_id/revoke` | admin | accounts | multiuser | Revoke an invitation code |  | `admin_invites::revoke_invite_route` |
| GET | `/admin/platform` | admin | accounts | multiuser | Platform settings (translation models, OCR provided by the platform) |  | `admin_platform::get_platform_route` |
| PUT | `/admin/platform` | admin | accounts | multiuser | Save platform settings |  | `admin_platform::put_platform_route` |
| POST | `/admin/platform/test` | admin | accounts | multiuser | Test if the platform settings can connect |  | `admin_platform::test_platform_route` |