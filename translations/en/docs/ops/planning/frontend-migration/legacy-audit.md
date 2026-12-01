> English translation of [docs/ops/planning/frontend-migration/legacy-audit.md](../../../../../../docs/ops/planning/frontend-migration/legacy-audit.md). The Chinese original is authoritative.

# React Migration: Reachability Audit of Legacy Code (Phase 0 Output)

Objects of the audit: `src/js/job/` (14 files), `src/js/job-status/` (54 files), `src/js/status-detail/` (5 files).
Method: Using esbuild metafile to determine the reachable set from three real entry points (app-bundle-entry.js / reader/index.js / job-detail/index.js), combined with a reverse import graph and a DOM API scan.

## Conclusion

| Tree | Live VMs | Live Views | Only Test References | Dead Code | Total |
|---|---|---|---|---|---|
| job/ | 14 | 0 | 0 | 0 | 14 |
| job-status/ | 45 | 0 | 3 | 6 | 54 |
| status-detail/ | 5 | 0 | 0 | 0 | 5 |
| **Total** | **64** | **0** | **3** | **6** | **73** |

**The three trees contain core logic that should be preserved during the migration; they are not dead code.** All reachable files are purely view-model/adapter code and do not involve DOM rendering (DOM views are located in components/, ui/, job-detail/view.js, etc.).

## Phase 4 List of Files to Delete (9 files, forming isolated subgraphs, can be deleted together)

**Unconditionally Deletable (6 files, zero references or only referenced by dead files):**
- src/js/job-status/stage-presentation-event.js (root of the subgraph)
- src/js/job-status/stage-presentation-fallback.js (completely isolated)
- src/js/job-status/stage-presentation-event-context.js
- src/js/job-status/job-stage-progress-strategy.js
- src/js/job-status/stage-progress-selection.js
- src/js/job-status/stage-progress-view-data.js

**Only referenced by tests/job-stage-contract.test.mjs (lines 10-12 import) (3 files):**
- src/js/job-status/canonical-stage-snapshot.js
- src/js/job-status/job-stage-event-selection.js
- src/js/job-status/main-lane-stage-selection.js

Deleting these 3 files requires synchronization with the corresponding test; if the test is kept, these 3 files should also be retained.

## Notes
- `job/action-model.js` and `job/artifacts.js` contain guarded `window.location.href` reads (URL construction, not DOM rendering) and are considered live VMs due to heavy references from live code; they are not within the scope of deletion.
- There are no dynamic `import()` statements pointing to the above 9 files (verified).