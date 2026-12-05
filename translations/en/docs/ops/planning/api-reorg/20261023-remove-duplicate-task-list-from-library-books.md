> English translation of [docs/ops/planning/api-reorg/20261023-删library-books重复的任务列表.md](../../../../../../docs/ops/planning/api-reorg/20261023-删library-books重复的任务列表.md). The Chinese original is authoritative.

# Task List: Removing Duplicate Registrations in `library-books.v1`

2026-10-23. Following up on the note left in [Contract Phase 1a: Add Function Names](20261022-add-function-names-to-contract-phase-1a.md).

## Background

The `GET /api/v1/jobs` endpoint is registered once in both `job-status.v1` and `library-books.v1`.  The `client_name` (for `listJobs`) is only defined in `job-status.v1`.
The entry in `library-books` is retained because the generator only exports definitions used by the endpoint. Removing it would prevent the export of 14 types: `JobListView`, `JobProgressView`, etc., from `@retainpdf/contracts/library-books`. The frontend `frontend/web/tests/contracts/library-books-contract.test.mjs` previously read `JobProgressView` from the generated `library-books.ts` file. The frontend was refactored in `refactor/api-client-phase1-migrate` (e9fbab5a) to read `job-status.ts` instead, so this entry can now be removed.

## Decision

- Remove the `GET /api/v1/jobs` endpoint entry from the `library-books.v1` contract (in both image versions). This contract will only contain the `DELETE /api/v1/jobs/:job_id` endpoint (for `deleteJob`). The generated `library-books.ts` will only export `LibraryDeleteQuery` and `LibraryDeleteResultView`, and the frontend request functions will remain unchanged.
- **Keep the task list definitions in JSON for now:** The frontend has two tests that still directly read the definitions from `library-books.v1.schema.json` – `library-books-contract.test.mjs` reads `JobProgressView`, `JobStatusKind`, `WorkflowKind`, `JobListItemView`, and `JobStageSnapshotView`, while `job-failure-brief-contract.test.mjs` reads `JobFailureBriefView`.  Since the backend will not modify the `frontend/` directory, the definitions will not be removed in this iteration. The `contracts/tests/job-definitions-parity.test.mjs` test will continue to ensure consistency between these definitions and those in `job-status.v1`. Once the frontend tests are updated to read `job-status.v1.schema.json`, these 14 definitions and the consistency test can be removed, along with the task list verification in the `rust_api job_view_contract` related to `library-books`.
- **Remove the definitions after the frontend changes are complete in the same branch:** The frontend branch `test/contracts-read-job-status-schema` (8fa12fba) modifies the two tests to read `job-status.v1`. After this branch is merged, the 14 definitions will be removed (from both image versions).  Only `LibraryDeleteQuery` and `LibraryDeleteResultView` will remain in `definitions`. The `job-definitions-parity.test.mjs` test will be removed, and the `package-boundary` test will be updated to assert that the only definitions for `library-books` are these two, and that it no longer copies them from elsewhere. The three task list verifications related to `library-books` in the `rust_api job_view_contract` will also be removed, and will only verify `job-status`. The generated TS files will remain unchanged.
- Contract Tests: The `endpoint-client-names` test will be updated to assert that `library-books` does not contain the `GET /api/v1/jobs` endpoint. The `package-boundary` test will assert that task list types are only exported from `job-status` and not from `library-books`.
- Documentation: The `JobFailureBriefView` reference in the documentation pointing to `library-books` will be updated to point to `job-status` (in `docs/api/01-任务/03-任务列表.md` and `docs/core/api/index.md`).

The behavior of the API will remain unchanged.