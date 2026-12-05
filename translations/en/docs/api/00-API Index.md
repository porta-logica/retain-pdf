> English translation of [docs/api/00-接口目录.md](../../../../docs/api/00-接口目录.md). The Chinese original is authoritative.

# API Directory

<!-- Generated from `backend/api/src/api_tests/route_manifest.rs` from the API registration table (`backend/api/src/app/endpoints.rs`). Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

共 139 APIs, divided into 24 groups, with one file per group. The prefix `/api/v1` is omitted from the addresses.

The "Who can use" section only applies in multi-user mode: `signed` requires login (the number in the path must be your own), `admin` is for administrators only, `closed` is disabled for website accounts, and `public` does not require login. In single-user mode, all APIs are accessible.

"Responsible" indicates the domain package where the business logic resides (if you need to modify or delete it, contact the responsible team). "Who is using it": `web` refers to frontend pages, `desktop` refers to the desktop application's main process, `worker` refers to the Python pipeline, `cli` refers to the command-line interface, `ops` refers to operations and debugging, `multiuser` refers to the multi-user website version (only applicable when the feature is enabled), `agent` refers to the AI agent (`retainpdf mcp`), and `none` indicates that there are no current consumers. The basis is determined by code calls and the number of APIs counted by `rust_api` (`backend/api/src/app/route_usage.rs`), which can be viewed using `ops/development/route_usage_report.py`.
For `agent`, there are runtime implications: the AI-specific key (`RUST_API_AGENT_KEYS`) can only be used to call APIs marked as `agent`; otherwise, you will receive a 403 `agent_key_not_allowed` error.

## Groups

| Group | API | Responsible | Who is using |
|---|---|---|---|
| [Login and Health Check (No Login Required)](00-API%20Index/01-Login%20and%20Health%20Checks.md) | 5 | accounts 3, platform 2 | cli 2, desktop 1, multiuser 2, ops 2, web 1 |
| [Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md) | 22 | accounts 22 | multiuser 22 |
| [Credentials](00-API%20Index/03-Credentials.md) | 5 | providers 5 | web 5 |
| [Model and OCR Service Providers](00-API%20Index/04-Providers.md) | 8 | providers 8 | cli 4, none 2, web 6 |
| [Upload](00-API%20Index/05-Uploads.md) | 1 | ingest 1 | web 1 |
| [Tasks](00-API%20Index/06-Jobs.md) | 4 | jobs 4 | web 4 |
| [Tasks - Actions](00-API%20Index/07-Job%20Operations.md) | 6 | jobs 6 | web 6 |
| [Tasks - Progress](00-API%20Index/08-Job%20Progress.md) | 5 | jobs 5 | web 5 |
| [Tasks - Files](00-API%20Index/09-Job%20Files.md) | 4 | jobs 4 | agent 1, ops 1, web 2 |
| [Tasks - Reports](00-API%20Index/10-Job%20Reports.md) | 4 | jobs 4 | web 4 |
| [Tasks - Reading](00-API%20Index/11-Job%20Reading.md) | 3 | jobs 3 | agent 1, web 3 |
| [Tasks - Translations](00-API%20Index/12-Job%20Translations.md) | 5 | jobs 5 | agent 2, web 5 |
| [Tasks - Data](00-API%20Index/13-Job%20Data.md) | 1 | jobs 1 | web 1 |
| [Books (Documents)](00-API%20Index/14-Books.md) | 26 | library 26 | agent 4, cli 1, none 2, web 22 |
| [Collections](00-API%20Index/15-Collections.md) | 6 | library 6 | web 6 |
| [Tags](00-API%20Index/16-Tags.md) | 4 | library 4 | none 4 |
| [Glossaries](00-API%20Index/17-Glossaries.md) | 7 | glossaries 7 | web 7 |
| [Fonts](00-API%20Index/18-Fonts.md) | 1 | platform 1 | web 1 |
| [Runtime Assets (Fonts, Typst on-demand download)](00-API%20Index/19-Runtime%20Resources.md) | 2 | platform 2 | none 2 |
| [Multi-Device Synchronization](00-API%20Index/20-Multi-Device%20Sync.md) | 4 | platform 4 | cli 4, web 4 |
| [Backup and Usage](00-API%20Index/21-Backups%20and%20Usage.md) | 9 | jobs 5, platform 4 | cli 4, none 2, web 7 |
| [Internal: Model Calls](00-API%20Index/22-Internal%20-%20Model%20Calls.md) | 3 | providers 3 | worker 3 |
| [Operations Metrics (Prometheus)](00-API%20Index/23-Operational%20Metrics.md) | 1 | platform 1 | ops 1 |
| [AI: Agent for Reading Page Questions and ACP Bridge](00-API%20Index/24-AI.md) | 3 | providers 3 | none 1, web 2 |

## Statistics

By who is using it (one API can have multiple consumers): `web` 92, `desktop` 1, `worker` 3, `cli` 15, `ops` 4, `multiuser` 24, `agent` 8, `none` 13.

By responsible domain: `accounts` 25, `glossaries` 7, `ingest` 1, `jobs` 37, `library` 36, `platform` 14, `providers` 19.

### APIs with no consumers (added by the backend but not yet used by any consumer; either implement them or remove them): 13

- POST `/ai/agents/:agent_id/install` ([AI: Agent for Reading Page Questions and ACP Bridge](00-API%20Index/24-AI.md))
- GET `/providers/ocr` ([Model and OCR Service Providers](00-API%20Index/04-Providers.md))
- POST `/providers/translation/ask` ([Model and OCR Service Providers](00-API%20Index/04-Providers.md))
- PUT `/documents/:document_id/tags` ([Books (Documents)](00-API%20Index/14-Books.md))
- GET `/documents/:document_id/files` ([Books (Documents)](00-API%20Index/14-Books.md))
- GET `/tags` ([Tags](00-API%20Index/16-Tags.md))
- POST `/tags` ([Tags](00-API%20Index/16-Tags.md))
- PATCH `/tags/:tag_id` ([Tags](00-API%20Index/16-Tags.md))
- DELETE `/tags/:tag_id` ([Tags](00-API%20Index/16-Tags.md))
- GET `/runtime-assets` ([Runtime Assets (Fonts, Typst on-demand download)](00-API%20Index/19-Runtime%20Resources.md))
- POST `/runtime-assets/download` ([Runtime Assets (Fonts, Typst on-demand download)](00-API%20Index/19-Runtime%20Resources.md))
- POST `/usage/prices` ([Backup and Usage](00-API%20Index/21-Backups%20and%20Usage.md))
- GET `/usage/estimate` ([Backup and Usage](00-API%20Index/21-Backups%20and%20Usage.md))

### APIs used only by the multi-user website version (2026-10-16, commercial version is discontinued, code is frozen): 24

- POST `/auth/login` ([Login and Health Check (No Login Required)](00-API%20Index/01-Login%20and%20Health%20Checks.md))
- POST `/auth/register` ([Login and Health Check (No Login Required)](00-API%20Index/01-Login%20and%20Health%20Checks.md))
- POST `/auth/logout` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/auth/password` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- GET `/account/pages` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- GET `/admin/users` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/users` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- GET `/admin/users/:user_id` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- DELETE `/admin/users/:user_id` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- GET `/admin/users/:user_id/jobs` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/users/:user_id/role` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/users/:user_id/restore` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/users/:user_id/reset-password` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/users/:user_id/disable` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/users/:user_id/enable` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- GET `/admin/users/:user_id/pages` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/users/:user_id/pages` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- GET `/admin/invites` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/invites` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- GET `/admin/invites/:invite_id` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/invites/:invite_id/revoke` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- GET `/admin/platform` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- PUT `/admin/platform` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))
- POST `/admin/platform/test` ([Accounts and Admin Panel](00-API%20Index/02-Accounts%20and%20Admin%20Console.md))