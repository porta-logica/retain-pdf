> English translation of [docs/ops/planning/api-reorg/20261125-第三批删接口.md](../../../../../../docs/ops/planning/api-reorg/20261125-第三批删接口.md). The Chinese original is authoritative.

# Third Batch of Interface Deletions: Font Upload, Dataset Catalog, and Three Types of Original Report

2026-11-25. User request: "Remove 8 unused ones" (list of interfaces marked as "removable" on the backend). Before deleting, I checked the origins of each one. 5 were deleted, and 3 were kept, as detailed below.

## Five Interfaces Deleted

| Interface | Function Name in Contract | Original User | Current Status |
|---|---|---|---|
| `POST /api/v1/fonts/upload` | None | Existed before September's repository cleanup; never used in the UI. | To add a font, simply place it in the `<data directory>/fonts/` directory. |
| `GET /api/v1/jobs/:job_id/data` | `listJobDatasets` (`job-data.v1`) | Lists the datasets and fields associated with a job. | Dataset registration is now handled according to the `job-data.v1` contract; `data/:dataset` remains the same. |
| `GET /api/v1/jobs/:job_id/reports/translation-qa` | None | Used by RetainPDF's internal AI (deleted on 11-03). | The file is still saved; access it via `data/qa_violations`. |
| `GET /api/v1/jobs/:job_id/reports/layout-fit` | None | Same as above. | Access it via `data/layout_blocks`. |
| `GET /api/v1/jobs/:job_id/reports/refine` | None (`refine-report.v1` has only one entry in the endpoint table). | Same as above. | Access it via `data/refine_fixes`, `escalated`, and `refine_summary`. |

According to the routing count (`route_usage_report.py`, from the main development branch starting 2026-10-18, 38 days ago), `reports/translation-qa` was called 1 time, and all others 0 times.
The frontend, desktop shell, command line, and Python code did not use these interfaces (the desktop shell's LAN share blacklist includes `fonts/upload`, and intercepting a non-existent address is harmless, so the frontend team deleted it).

## Three Interfaces Kept (Backend list was incorrect)

- `POST /api/v1/providers/translation/ask`: Requested by the user on 2026-11-22 ("Add a new API, preferably one that can accept images (for the table layout agent)").
  Used for debugging and image viewing by the table agent, performed manually, so the usage count is 0.
- `GET /api/v1/runtime-assets`, `POST /api/v1/runtime-assets/download`: Part of the "on-demand font and Typst download" feature implemented on 2026-11-22.
  The frontend hasn't yet implemented the step of displaying the download progress (the user requested to postpone this), so the interface is on hold.

## Changes Made

- Removed five entries from the interface registration table.
- Deleted helper functions and the `upload_font` / `save_uploaded_font` / `FontsRouteDeps`, `job_data_catalog_view` / `catalog` / `JobDataCatalogView` / `JobDataDatasetInfo` / `JobDataFieldInfo`, `translation_qa_view` / `fit_report_view` / `refine_report_view` interfaces, along with three functions for reading reports, `JobReportView`, and the core package's `resolve_translation_qa`, `resolve_fit_report`.
- `resolve_refine_report` was kept (the view for the retry phase is still needed).
- Removed two contract versions: `job-data.v1` removed the directory endpoint and three definitions; `refine-report.v1` removed the endpoint table and `RefineReportView` (the `RefineReport` file structure was kept).
- Regenerated `contracts/src` and `contracts/dist`. Removed `listJobDatasets` from the function list used for contract testing.
- Updated snapshots: `routes.txt` and the interface directory now have five fewer entries.
- Testing: Only tested the deletion of these five interfaces, replacing them with 404 tests for "address not found." Tests for other features now use `data/revisions` and `reports/translation`.
- Documentation: Translated reports (changed to describe file content and where to read data from), job interface classification, fonts and runtime assets, limitations, multi-user support, error conventions, contract README, and frontend handover.
- Not changed: The file header comment in `backend/translation-classic/.../refine/report.py` still says "Rust forwarding," but it should be changed to follow the translation package rules. This will be done during the next translation package update.

## Frontend Tasks

- Regenerate request functions (the `listJobDatasets` function in `frontend/packages/api/src/generated/job-data.ts` will disappear), otherwise the code generation check will fail.
- The `/api/v1/fonts/upload` endpoint can be removed from the `lan-share.js` blacklist in the desktop shell.