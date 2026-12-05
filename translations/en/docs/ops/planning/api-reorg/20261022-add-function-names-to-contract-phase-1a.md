> English translation of [docs/ops/planning/api-reorg/20261022-契约第1a期补函数名.md](../../../../../../docs/ops/planning/api-reorg/20261022-契约第1a期补函数名.md). The Chinese original is authoritative.

# Contract Phase 1a: Endpoint Function Names Added

2026-10-22, branch `contracts/client-names-phase1a`. Following up on "[Adding Function Names and Transmission Methods to Contract Endpoints](20261022-add-function-name-and-transport-method-to-contract-endpoints.md)",
This list is from the frontend's "Phase 1 API List" (`docs/ops/planning/api-client-codegen/20261022-第1期接口清单.md`, frontend branch `docs/api-client-codegen-phase1-list`, not merged yet), specifically the 1a section: endpoints that already exist in the contract, are called by the frontend, and are missing only the `client_name` (16 entries).

## What was done

1. Added the frontend-provided `client_name` to 16 endpoints, with `transport` set to `json` (verified each endpoint and route with `route_manifest::contract_endpoints_are_registered`, which remained entirely green):
   - `job-status.v1`: `GET /jobs` → `listJobs`, `GET /jobs/:job_id` → `getJob`
   - `create-job.v1`: `POST /jobs` → `createJob`
   - `library-books.v1`: `DELETE /jobs/:job_id` → `deleteJob`
   - `job-data.v1`: `GET /jobs/:job_id/data` → `listJobDatasets`, `GET /jobs/:job_id/data/:dataset` → `getJobDataset`
   - `job-events.v2`: `GET /jobs/:job_id/progress/events` → `listJobEvents`
   - `reader-data.v1`: `files` → `listJobFiles`, `progress/layout` → `getLiveLayout`, `progress/pages/:page` → `getLivePage`,
     `reader/markdown` → `getReaderMarkdown`, `reader/metadata` → `getReaderMetadata`, `reader/regions` → `getReaderRegions`
   - `token-usage.v1`: `GET /usage` → `getUsageSummary`, `GET /documents/:document_id/usage` → `getDocumentUsage`,
     `GET /jobs/:job_id/reports/usage` → `getJobUsage`
2. The list is now pinned in `contracts/tests/endpoint-client-names.test.mjs`.

## Three questions from the frontend

1. **`GET /api/v1/jobs` is registered twice** (`job-status.v1` and `library-books.v1`). The name is only written in `job-status.v1`; the entry for `library-books.v1` is **retained** with a `note`. Reason: the generated `contracts/src/library-books.ts` only exports definitions for `input`, `query`, and `output` types. Removing this entry would break the import of those definitions from `@retainpdf/contracts/library-books` in the frontend, which is currently used by `JobListView` and `ListJobsQuery`.  The Job definitions from both sides are synchronized by `contracts/tests/job-definitions-parity.test.mjs`. The frontend will eventually switch to importing these types from `job-status` and then this entry can be removed.
2. The `ts_consumer` for `job-status.v1` still refers to the now-deleted `apps/web/src/js/job/types.ts`. This has been updated to `@retainpdf/contracts/job-status :: JobListView` / `:: JobDetailView`.
3. The **page number** for `progress/pages/:page`:  It starts from 0 and corresponds to the `page_idx` returned (the processing function reads it directly as `u32`, and returns 400 if it's not a non-negative integer). This information has been added to the `note` for this entry.

## One issue discovered by the frontend code generator

For `job-data.v1`, the `query` in the `getJobDataset` entry is a description (e.g., `fields=a,b · <field>=value...`). The code generator requires that `query`, `input`, and `output` all be type names defined in the definitions section, and it exits with an error.  The solution is:

- Add a definition `JobDatasetQuery`:  Five reserved parameters (`fields`, `group_by`, `sort`, `offset`, `limit` (1..1000, default 200)) are named; other keys are for equality filtering. `additionalProperties` is relaxed to allow strings, numbers, and booleans (`tsType` includes `undefined` to avoid conflicts between optional named properties and index signatures in TypeScript). The original description is moved to the `note`.
- Rust test `retainpdf-jobs data::tests::dataset_query_contract_names_the_reserved_params_and_limits`:  Named properties must equal `RESERVED_PARAMS`, and the upper limit and default value of `limit` must equal `MAX_LIMIT` and `DEFAULT_LIMIT`, respectively.
- Add a rule to `lint-schemas.mjs`:  For endpoints with `client_name`, `query`, `input`, and `output` must be names of types defined in this contract (this will show up as red in existing contracts that haven't been updated).

Besides this, the generated TS types haven't changed (`client_name` and `note` are not included in the generator output), and `contracts/src/job-data.ts` now includes `JobDatasetQuery`. The 16 new endpoints for phase 1b will be implemented in the next branch.