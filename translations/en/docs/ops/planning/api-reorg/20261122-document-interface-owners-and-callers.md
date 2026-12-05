> English translation of [docs/ops/planning/api-reorg/20261122-接口写明负责和调用方.md](../../../../../../docs/ops/planning/api-reorg/20261122-接口写明负责和调用方.md). The Chinese original is authoritative.

# API Documentation: Defining Ownership and Usage (2026-11-22)

User 11-22: "We have too many APIs on the backend, and I can't keep track of them all." When asking large companies how they manage this, the first step is to "clearly define who is responsible for each API and who is using it." (This is extremely important.)

## Implementation

We've added two things to the API registration table (`backend/api/src/app/endpoints.rs` using the `endpoints!` macro): an API snapshot (`routes.txt`) and an API directory (`docs/api/00-接口目录.md`).

This generates the following information for each API:

- **Owner:** The `owner:` field specifies the responsible team or domain. It must be one of eight options: `accounts`, `providers`, `ingest`, `files`, `jobs`, `library`, `glossaries`, or `platform`. This indicates the domain package where the business logic resides. If an API belongs to a different domain, specify it using `owner(...)`. For example, health checks belong to `platform`, and usage metrics belong to `jobs`.  Incorrect names will cause compilation errors.
- **Users:** Each API must have a `by(...)` field, which specifies the clients that use it. This can include: `web` (frontend web pages), `desktop` (desktop application's main process), `worker` (Python pipeline), `cli` (command-line interface), `ops` (operations and debugging), `multiuser` (deprecated multi-user website version), and `none` (no known clients). If `by` is not specified, the compilation will fail. `none` and `multiuser` cannot be used in conjunction with other options.
- The API directory will include a summary at the beginning, showing the number of APIs for each client and domain, with `none` and `multiuser` listed separately.
- The `ops/development/route_usage_report.py` script will be updated to validate the "Users" field against the registered APIs and the number of requests per API from `rust_api` (based on the main development environment from 2026-10-18 to 11-22, as well as the multi-user and single-machine environments). It will generate a list of APIs that are marked as `none` but actually have usage, and a list of APIs that have a specified client but zero usage.

## Initial Registration Basis

We reviewed the following for each of the 134 APIs: frontend code calls (generated client function names and addresses constructed in `frontend/packages/api/src`), hardcoded addresses in the command-line interface and desktop application's main process, and the number of requests per API from `rust_api` (main development environment 2026-10-18 to 11-22, plus multi-user and single-machine environments).

| User | Count |
|---|---|
| `web` | 85 |
| `multiuser` | 24 |
| `none` | 19 |
| `cli` | 14 |
| `ops` | 3 |
| `worker` | 3 |
| `desktop` | 1 |

(An API can have multiple clients.) The 19 APIs with `none` include: label API (4), book label API, book file list API, book and task page retrieval API, font upload API, resource management API (2), OCR service provider list API, price query API, model inquiry API (`translation/ask`), three report APIs (translation quality check, layout, and editing), task dataset list API, and the old address `actions/rerun`.
Several of the APIs with `none` have a small number of manual calls during development.

Uncertainties: The frontend calls were identified by searching the code, and we didn't check each one individually to see if there was an entry point on the interface. The desktop package's usage count is in its own data directory, not included in this count.
The `credentials` API and CRUD operations on collections were registered as 0 in the main development environment, but are called by the frontend code, so they were recorded as `web`.

## Next Steps

- Determine the status of each API with `none` and `multiuser`: whether to keep, deprecate, or delete (deprecate by marking the old address as "read-only" first, and then delete it after the frontend is updated).
- Merge similar APIs (reports, service provider validation, etc.).

## Correction (2026-11-22, after merging)

After reviewing the 19 APIs marked as `none` in the frontend session, it was confirmed that none of them were actually being called. Conversely, we found one registration error: the `GET /usage/estimate` API (average price estimation for the book library) was incorrectly registered as `web`. In reality, the frontend does not call this API, but only calls `GET /documents/:id/usage/estimate`. We used path fragment matching to identify the client, and `/usage/estimate` was included in the latter path, leading to a misjudgment. We have corrected it to `none`: now, `web` has 84 APIs, and `none` has 20.