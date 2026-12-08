> English translation of [docs/api/15-多用户/01-多用户.md](../../../../../docs/api/15-多用户/01-多用户.md). The Chinese original is authoritative.

# Multi-User Mode

The commercial version (multi-user website) was discontinued on 2026-10-16, and the code will not be maintained. The following interfaces are only relevant in multi-user mode (`RETAIN_DEPLOYMENT_MODE=multi`); the single-machine mode is not affected. The content was moved from `docs/core/api/index.md`, sections 13.4 to 13.7 on 2026-11-24 ("index.md 13.5, 13.6, 13.7" in the frontend code comments refers to the "page quota", "admin backend", and "platform settings" sections respectively). The contract for the login status (`GET /auth/session`) is `auth-session.v1`, and the contract for platform settings is `platform-settings.v1`.

## What can a website account access?

This is only effective in multi-user mode. The single-machine mode and `X-API-Key` (internal services) are not subject to these restrictions.

For each interface, the specific access permissions are documented in the backend interface registration table. The "Who can use" column in the [interface directory](../00-API%20Index.md) is authoritative (`public` / `signed` / `admin` / `closed`; interfaces not listed are considered closed). Below is a resource overview.

- **Resources accessible to website accounts only:** `account`, `auth`, `collections`, `documents`, `fonts`, `glossaries`, `jobs`, `search`, `uploads`, `usage` (all under `/api/v1/`); the `library` feature was removed on 2026-10-22. Also, `GET /api/v1/providers/ocr` and `GET /api/v1/providers/error-codes`.
  Interfaces not listed here are **disabled** for website accounts (returning a 404, indicating that the interface does not exist). Newly added interfaces are also disabled by default.
- **Accessible only to administrators** (403 for regular accounts): `credentials`, `sync`, `backups`, `admin`, and all other `providers` (font uploading `POST /api/v1/fonts/upload` was previously included here, but was removed on 2026-11-25).
- **Disabled for website accounts (administrators are also affected) during this phase:** `internal`.
- **Data visibility is limited to the user's own data:** Paths, query strings, and JSON request bodies must contain the user's own task/book/glossary/folder/upload ID. Data from other users is treated as non-existent (returning a 404); lists and searches only return the user's own data. This also applies to administrator website sessions (see "admin backend" below).

## Page Quota

This is only applied in multi-user mode (`RETAIN_DEPLOYMENT_MODE=multi`); there is no limit for the single-machine mode or administrators. See the [Docker deployment instructions](../../../ops/deployment/docker/delivery/README.md#多用户模式商业版) for how to deploy in multi-user mode.

Billing rules:

- The unit is the actual number of pages selected during submission (OCR: `ocr.page_ranges`, translation: `translation.page_ranges` or `start_page..end_page`). Repeated OCR subtasks derived from a single document or multi-segment translations are not counted.
- The quota is deducted at the time of submission, and the request will be rejected if the balance is insufficient (no task will be created). If a task fails, is canceled, or is deleted, the entire quota will be refunded.
- Pure OCR and translation each count as one.
- Re-rendering (including fine-tuning) is not charged. If a task fails, and re-rendering is used to complete it, the original number of pages will be deducted.
- New accounts start with 0 pages, allocated by the administrator.

If the balance is insufficient, the `POST /api/v1/jobs` interface (and other task creation interfaces) will return **402**:

```json
{
  "code": "PAGE_QUOTA_EXCEEDED",
  "message": "Insufficient page quota: This request requires 12 pages, but only 3 are remaining. Please contact the administrator.",
  "error": { "code": "PAGE_QUOTA_EXCEEDED", "http_status": 402,
             "details": { "required_pages": 12, "balance": 3 } }
}
```

### `GET /api/v1/account/pages`

Returns the user's remaining page quota and the 50 most recent transactions (newest first). In single-machine mode and for administrators, it returns `unlimited: true` and `balance: null`.

```json
{
  "unlimited": false,
  "balance": 288,
  "entries": [
    { "entry_id": 3, "delta": -12, "kind": "charge", "job_id": "20261010…", "note": "",
      "actor_user_id": "", "created_at": "2026-10-10T12:00:00Z" },
    { "entry_id": 1, "delta": 300, "kind": "grant", "job_id": "", "note": "Beta test",
      "actor_user_id": "u_…", "created_at": "2026-10-10T11:00:00Z" }
  ]
}
```

`kind`: `grant` (administrator allocation/deduction, `delta` can be positive or negative), `charge` (quota deduction for a task, negative), `refund` (refund, positive; `note` is `failed` / `canceled` / `deleted` / `submit_failed`).

### Administrator

- `GET /api/v1/admin/users`: Adds a `page_balance` field for each account (administrators have `null`); see the "admin backend" section below for searching, filtering, and pagination.
- `GET /api/v1/admin/users/:user_id/pages`: Same as `GET /api/v1/account/pages`, but for a specific user.
- `POST /api/v1/admin/users/:user_id/pages`: Request body: `{ "delta": 300, "note": "Beta test" }`.  Positive values grant pages, negative values deduct pages; returns `{ "balance": 300 }`. Errors (400): `INVALID_PAGE_DELTA` (0 or absolute value exceeds 1,000,000), `PAGE_BALANCE_NEGATIVE` (would result in a negative balance, `details.balance` is the current balance), `NOTE_TOO_LONG` (note exceeds 200 characters), `ADMIN_UNLIMITED` (granting pages to an administrator); returns 404 if the user does not exist.

## Admin Backend

All endpoints are under `/api/v1/admin/users*`: Only available in multi-user mode and only for administrators (403 for regular accounts, 404 in single-machine mode).

All errors follow the format: `{ code, message (in Chinese), error: { code, http_status, details } }`.

**Account Status:** `status` can be `active`, `disabled`, or `deleted`. `deleted` is a soft delete: the user cannot log in, sessions are invalidated, and the user is not counted as an active administrator; data, transactions, and tasks are preserved, the username remains in use, and the account can be restored (returning it to its previous enabled or disabled state). Accounts that have been deleted cannot be re-enabled or have their passwords reset, page quotas adjusted, or their roles changed (409 `ACCOUNT_DELETED`); they must be restored first.

**Role and Quota:** When a user is promoted to administrator, their quota is unlimited (`page_balance` is `null`, and the ledger remains unchanged). When a user is downgraded back to a regular account, their remaining balance is the value in the ledger at the time of the downgrade (administrators cannot be granted pages, so this is usually the balance remaining before the promotion). The role change takes effect immediately, without requiring a re-login.

Administrators can see the accounts and task lists of other users, but **cannot access the details of other users' tasks** (`/api/v1/jobs/:id` and similar endpoints are restricted based on data ownership). The administrator's website session only recognizes their own data. The frontend should not provide links to tasks.

### `GET /api/v1/admin/users`

All query parameters are optional. Without any parameters, it returns all accounts that have not been deleted (enabled + disabled) based on creation time and then username.

| Parameter | Description |
| --- | --- |
| `q` | Contains this substring in the username (case-insensitive) |
| `status` | `active` / `disabled` / `deleted`; omitting this means all non-deleted accounts (enabled + disabled) |
| `role` | `admin` / `user` |
| `sort` | `created_at` (default) / `username` / `last_login_at` / `page_balance` (administrators are sorted last) |
| `order` | `asc` (default) / `desc` |
| `limit` / `offset` | Pagination, `limit` is 1-500; omitting `limit` disables pagination |

Returns `{ users: [...], total }`, where `total` is the total number of matching accounts. Each account includes: `user_id`, `username`, `role`, `status`, `must_change_password`, `created_at`, `last_login_at`, `deleted_at` (empty string if not deleted), `page_balance` (null for administrators). Invalid parameter values result in a 400 `INVALID_QUERY` error, with `details.param` indicating the invalid parameter, plus the allowed values `details.allowed` (a list) or the range `details.min` / `details.max` (since 2026-12-01).
Invalid invite code input (generating invite codes): 400 `INVALID_INVITE_INPUT`, with `details.field` indicating the field name, plus the range `details.min` / `details.max` (the note has only `max`, counted in characters) (since 2026-12-01).

### `GET /api/v1/admin/users/:user_id`

Can be used to view deleted accounts. Returns `{ user, page_balance, stats }`, where `stats`:

| Field | Description |
| --- | --- |
| `jobs_total`, `jobs_by_status` | Total number of tasks; counts by `queued`, `running`, `succeeded`, `failed`, and `canceled` (fields with zero counts are not included). Includes OCR subtasks automatically derived from book tasks. |
| `documents`, `uploads` | Number of books, number of uploads |
| `upload_bytes` | Total bytes of uploaded original PDF files (excluding task output) |
| `pages_charged` | Actual number of pages deducted: confirmed + pre-deducted (refunded pages are not included) |
| `pages_reserved` | Number of pages currently pre-deducted, for tasks that have not completed |
| `last_submitted_at` | Last time a task was submitted (null if no tasks have been submitted) |

### `GET /api/v1/admin/users/:user_id/jobs?limit=&offset=`

Returns tasks in the order of recency (newest first), with a default `limit` of 20 and a maximum of 200. Returns `{ jobs, total }`, with each task including: `job_id`, `workflow`, `status`, `title` (book title, or upload file name if no title is available), `document_pages` (total number of pages in the original PDF), `charged_pages`, and `charge_status` (`reserved` / `settled` / `refunded`; null for tasks that are not billed), `created_at`, and `finished_at`.

### `POST /api/v1/admin/users/:user_id/role`

Request body: `{ "role": "admin" | "user" }`. Returns `{ user }`. Errors (400): `INVALID_ROLE`, `CANNOT_CHANGE_OWN_ROLE`, `LAST_ADMIN` (would leave the system without any administrators).

### `DELETE /api/v1/admin/users/:user_id`

Soft deletes the user, invalidates all of their sessions, and **cancels any tasks that are currently queued or running** (refunds the entire page quota). Returns `{ user, canceled_jobs: ["job_id", ...] }`. Returns the same response if the user is already deleted. Errors (400): `CANNOT_DELETE_SELF`, `LAST_ADMIN`.

### `POST /api/v1/admin/users/:user_id/restore`

Restores a deleted user and returns `{ user }`; returns the original response if the user was not deleted. Tasks that were canceled during the deletion process will not be automatically restored.

### Batch Operations

There are no batch endpoints. The frontend must call the above endpoints individually (along with allocating page quotas, disabling, and enabling), with each request succeeding or failing independently.

## Platform Settings (Translation Models and OCR)

In multi-user mode, all tasks from website accounts use the platform's translation models and OCR (paid for by the platform). Client-provided models, URLs, and API keys are ignored. Only administrators in multi-user mode have access (403 for regular accounts, 404 in single-machine mode).

- **Source:** The values saved in the admin backend take precedence. If not saved in the admin backend, the values from the `RETAIN_PLATFORM_*` environment variables are used (existing deployments are not affected).
  When saving for the first time, the environment variable values are used as the default, and if a value is not provided, the credentials from the environment variable are used.
- **Effect:** The settings are read at the time a task is created, and the new settings are applied to the next task. Tasks submitted before the settings change will continue to use the values at the time of submission.
- **Credentials:** Credentials are stored in the credentials store, and only a hint of the last 4 characters is returned (never the full plaintext). When a new credential is created, the old credential (saved in the admin backend and not in use) is automatically deleted, but the environment variable values are not modified.
- **Translation parameters managed by the platform:** The model, API endpoint URL, protocol, API key, thinking depth, and the maximum concurrency for individual tasks are managed by the platform. Other parameters (translation mode, formula, glossary, rules, fine-tuning, page range, batch size) use the values provided by the user.

### `GET /api/v1/admin/platform`

```json
{
  "source": "database",
  "translation": { "model": "deepseek-chat", "base_url": "https://api.deepseek.com/v1",
                   "api_protocol": "openai", "thinking": "off", "max_workers": 4,
                   "api_key_configured": true, "api_key_hint": "…1234" },
  "ocr": { "provider": "mineru", "token_configured": true, "token_hint": "…9876" },
  "ready": true,
  "missing": [],
  "updated_at": "2026-10-11T08:00:00Z",
  "updated_by": { "user_id": "u_…", "username": "admin" },
  "options": { "api_protocols": ["openai", "openai_responses", "anthropic"],
               "thinking_levels": ["auto", "off", "low", "medium", "high", "max"],
               "ocr_providers": ["mineru", "paddle"], "max_workers_limit": 64 }
}
```

`source` is either `database` (saved in the admin backend) or `environment`. `missing` may contain `translation_model`, `translation_base_url`, `translation_api_key`, `ocr_provider`, or `ocr_token` (the OCR token is missing if it is not found in the credentials store or if the OCR provider is not the configured provider). `updated_at` and `updated_by` are only present if `source` is `database`.

### `PUT /api/v1/admin/platform`

Request body:

```json
{
  "translation": { "model": "…", "base_url": "…", "api_protocol": "openai", "thinking": "off",
                   "max_workers": 4, "api_key": "sk-…（optional）" },
  "ocr": { "provider": "mineru", "token": "…（optional）" }
}
```

Non-credential fields are replaced entirely (empty string means not configured); `api_key` and `token` are not changed if omitted. Returns the same response as `GET`.
Errors (400): `INVALID_API_PROTOCOL`, `INVALID_THINKING`, `INVALID_MAX_WORKERS` (0-64, 0 means unlimited), `INVALID_BASE_URL` (must be http(s), cannot contain username/password; internal addresses are not allowed by default, but can be enabled during deployment with `RUST_API_ALLOW_PRIVATE_PROVIDER_URLS=1`), `INVALID_OCR_PROVIDER` (only `mineru` and `paddle` are allowed), `OCR_TOKEN_REQUIRED` (if changing OCR provider, a new token must also be provided - OCR credentials must have a provider tag), `INVALID_SETTING`.
Since 2026-12-01, errors include the allowed values and ranges, so clients don't need to parse `message`: `INVALID_API_PROTOCOL`, `INVALID_THINKING` and `INVALID_OCR_PROVIDER` include `details.allowed` (a list), `INVALID_MAX_WORKERS` includes `details.min` / `details.max`, and `INVALID_SETTING` includes `details.field` (`model` / `base_url`) and `details.max_chars`.

### `POST /api/v1/admin/platform/test`

Request body: `{ "target": "translation" | "ocr", and optional model, base_url, api_protocol, api_key, provider, token }`: If any of the optional parameters are omitted, the saved values are used. This makes an actual request to the service provider. Returns `{ target, ok, status, summary, hint }`, where `summary` is in Chinese.
`status` examples: `ok`, `unauthorized`, `model_not_found`, `rate_limited`, `missing_input` (required parameters were not provided), `invalid_input` (the URL is invalid). Returns 400 `INVALID_TEST_TARGET` if the `target` is incorrect, with `details.allowed` listing the allowed values (since 2026-12-01).

Environment variables (used if not saved in the admin backend): `RETAIN_PLATFORM_TRANSLATION_MODEL`, `…_BASE_URL`, `…_API_PROTOCOL`, `…_THINKING`, `…_MAX_WORKERS`, `…_CREDENTIAL_REF`, `RETAIN_PLATFORM_OCR_PROVIDER`, `RETAIN_PLATFORM_OCR_CREDENTIAL_REF`.