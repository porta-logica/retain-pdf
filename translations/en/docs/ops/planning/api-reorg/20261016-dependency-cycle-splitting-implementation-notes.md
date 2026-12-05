> English translation of [docs/ops/planning/api-reorg/20261016-拆依赖环实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-拆依赖环实现记录.md). The Chinese original is authoritative.

# Record of Breaking Dependency Cycles

> Date: 2026-10-16
> Branch: `refactor/api-cycles`
> Plan: Section 5, items 1-3, and the first half of step 6 of the [Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md)

## The Original Situation

When the `check_architecture.py` script checks for the rule "no cycles between services," it already detected two cycles, which are recorded in `KNOWN_SERVICE_CYCLE_EDGES` (7 edges):

- Task ↔ Merge Reading ↔ Derived Artifacts: `jobs → merge`, `merge → jobs`, `jobs → derived_artifacts`, `derived_artifacts → merge`, `merge → derived_artifacts`
- Task ↔ Download Generation: `jobs → download_generation`, `download_generation → jobs`

Examining each case, there are a total of 6 references that create cycles:

| Edge                     | Location                   | Reason                                                                       |
|--------------------------|----------------------------|------------------------------------------------------------------------------|
| `jobs → merge`           | `jobs/query.rs`, `jobs/translations/edits.rs` | Recognizes and reads the virtual task (`merged-<document>-<fingerprint>`). |
| `derived_artifacts → merge` | `derived_artifacts/merged.rs`, cache directory in `derived_artifacts.rs` | The merged directory needs the merge plan; virtual task caches are stored in the merged directory. |
| `merge → derived_artifacts` | `merge/reading.rs`         | Calls to generate the merged directory.                                       |
| `merge → jobs`           | `merge/coverage.rs`         | Retrieves the completion note for a task (`terminal_completion_note`).     |
| `download_generation → jobs` | `download_generation.rs`     | Uses the `FileDownload` file handle type.                               |
| `jobs → download_generation` | `jobs/files/downloads`       | Downloads are delegated to the scheduler.                                 |

## The Current Situation

1. **Moving the logic for reading tasks by ID to `src/job_loading/`** (one level below `services`, as planned in section 5, item 2).
   - Moved from `jobs/query.rs`: `load_job_or_404`, `load_supported_job`, `load_ocr_job_or_404`, `load_ocr_job_with_supported_layout`, `ensure_supported_job_layout`.
   - Moved from `merge/reading.rs`: Logic for reading virtual tasks: `is_virtual_job_id`, `load_virtual_job`, `contributing_jobs`, the `ReadingSidecar` file, and the filename `SIDECAR`.
   - Moved from `derived_artifacts/merged.rs`: The layout of the merged directory (`MergedTranslation` - just a few paths).
   - Originally, the `Task` and `Derived Artifacts` components depended on `Merge Reading` to recognize virtual tasks. Now, they depend on `job_loading` instead.
2. **Moving the logic for generating the merged directory into `merge/build.rs`** (from `derived_artifacts/merged.rs`).  Tests were moved along with it.
   - It uses the merge plan and source from `Merge Reading`. `Derived Artifacts` only uses the generic subprocess management and cache directory, creating a unidirectional dependency.
3. **Moving `FileDownload` into `download_generation`**: The scheduler uses this type. `services::jobs` remains unchanged, and no other changes are required elsewhere.

After the refactoring:

- `KNOWN_SERVICE_CYCLE_EDGES` is cleared. Any cycles will now result in an immediate error.
- A new check, `check_job_loading_is_below_services`, has been added:  `job_loading` is not allowed to contain `crate::services`, `crate::routes`, `crate::app`, or `AppState`.
- The code was tested by intentionally writing cycles into files and intentionally creating dependencies on `services` within `job_loading`.  Both caused the new rule to trigger.  Three additional test scripts were added.

Only code was moved, and only reference paths and visibility scopes were changed. The function bodies remained unchanged. The API definition, file download process, and task entry point snapshots remained the same.

## Final Decision

- **`Merge Reading` will be placed on the library side** (as planned in section 5, item 3). It relies on `Derived Artifacts` (for generation), `job_loading` (for reading), and `Task` (`coverage` for retrieving completion notes). Nothing depends on it in reverse; only the library and routes call it.

## Differences from the Plan

- Originally, the plan was to move `terminal_completion_note` to the data structure of the `Task`. After refactoring the first two parts, the `merge → jobs` dependency was no longer part of a cycle (it's unidirectional), so this part was not modified.

## What Remains to Be Done

- Section 5, item 4: "Leave only one facade per domain."
- The frontend has reported that the original URL `/jobs/{id}/preview/pages/{n}?kind=source` for previewing the original page of a card is temporarily unavailable (the component can only get the task ID, not the book ID). Before removing the old `/preview/pages`, either keep `kind=source` or notify the frontend to pass the book ID.