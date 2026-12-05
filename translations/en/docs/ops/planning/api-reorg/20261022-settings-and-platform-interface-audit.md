> English translation of [docs/ops/planning/api-reorg/20261022-设置与平台接口审计.md](../../../../../../docs/ops/planning/api-reorg/20261022-设置与平台接口审计.md). The Chinese original is authoritative.

# Settings and Platform API Audit

> Date: 2026-10-22
> Branch: `docs/settings-platform-api-audit` (Documentation only, no code changes)
> Scope: The third section after Tasks and Book Repository, covering 34 APIs:
> - 5 Provider APIs, 5 Credential APIs, 1 Usage API;
> - 8 Glossary APIs;
> - 4 Backup APIs, 4 Synchronization APIs, 1 Upload API, `/health` and `/ready` endpoints, and 4 internal Model Executor APIs.
>
> Excluded: AI (user indicated to defer, `/internal/agent/*` included), Account and Admin (multi-user functionality is frozen).
> Details (each entry includes location, current status, suggestion, and impact on the frontend):
> - [A. Provider, Key, and Usage APIs](20261022-settings-and-platform-interface-audit-details/A-provider-keys-and-usage.md)
> - [B. Glossary APIs](20261022-settings-and-platform-interface-audit-details/B-glossary.md)
> - [C. Backup, Synchronization, Upload, and Internal APIs](20261022-settings-and-platform-interface-audit-details/C-backup-sync-upload-and-internal.md)

## Implementation Approach

- The tasks are divided into three groups, with a proxy for each group. Only read the code (main commit 35043e3f), no tests were run, no interfaces were called, and no files in `data/` were accessed.
- The checks are similar to the previous Task and Book Repository audit (address, return structure, error rules, contract, documentation, caller, correctness). This time, two additional checks are added:
    - Security: Whether secrets appear in the returned data, logs, or error messages, and whether path parameters can be used for directory traversal.
    - External Network Requests: Whether requests timeout, and whether they block asynchronous threads.
- Entries marked "Verified" have been reviewed by me against the code.

A total of 37 entries: 4 High, 16 Medium, and 17 Low priority. The entries are re-categorized below based on "How to fix it," not by group.

## I. Issues That Are Definitely Incorrect and Should Be Fixed Immediately (No Impact on Frontend)

| # | Issue | Location | Verification Status |
|---|---|---|---|
| 1 | **During task creation, the request can specify the local OCR command to be executed.** The `/providers/ocr` endpoint lists `local` options.command as a fillable option. The `ocr.options` in the task creation request overrides the default configuration. The pipeline uses this with all backend environment variables. This allows arbitrary code execution on the server by POSTing to `/jobs` from a local machine. <br>Fix: Separate options into "Client Fillable" and "Server Only" (`command`, `raw_provider`, and configurations with `env`). Return a 400 error if a client sends a field from the "Server Only" category. The frontend does not send these fields. | A2 | Verified: `provider_options_for_stage` overrides directly regardless of source; this is inferred from code review, not from actual execution. |
| 2 | **`GET /credentials?include_values=true` returns all keys, including plaintext OCR and translation keys.** The frontend stopped using this parameter on 2026-09-16 (only used for testing, which checks for "ability to retrieve plaintext"). The registry, `api-spec/credentials.md`, and error convention all state that plaintext should not be returned. <br>Fix: Remove this branch and the `secret` field. Reject unrecognized query parameters. The `includeValues` and `secret?` parameters in `credentials.ts` on the frontend can be removed. | A1 | Verified: `list_credentials_with_values` |
| 3 | **If a backup or immediate synchronization request is interrupted, the lock is released, but the process continues.** The lock and the "pause synchronization" guard are tied to the request. When the request is interrupted, the lock is released, and the database migration and synchronization continue: <br>• Synchronization may start a new round during the recovery period; <br>• Post-recovery reconciliation hooks are not executed; <br>• `running` remains at `true`, potentially disabling "instant backup" for up to 24 hours. <br>This is triggered by timeouts in the settings page and the CLI (600 seconds). Fix: Wrap the entire process in `tokio::spawn` so that the request only waits for the result. | C1 | Verified: `blocking()` only sets `running` back after the `.await` call. |
| 4 | **Only checks for "are there any running tasks" once before recovery.** After checking, it waits for synchronization and creates a backup before recovery. During this time, new tasks, AI document changes, and uploads are included, overwritten during the database migration, and the worker continues running. Additionally, structure upgrades, synchronization accounting resets, and PID cleanup are committed separately and do not roll back in case of failure, resulting in a 500 error while the database has already been migrated. <br>Fix: Perform these steps on the replica before migrating. Check again before migrating. | C2, C3 | |
| 5 | **WebDAV passwords are stored in plaintext in the database and included in every backup (default permissions, gzipped).** The credential database requires permissions of 0600. <br>Fix: Before compressing the backup, delete this entry from the replica created by `VACUUM INTO`. The backup file should be created with permissions of 0600. The recovery process preserves the synchronization settings from before the recovery, so it is not affected. | C4 | |
| 6 | **MinerU validation loses the error chain ( `err.to_string()` ).** Invalid, expired, and timed-out tokens all report the same error: "Failed to complete MinerU validation, please try again." Paddle uses `downcast` and does not have this issue. | A3 | |
| 7 | **External network probes experience timeouts and redirects.** <br>• MinerU and Paddle validation take 120 seconds (Paddle also retries 3 times), while the frontend only waits 30 seconds; <br>• `sync/test` uses the official synchronization client, with a maximum duration of 30 minutes per request, 3 retries, and 5 requests per test; <br>• Probes follow redirects, and Anthropic's `x-api-key` is carried over to the redirected address. Model executor has `Policy::none()`. | A4, A5, C5 | |
| 8 | **Incorrectly reports glossary errors as 404.** Attempting to create a task with a non-existent glossary also results in a 404 (should be 400). | B7 | |
| 9 | **Glossary PUT operations perform an upsert.** PUT and DELETE operations can overwrite deleted entries. Change to an `UPDATE` operation. If the record does not exist, return a 404. (Version number should be added in the next section). | B6 | |
| 10 | **Export to CSV: Cells starting with `=`, `+`, `-`, or `@` are not protected against formula injection.** No BOM is included, resulting in garbled Chinese characters in Excel. No `Content-Disposition` header is included. | B8 | |
| 11 | **Asynchronous functions directly execute SQLite, file I/O, file locks, and subprocesses.** This occurs in the credential (5), glossary, `GET /backups`, `GET`/`PUT /sync`, `/health`, and internal Model Executor APIs. Wrap these in `spawn_blocking`. | A6, B9, C6 | |
| 12 | **Several missing validation checks:** <br>• Glossary: Incorrect regular expressions are saved but never match. The `context` field has no length limit. JSON interfaces silently change unrecognized `level`/`match_mode` to default values. Corrupted glossary entries silently become empty tables. <br>• `PUT /sync` fails, but some data has already been written. <br>• Usage: A malformed timestamp in the ledger can cause the entire usage page to return a 500 error. <br>• Failed recoveries first save a "before recovery" backup and clean up 3 copies. Repeated failures can cause the actual "before recovery" backup to be overwritten. <br>• The entire file is read into memory before its size is checked, and it is copied again. | B10, C9, A11, C8, C10 | |

## II. Changes Based on Defined Rules (No Impact on Frontend, Only Additions)

- **409 responses should include a `reason` field:** Missing in credentials, backups, and synchronization. Failed backups and backups from new versions currently return 400, which should be 409 according to the 400/409 division (A7, C7).
- **Reject unrecognized fields:** Validation interfaces, credential lists, glossary lists, queries, and the request body for `PUT /sync` (A8, B9, C9).
- **List endpoints without pagination should be documented:** `/glossaries`, `/credentials`, `/providers/ocr`, and `/backups` are small lists. Add a note in `03-pagination.md` stating "No pagination." The glossary endpoint with an empty `?q=` query currently returns an empty table. Change this to return no results. (B9, A12, C13).
- **Use a unified error envelope:** Model Executor internal APIs use native axum `Json`/`Path`. Errors do not go through the unified envelope and the request body is parsed before authentication. The `/ready` endpoint returns a 503 error with a `code` of 0 (C11, C12).
- **Add an optional version number to Glossary PUT:** Add an `expected_updated_at` field to the request body. If provided, compare it to the current timestamp. If not provided, the behavior remains the same. The frontend and AI `term-set` functionality currently perform a full read, modify, and write operation. When both sides modify the same data, the write operation will overwrite the previous write (B6).

## III. Issues Requiring User Input

| # | Issue | Suggestion | Impact on Frontend |
|---|---|---|---|
| 1 | **Glossary semantics during re-runs and retries (B1, High Priority).** The task request stores a merged glossary snapshot. During re-runs and stage retries, this snapshot is copied again and parsed. The previous snapshot is treated as an "inline term" and overrides the current table: <br>• Translations that have been modified (including AI `term-set` changes) do not take effect; <br>• Deleted terms reappear; <br>• If the table is deleted, the re-run returns a 404; <br>• The count is distorted, and a 400 error is returned when the merged table exceeds 200 entries. <br>Currently, it neither uses the snapshot from that time nor the current table. | **Use the current table during re-runs, and preserve user-defined inline entries:** Store the actual inline entries separately (add a `glossary_inline_entries` field). During a re-run, restore the inline entries before parsing. If the task request does not have this field, use the old behavior. Return a 409 `glossary_missing` if the table has been deleted. An alternative is to "always use the snapshot from that time," which makes the result reproducible but prevents seeing the effects of changes to the table. | No changes to the fields; the 404 for a deleted table during re-run should change to 409, which can be indicated with a `reason`. |
| 2 | **Glossary PUT operations overwrite fields not displayed in the frontend (B2).** The PUT operation replaces the entire record. The frontend only sends `name` and `entries`. All other top-level fields (`description`, `source_lang`, `target_lang`) are cleared, and `enabled` is reset to `true`. The `context` field for glossary entries is lost when imported and not saved back. Furthermore, the `enabled` field is not considered when creating tasks. | • Backend: Fields not present in the request will retain their original values (`name` and `entries` are still required). <br>• Frontend: The `context` field should be included in the row editing interface and saved back as is (the column can be hidden initially). <br>• Tables with `enabled=false` should return a 400 error. Add a `?enabled=true` query parameter to the dropdown selection. | Requires changes to: `glossaries-store.ts` in three places. |
| 3 | **Glossary deduplication only uses a lowercase version of the source term as a key (B3).** The same term, differentiated only by `context`, will be silently merged into the last occurrence. The interface still returns 200. Python uses a different set of keys for determining "the same term." | Change the key to "case-sensitive exact match + `context`." Use the same key for inline overrides. Add a `duplicate_count` field to the response when exporting to CSV. Terms that were previously suppressed will reappear. | Add a single field. |
| 4 | **The column order in the CSV paste prompt does not match the order in the glossary table, and a 400 error is returned if only the source term is provided (B4).** Change the placeholder in the frontend to match the backend column order. The backend should not change the default column order. Add a row number to the error message. | Change only the frontend placeholder to match the backend column order. The backend should not change the default column order (minimal impact). The backend should also add a row number to the error message and treat the file as TSV if the first row contains a tab. | Requires a change to: `GlossaryImportPanel.tsx:22`. |
| 5 | **Missing caller interfaces:** <br>• `POST /glossaries/import`: Accepts JSON instead of CSV and duplicates the functionality of POST and PUT (B5); <br>• `POST /internal/model/jobs/:job_id/capability`: Sends the token directly in the process during runtime (only used for testing) (C11); <br>• `GET /providers/ocr`: The frontend uses a hardcoded copy (A12); <br>• Credential APIs: The frontend `createCredentialVault` is not used. The `GET /credentials/:ref` and DELETE endpoints are also not called (A10). | • Delete `import` and `capability`. <br>• Keep `/providers/ocr` and add a contract `ocr-providers.v1`. Do not list default values for "server only" options. <br>• Keep the credential APIs (used for AI mode and external integration) and add a note in the documentation stating when replicas of credentials imported during task creation are cleaned up. PUT operations should not allow changes to the `kind` field. | No changes. |
| 6 | **Single-machine mode CORS is too permissive, and the default key for the development stack is publicly exposed (`dev-local-key`).** This allowed arbitrary websites to call local APIs with this key, which escalated the severity of issues 1 and 2 from "local program can do it" to "any website can do it." This applies to more than just these two interfaces. | Create a separate item under authentication: In single-machine mode, only allow requests from the local machine and the desktop shell. Before making changes, verify the origin used by the desktop shell, `file://`, and the development stack. | To be determined. |

## IV. Contract

- None of these APIs have schemas, and the frontend types are handwritten.
- It is recommended to add the schemas after the changes in sections I and III are finalized: `glossaries.v1` (sections I 1, 2, 3 will change requests and responses), `ocr-providers.v1`, and the responses for credentials and backups/synchronization.
- The `MineruTokenValidationView` type is used by three different services, but the `status` values are different, and `provider_message` is not truncated (A9). Standardize these when creating the contracts.

## V. Documentation

- The `/health` and `/ready` endpoints lack documentation. The statement that "/health" is exempt from authentication is incomplete (C12).
- The `GET /usage` endpoint is not documented in `docs/api/` (A11).
- Several parts of the glossary documentation are inconsistent with the code. Add sections on "limits" and "snapshot and re-run" to `docs/api/04-翻译/03-术语表.md` (B11).
- Add a note to the credential documentation about when replicas of credentials imported during task creation are cleaned up (A10).

## VI. Known Issues

- Copies of the same PDF are stored multiple times when uploaded (Book Repository audit C11): No change.
- Local models cannot be validated, and private network interception only looks at the literal address (A13): This should be addressed by allowing localhost and private networks in single-machine mode. The multi-user functionality is frozen, so this is only noted.
- The queue counters for `/health` and `/ready` are visible to the public network in multi-user mode: The multi-user functionality is frozen, so this is only noted.

## Suggested Order of Implementation

1.  First, fix issues 1 and 2 in section I (local OCR commands and plaintext credentials) with regression tests. Then, after section III, implement item 6 (CORS).
2.  Divide the remaining issues in section I into two or three branches based on the packages:
    - Backups and synchronization (3, 4, 5, and 7's `sync/test`, and 12's synchronization and backups)
    - Provider probes (6 and 7's probes)
    - Glossary (8, 9, 10, and 12's glossary), and implement sections III 1-4 together.
3.  Implement the asynchronous threads and rules from section II along with their respective packages.
4.  Implement the contracts last.