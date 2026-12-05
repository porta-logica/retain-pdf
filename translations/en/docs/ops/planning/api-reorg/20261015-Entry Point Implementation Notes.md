> English translation of [docs/ops/planning/api-reorg/20261015-入口实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261015-入口实现记录.md). The Chinese original is authoritative.

# Entry Point Implementation Records

> Date: 2026-10-15
> Branch: `refactor/api-entry`
> Approach: Following step 4 of section 6 in [Modular Monolith Decomposition Plan](20261015-modular-monolith-package-splitting-plan.md): "Entry Points: Reduce to a single submission function."

## Previous Implementation

Previously, creating new jobs involved five separate functions, each duplicating the same sequence of steps:

| Function | Usage |
|---|---|
| `create_translation_job` | `POST /jobs` (non-OCR), library translation, retries, continuation |
| `create_ocr_job` | `POST /jobs` (`workflow=ocr`) |
| `create_ocr_job_from_upload` | `POST /ocr/jobs`, library OCR |
| `create_translation_bundle_job` | `POST /translate/bundle` |
| `create_ocr_ambiguity_recovery_job` | Two recovery methods after OCR results are uncertain |

Additionally, local restarts (re-renders, local re-renders, local refinements) directly called `start_job_execution`. OCR retries required manually adding the ownership information after the task was created. When creating tasks in the library, the task was associated with the corresponding book and then verified.

The sequence of steps involved was: setting default stack values, switching to the platform model for multiple users, validating and creating the task based on the workflow, importing credentials from plaintext keys into the credential repository, adding usage locks, persisting to the database (pre-deducting page quota), associating with the book, and then launching the job. These steps were not always implemented identically across the functions, as detailed in the "Fixes Made Along the Way" section below.

## Current Implementation

- **A single submission function:** `services/jobs/creation/submit.rs`'s `submit_job(deps, NewJob)`.
  This single function now contains the entire sequence of steps. Differences in the entry points are handled within the `NewJob` object:
    - `with_upload(upload)`:  The file is sent with the request (`/ocr/jobs`, `/translate/bundle`) and is first saved as an upload before being submitted.
    - `derived_from(job)`:  OCR retries only include the upload; if the upload is not associated with a book, the ownership is inherited from the source job.
    - `for_document(book)`:  Submissions initiated by the library create the task and then verify that it is indeed associated with the correct book.
    - `resolving_ocr_ambiguity(...)`: OCR ambiguity recovery is performed in the same transaction as "the OCR processing on the source job has already been completed" and is not billed.
- **Local restarts** are handled by a separate function, `relaunch_in_place`, which only accepts tasks that have already been persisted to the database. Tasks that have not been persisted result in an error.
- `JobsFacade` now includes `create_document_submission` for both library translation and OCR.
- `creation/bundle.rs`, `BundleBuildDeps`, and `launcher::start_job_execution` have been removed.
- **Preventing Regression:** `check_architecture.py`'s `check_job_entry_ownership`.  Except for `creation/submit.rs`, code in `services/`, `routes/`, and `app/` is not allowed to directly call `persist_job_with_resources`, `create_ocr_recovery_job_state`, or `runtime.launch`.  Three unit tests have been added to enforce this.

## Ensuring No Change in Behavior

Before making any code changes, a snapshot of the results of each entry point for task creation was taken and stored in `backend/api/docs/submissions.txt` (`bf8340dd`).  This snapshot contains 25 different scenarios:
- Various workflows and error conditions for `/jobs`.
- `/ocr/jobs` and `/translate/bundle`.
- Retries, continuations, and local re-renders.
- Two methods of OCR ambiguity recovery.
- Library translation and OCR.
- Switching to the platform model in a multi-user environment, pre-deducting pages, and insufficient page quota.

For each scenario, the following information was recorded:
- The response.
- The request to persist the new task to the database.
- The ownership and associated book.
- Events.
- Changes to the credential repository.
- Changes to the page quota.

After making changes, the snapshot was regenerated. Only one line changed, which was the intentional fix described in the following section.

## Fixes Made Along the Way

1. **In multi-user mode, `/translate/bundle` was storing the user's key in the credential repository.**
   - In other entry points, the system first switches to the platform model and then imports the credentials.  This entry point missed the "switch to platform model" step, so the user's key was first imported into the credential repository before being persisted. This caused the key to be updated to the platform's key during persistence.
   - Now, the system consistently switches to the platform model first. This change changed `credentials: +2` to `+0` in the snapshot.
   - This interface is not usable by website accounts in a multi-user environment and only affects administrators.
2. **When `/ocr/jobs` is called without specifying a `workflow`, the platform configuration is determined based on the `book`.**
   - In a multi-user environment, if the platform is not configured with a translation model, even a submission for just OCR will be rejected.
   - Now, this entry point first sets the `workflow` to `ocr` before proceeding, requiring only that the platform be configured with OCR.
   - The persisted task is the same as before. This entry point is also not usable by website accounts in a multi-user environment and only affects administrators.

## To Do

- Step 5: Break the dependency cycle between jobs, merge, and derived artifacts.
- The upload functionality (`POST /uploads`) itself has not been modified.  `/ocr/jobs` and `/translate/bundle` use `store` (associated with the local account) to store files, while `POST /uploads` uses `store_for(account)`.  Because website accounts cannot use these file-based entry points in a multi-user environment, this has not yet had an impact.  These entry points will need to be changed to use `store_for` when they are made available to website accounts.