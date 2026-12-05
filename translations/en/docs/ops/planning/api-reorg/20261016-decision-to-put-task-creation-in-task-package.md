> English translation of [docs/ops/planning/api-reorg/20261016-建任务归任务包的决定.md](../../../../../../docs/ops/planning/api-reorg/20261016-建任务归任务包的决定.md). The Chinese original is authoritative.

# Decision: Keeping Task Creation within the Task Package

> Date: 2026-10-16
> Modified: Section 3 of the "[Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md)" regarding the package structure.
> Reason: "Task creation was not moved into the entry package" in the "[Implementation Record for Entry Package Decomposition](20261016-entry-point-package-splitting-implementation-notes.md)".

## Decision

1. **Task creation will remain within the `retain-pdf-jobs` package. The `retain-pdf-ingest` entry package will only handle uploads.**
   - Previously, Section 3 of the plan proposed moving the following components into the entry package:
     - `jobs/creation`;
     - `jobs/validation`;
     - `jobs/launcher`;
     - `jobs/snapshot_factory`;
     - `jobs/runtime_gateway`;
     - `jobs/ocr_artifact_reuse`.
   - This will not be implemented. These components reside under `services/jobs/lifecycle/` and will remain with the task package during the task decomposition process.
2. **The file export endpoint for tasks, `services/jobs/files/downloads`, will also remain within the task package.**
   - Section 3 of the plan previously suggested moving `jobs/downloads` into the file package. However, this was not implemented in practice:
     - It relies on dependencies from the task domain (`jobs/deps`);
     - It utilizes the task's querying capabilities.
   - The file package should be considered a sub-package of the task package. The elements that are extracted from the task package are those used by both the task and file packages, such as artifact lists, production artifacts, and download filenames.
3. **The following rules will remain unchanged:**
   - New tasks are only created using `submit_job`, and tasks are only relaunched in place using `relaunch_in_place`. The `check_job_entry_ownership` mechanism continues to manage this.
   - Task files are only accessed via the `open` operation, and the `check_artifact_path_ownership` mechanism continues to manage this.

User confirmed on 2026-10-16: "Task creation will remain within the task package."

## Rationale

The task creation code relies on several other components within the task domain:
- Dependencies: `jobs::deps` (6 instances);
- Scheduling entry point: `jobs::runtime_gateway` (2 instances);
- `jobs::query`, `jobs::presentation`, and `jobs::facade` (1 instance each).

There are two ways to move task creation into the entry package, but neither is beneficial:
- **The entry package depends on the task:** The task already depends on the entry package (task creation requires uploading), creating a circular dependency.
- **Move those components down:** Moving `deps`, `runtime_gateway`, querying, and the presentation layer would require extracting them from the task package and placing them in a layer that both the entry package and the task package can depend on.
  This effectively splits the task into two packages, which is almost as much work as decomposing the task itself. The only benefit would be that "the task creation code is in a different directory," which doesn't offer much in terms of improved boundaries.

The fact that there is "only one entry point for task creation" is already managed by the `submit_job` function and the ownership checks, regardless of which package it resides in.

## Impact on the Plan

The package structure in Section 3 of the plan should be understood as follows:

| Package | Manages |
|---|---|
| `retain-pdf-ingest` (Entry) | Uploads: Validation, page count, repair, persistence |
| `retain-pdf-jobs` | The entirety of the task, including task creation, startup, and the task's file export endpoint |

The dependency direction remains unchanged: Task → Entry, Account, Service Provider, File, Glossary; Book Repository → Task, File.