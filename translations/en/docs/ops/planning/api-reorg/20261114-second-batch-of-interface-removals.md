> English translation of [docs/ops/planning/api-reorg/20261114-第二批删接口.md](../../../../../../docs/ops/planning/api-reorg/20261114-第二批删接口.md). The Chinese original is authoritative.

# Second Batch of API Deletions: Usage, Quality Issues, and Reading Regions for Individual Tasks

2026-11-14. User decision: "Proceed with deletion."

## Which three APIs are being deleted?

| API Endpoint | Function Name in Contract | Original User | Current Status |
|---|---|---|---|
| `GET /api/v1/jobs/:job_id/reports/usage` | `getJobUsage` (`token-usage.v1`) | Usage metrics for individual tasks | Only used for viewing book usage ( `GET /documents/:id/usage`) and overall usage (`GET /usage`). |
| `GET /api/v1/jobs/:job_id/reports/quality/items` | `listQualityItems` (`job-reports.v1`) | Reading page used to highlight problematic sections | Never integrated on the frontend; same data available from `data/{dataset}` (e.g., `qa_violations`). |
| `GET /api/v1/jobs/:job_id/reader/regions/:item_id` | `getReaderRegion` (`reader-data.v1`) | Studio used to reference a paragraph (AI's `read_passage`) | Studio no longer uses this API since 2026-11-06.  If a region is needed, it can be retrieved from `reader/regions`. |

## Why can these APIs be deleted?

- **No callers in the codebase:** The frontend (`frontend/web`, `frontend/desktop`, `frontend/packages`) only contains generated request functions, with no places that actually call them.  Searches of the command-line, pipeline, and Studio repositories did not find any usages.  The manually written `QualityItem` type in `frontend/packages/api/src/quality.ts` is also not used.
- **Route usage statistics** (`data/diagnostics/route-usage.json`, accumulated since 2026-10-18, reset on restart):
    - `reports/usage` and `reports/quality/items`: 0 requests for 27 days.
    - `reader/regions/:item_id`: 9 requests.  The only possible source is Studio's `read_passage`, which was removed on 2026-11-06, and the number has not changed between 2026-11-12 and 2026-11-14.
- The original plan was to monitor usage for 14 days after implementation and then delete (discussed with the frontend team on 2026-11-12). The first two APIs have already been monitored for 27 days. The caller for the third API has been confirmed to be removed, so there's no need to wait another 14 days. All three will be deleted in a single commit, requiring the frontend to regenerate its code only once.

## What was changed?

- Removed three entries from the API registration table (`app/router/jobs/reports.rs`, `reader.rs`).  Removed the associated handler functions and only-used-by-them packages: `job_usage_view`, `quality_items_view` / `quality_items` / `QualityItemsView` / `QualityItemsQuery`, and `reader_region_item_view` / `load_reader_region_item`.  Kept `ReaderRegionItemView` (for each item in `reader/regions`).
- Removed three API definitions from two contract files: Deleted the endpoints in the contract.  Removed `QualityItem`, `QualityItemsQuery`, and `QualityItemsView` from `job-reports.v1`.  In `token-usage.v1`, temporarily kept the `job` value in the `scope` enum (it won't appear again, but the frontend `features/usage/domain/usage-view-model.ts` checks for `scope === "job"`; removing it would cause a type checking error since there's no intersection). The frontend will remove this check after the API is deleted. Regenerated `contracts/src` and `contracts/dist`.
- Snapshot: The number of APIs in `routes.txt` and the API directory decreased from 121 to 118.
- Tests: Only the tests related to the deleted APIs (individual region, concurrent single region retrieval, individual task usage loading rules, quality issue list) were modified. Existing tests for other features were updated to use different APIs (usage summary now uses `GET /usage`, small responses no longer compressed; using `reader/metadata` instead). The contract tests are pinned to prevent the deleted function names from reappearing.
- Documentation: Updated API classification, error conventions, pagination, model usage, reading API documentation, contract README, and frontend handover documentation.

## Frontend tasks

Regenerate the request functions (`getJobUsage`, `listQualityItems`, and `getReaderRegion` will disappear from `frontend/packages/api/src/generated/`) to ensure that the "src/generated is consistent with the API endpoint table" test passes. The manually written `QualityItem`, `QualityItemsView`, and `QualityItemKind` (in `frontend/packages/api/src/quality.ts`, `web/src/platform/api/domains/quality.ts`, and `mocks/quality.ts`) can be safely removed.

## Follow-up (same day)

The frontend commit `chore/api-delete-batch2-frontend` removed the `scope === "job"` check. The commit `chore/usage-scope-drop-job` removed the `job` value from the `UsageSummaryView.scope` enum in the contract. The frontend will then regenerate its code again.