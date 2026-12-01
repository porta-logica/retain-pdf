> English translation of [docs/ops/planning/translation-versions/20261118-译文版本第一期.md](../../../../../../docs/ops/planning/translation-versions/20261118-译文版本第一期.md). The Chinese original is authoritative.

# Translation Versioning - Phase 1

2026-11-18. User: Ideally, the backend should be able to store multiple translation versions, with APIs and a database to allow the frontend to switch between them.

## Current Situation

*   Each "book" (`documents`) has multiple associated tasks (`jobs.document_id`). Each "translate this book" or "re-translate" operation creates a new task. The old task and its translation remain, without being deleted.
*   The reading interface (`/documents/:id/reading`) retrieves the **latest** task page by page to create a combined reading experience (a "merged" virtual task). Old translations are still present but cannot be accessed.
*   Manual edits to translations modify the page files of the specific task. The revision history is stored in the task's `revisions.v1.jsonl` file.
*   `documents.active_job_id` only indicates which task is displayed on the book card and does not determine which version is being read. The `document_versions` table, created on 2026-11-03, was used for AI-modified PDF versions and is not related to translations.

## User Requirements

1.  **New Translation:** When a new translation is completed, if the user has not selected a specific version, it defaults to the latest version. If a version has been selected, it remains unchanged, and only displays a notification indicating "New version available."
2.  **Partial Re-translation:** When only a portion of a page is re-translated, the remaining pages in the new version inherit the content from the original version (the user sees the entire book).
3.  **Phase 1 Limitations:** In this first phase, only the ability to hide versions will be implemented. Files will not be deleted, allowing for easy restoration.
4.  **Manual Edits:** Manual edits to translations are made within the current version (as it is now), and the version list displays "Modified in N places."

## Implementation Plan

### Database Schema (Migration v30)

*   `translation_versions(version_id, document_id, base_version_id, origin, label, hidden_at, created_at)`: One row per version.
    *   `origin` indicates the source: "translate," "retranslate," or "backfill."
    *   `label` is the user-defined name (or a generated name if empty).
    *   `base_version_id` specifies the version from which the remaining pages are inherited when only a portion of a page is re-translated.
*   `translation_version_jobs(job_id PRIMARY KEY, version_id)`: Each task belongs to at most one version. Foreign keys to `jobs` and `documents` are cascadingly deleted.
*   `translation_version_choices(document_id PRIMARY KEY, version_id, chosen_at)`: Indicates the current version for a book. If this row is missing, the system defaults to automatic selection (retrieving the latest page by page, as before).
    *   A separate table is used instead of adding columns to `documents` to allow for easier migrations (the entire segment can be re-run; tests will revert the `user_version` and then upgrade), and to avoid affecting the book's synchronization process.
*   **Backfilling:** Each existing book/translation task is treated as a version (`tv-<task_id>`). Newly created re-rendering tasks are added to the version of their source task. If a task reuses the translation of another task, its source version is the version of that task. Previously created tasks that are part of a chain are each treated as a separate version (it is not possible to distinguish between them).
*   **Multi-Device Synchronization (Phase 1):** Version information is not synchronized across devices. It is only stored locally. New tasks received from another device do not belong to any version and are read automatically as before.

### Version Assignment During Task Creation (`retainpdf-jobs`'s `link_new_job_to_document`, `VersionLink`)

| Entry Point | Version |
|---|---|
| New upload, `POST /jobs` translation task | New version (translate) |
| Re-translation (during the `retry-stage` translation phase, reusing OCR to create a new task) | New version (retranslate), source version = the version of the original task |
| Library: "Translate this book" (entire book) | New version, no source version |
| Library: "Translate this book" (only re-translate a portion of the pages) | New version, source version = the version the user is currently viewing (if selected; otherwise, the latest version is used in automatic mode) |
| Library: Translation of a book split into segments | The first segment creates a new version, while the subsequent segments are added to the same version |
| Resumption (`resume`), OCR ambiguity resolution | Added to the source task's version |
| Newly created re-rendering task | Added to the source task's version |
| Pure OCR | Not a version |
| Re-running (fine-tuning, re-rendering) | Already in a version, no changes |

Assigning a version is a best-effort process. If it fails, only a log message is recorded, and it does not affect the task creation process (similar to how it works with books).

### Reading a Version (`retainpdf-library`'s `merge::reading`, `versions`)

*   **Selection Options:** Two selection methods are available:
    *   **Automatic:** Retrieves the latest page by page (hides tasks with versions).
    *   **Specific Version:** Uses the tasks associated with that version plus the chain of source versions (up to a maximum of 32 layers).
*   **Version Mode:** In version mode, the layer number is placed at the beginning of the sorting key. This ensures that pages from the higher layer (the current version) always overlay pages from the lower layer (source version), regardless of the submission order. Within a layer, the latest page is retrieved as before (e.g., re-rendering or fine-tuning of an existing translation). The original merged table of contents is reused (fingerprints are determined by the plan, and common plans share the same table of contents).
*   **Reading Interface (`?version=`):**  The `?version=` parameter specifies the version to be read (`auto` forces automatic mode). If the parameter is not provided, the current version is read. If the selected version does not have a readable translation (it is still being translated), the automatic mode is used.
    *   The response includes the `version_id` (null = automatic).

### API (Contract `library-documents.v1`, appended at the end)

*   `GET /api/v1/documents/:document_id/translation-versions[?include_hidden=true]`: Returns a list of versions (from oldest to newest, ordered by the earliest task within the version), the current version, and `has_newer` (indicates if there are newer versions available that are not hidden). Each version includes: name (user-defined or generated, e.g., "Fine Translation · qwen3.8-flash," "Normal · deepseek-flash (pages 30-40)"), source, source version, status (running / succeeded / failed / canceled), associated tasks, the pages that have been translated, whether it is a full translation, the engine, the model, the editing model, the number of manual edits, and whether it is the current version.
*   `PUT /api/v1/documents/:document_id/translation-version` `{version_id | null}`: Switches the current version. Hidden versions cannot be selected (409).
*   `PATCH /api/v1/documents/:document_id/translation-versions/:version_id` `{label?, hidden?}`: Renames, hides, or restores a version. If the hidden version is the current version, the book reverts to automatic mode.
*   The `version_id` path parameter is registered as a nested parameter in the multi-user parameter classification. The processing function verifies that it belongs to the correct book.

## Features Not Included in Phase 1

*   Side-by-side comparison of two versions.
*   Search and bookmark functionality linked to versions (search index currently builds based on the latest page).
*   True deletion of versions (including associated task lists).
*   Multi-device synchronization of versions.
*   "Save manual edits as a new version" (the user selects to save edits to the current version).