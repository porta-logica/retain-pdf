> English translation of [docs/ops/planning/api-client-codegen/20261124-设置类第2批补完和在用接口冻结.md](../../../../../../docs/ops/planning/api-client-codegen/20261124-设置类第2批补完和在用接口冻结.md). The Chinese original is authoritative.

# Completion of Settings Class, Batch 2, and Freezing of Frontend Interfaces (2026-11-24)

**Branch:** `feat/contracts-settings`

[Frontend Cleanup, Batch 2](20261028-Phase%202%20Frontend%20Cleanup.md) outlines the order for the second batch of settings-related features: Glossary → Credentials → Providers and Fonts → Synchronization → Backup → AI Runtime Configuration.
The Glossary was completed on 2026-10-29 ([Glossary Contract](20261029-Settings%20Phase%202%20Batch%201%20-%20Glossary%20Contract.md). This will complete the remaining items; the two AI runtime configuration interfaces will be removed along with RetainPDF's AI, as they are no longer needed.  Additionally, interfaces currently used by the frontend but without corresponding contracts will be frozen into a list, with only reductions allowed in the future.

## 1. Audit: Frontend Interfaces Without Contracts

Based on the interface registry (the `by` column in `backend/api/docs/routes.txt`), we identify the following used addresses (`by(web)` or `by(desktop)`), and subtract them from the complete list of contract endpoints (excluding `jobs-control.v1`). This reveals **23** interfaces without contracts, matching the audit results:

| Domain      | Interface                                     | Count |
|-------------|-----------------------------------------------|-------|
| providers   | `GET/POST /credentials`, `GET/PUT/DELETE /credentials/:credential_ref` | 5     |
| providers   | `POST /providers/{mineru,paddle,deepseek}/validate-token`, `POST /providers/deepseek/balance` | 4     |
| platform    | `GET /fonts`; Synchronization: `GET/PUT /sync`, `POST /sync/run`, `POST /sync/test`; Backup: `GET/POST /backups`, `DELETE /backups/:backup_id`, `POST /backups/:backup_id/restore`; `GET /health` | 10    |
| ingest      | `POST /uploads`                               | 1     |
| accounts    | `GET /auth/session`                           | 1     |
| jobs        | `GET /jobs/:job_id/files/output/*name` (file) | 1     |
| library     | `GET /documents/:document_id/files/:name` (file) | 1     |

## 2. New Contracts and Endpoints

Contracts are organized into files by domain, with names following existing conventions (functional naming, `.v1` suffix):

| Contract              | Endpoint                                   | `client_name` |
|-----------------------|--------------------------------------------|---------------|
| `credentials.v1` (new) | Credentials: 5 endpoints                   | `listCredentials`, `createCredential`, `getCredential`, `updateCredential`, `deleteCredential` |
| `provider-probes.v1` (new) | Validation: 3 endpoints, Balance: 1 endpoint    | `validateMineruToken`, `validatePaddleToken`, `validateDeepSeekToken`, `queryDeepSeekBalance` |
| `platform-settings.v1` (new) | Fonts: 1, Synchronization: 4, Backup: 4, Health Check: 1 | `listFonts`; `getSyncStatus`, `updateSyncSettings`, `runSyncNow`, `testSyncTarget`; `getBackupStatus`, `createBackup`, `deleteBackup`, `restoreBackup`; `/health` (not included) |
| `auth-session.v1` (new)  | `GET /auth/session`                         | `getAuthSession` |
| `uploads.v1` (new)     | `POST /uploads`                             | None          |
| `reader-data.v1` (added) | `GET /jobs/:job_id/files/output/*name`, `transport: binary` | None          |
| `library-documents.v1` (added) | `GET /documents/:document_id/files/:name`, `transport: binary` | None          |

- **Naming:**  Follows the names written by the frontend team (`frontend/packages/api/src/credentials.ts`, `providers.ts`, `fonts.ts`, `sync.ts`, `backups.ts`, `auth.ts`).
  Names starting with `fetchXxx` in the frontend code will be changed to `getXxx` according to the glossary example: `fetchSyncStatus` → `getSyncStatus`, `fetchBackupStatus` → `getBackupStatus`, `fetchAuthSession` → `getAuthSession`. The frontend has not yet implemented callers for `getCredential` and `deleteCredential` (the `deleteCredential` endpoint was removed in Batch 2, and no code used it). These will also follow the same naming convention.
- **`client_name` is omitted:**  `/health` is not under `/api/v1`. The frontend generator only creates addresses starting with `/api/v1` (including `client_name` will cause the generator to throw an error).  `/uploads` is a multipart request, and the generator only sends JSON. The frontend uses XHR to upload progress.  The file download endpoints are `binary`, and the generator does not generate them. The frontend uses the address (`jobOutputFilePath`, `documentSourcePdfPath`) to open them. These endpoints still have a schema returned, which the frontend can use for type checking.
- **Request side:** `additionalProperties: false` (using `deny_unknown_fields`); Null values follow serde conventions: `Option` fields have `null`, `String` fields have `#[serde(default)]` (fields with `null` will result in a 400 error). All keys are written on the response side (serde will serialize them), and `required` includes all keys.
- **Status codes:**  The `status` for validation endpoints will be fully documented in the code (including the `quota_exceeded` added on 2026-11-23), but will be written as strings with descriptions, not as an enum. The documentation specifies "future values may be added, and the UI should check for `ok`". Hardcoding an enum would be a breaking change. `http_status` and `provider_code` will follow the existing meanings in `ProviderProbeView` / `DeepSeekBalanceView` (defined on 2026-11-23).
- **`/health` version and build:** These will be added in the branch `feat/api-response-headers`. Here, they are defined as optional properties (not in `required`), allowing them to be omitted in rust_api tests. Once merged, the tests will still pass, and they can be made required later.

## 3. Mapping Real Responses to Contract Definitions

Following the style of `library_documents_contract.rs`, in rust_api tests, make real requests to the application and verify the response against the definition in `backend/contracts/`.  Field types for request bodies will be taken from the `serde` `deny_unknown_fields` errors and compared to the contract:

| Test                     | Verified Response                                     |
|--------------------------|-------------------------------------------------------|
| `api_tests::credentials_contract` | 5 credential endpoints; `CreateCredentialInput`, `UpdateCredentialInput`, `DeleteCredentialQuery` |
| `api_tests::provider_probes_contract` | 3 validation and 1 balance endpoint for local mock providers (open the loopback address for single-machine testing); 3 request types.  Does not interact with real provider services. |
| `api_tests::platform_settings_contract` | Font list; Synchronization (both backends share the same folder, with values for `peers` and `last_run`); Backup (backup, restore, delete); Health check; `SyncSettingsInput` |
| `api_tests::settings_misc_contract` | Authentication status (single-machine, multi-user login before and after); Upload a PDF file. |

The audit also identified endpoints that are in use but without contracts.  These will be added to the existing interface tests to verify them:

- `reader-data.v1`: 6 out of the 7 endpoints (previously only `JobFilesView` was verified): Markdown (`jobs_markdown.rs`), Region (`jobs_reader/regions.rs`), Metadata (`jobs_reader/metadata.rs`), Live Translation Layout, Single-Page Snapshot, and the `data` field for SSE push (`live_translation.rs`).
- `library-documents.v1`: The 3 translation version endpoints (`translation_versions.rs`).
- `job-data.v1`: The 2 endpoints (`job_data.rs`).

A new test `job_view_contract::assert_contract_view` will be created:  Keys that are not `required` in the contract (which Rust skips using `skip_serializing_if`, like `reading_order` and `sub_type` in the region) are allowed to be omitted, but all other key sets must match the contract. Any keys present in the response that are not in the contract will result in a test failure.

## 4. "In Use But No Contract" Frozen List

`backend/api/src/api_tests/route_manifest.rs` has `IN_USE_WITHOUT_CONTRACT` (method, address, reason) and the test `in_use_endpoints_without_contract_only_shrink`:

-  Used addresses (`by(web)` or `by(desktop)`) in the registry (old addresses (`old`) are not counted, as contracts should only contain current addresses) must either be in a contract endpoint list or on this list (with a reason). Otherwise, the test will fail: Frontend teams must add new interfaces to a contract before adding them to this list.
- Interfaces on this list that now have a contract (or have been removed, changed to an old address, or are no longer used by the frontend) will also cause the test to fail: This prevents accidental omissions.
- This list is located in `route_manifest.rs`:  This provides consistency checks between contracts and the registry (`contract_endpoints_are_registered`), and shares the function for reading contract endpoint lists.

**After completing section 1, the list is empty:** The file download endpoint has been registered with `transport: binary`, which is considered part of the contract.  In the future, if there are interfaces that should not be in a contract (e.g., internal probes only for desktop clients), they will be added to this list with a reason.

A reverse check: Removing the endpoint list for `uploads.v1` will cause the test to fail and list `POST /api/v1/uploads`. Adding an entry for `GET /api/v1/fonts` to the list, which already has a contract, will cause the test to fail and list it.

## 5. Frontend Tasks

- Regenerate the client: `npm --prefix frontend/packages/api run generate:client` (this will create new files: `src/generated/credentials.ts`, `provider-probes.ts`, `platform-settings.ts`, `auth-session.ts`, totaling 19 functions; see section 2 for the names).  Before this, the frontend test `src/generated` vs. contract endpoint list will fail.
- Replace the hand-written requests (in batches): `credentials.ts`, the 4 validation endpoints in `providers.ts`, `fonts.ts`, `sync.ts`, `backups.ts`, and `auth.ts`'s `fetchAuthSession`.  The hand-written types can be replaced with the types from `@retainpdf/contracts/<contract-name>`; The `listFonts` endpoint uses a hand-written version that is compatible with `{fonts: [...]}`, and the backend always returns an array.
- See [Backend Changes Handoff](../../../core/frontend/backend-changes-handoff.md) for detailed handoff information.

The interface behavior has not changed; only the contract and tests have been added.