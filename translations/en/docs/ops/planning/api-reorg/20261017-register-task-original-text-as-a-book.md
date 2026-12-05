> English translation of [docs/ops/planning/api-reorg/20261017-任务原文登记成书.md](../../../../../../docs/ops/planning/api-reorg/20261017-任务原文登记成书.md). The Chinese original is authoritative.

# Task Source Documents Registered as Books

> Date: 2026-10-17
> Branch: `feat/job-source-documents` (following `main` at 0d8a73ac)
> Reason: After inventorying the old address, the frontend still has an old address `/jobs/{id}/artifacts/source_pdf`, which is used as a fallback to retrieve the original document for tasks that "cannot find a book ID".

## Decision

User decided on 2026-10-17: Follow the recommended approach and **assign book IDs to tasks that do not have them**, rather than creating a separate address for retrieving the original document based on the task.
The original document is a file associated with a book (see Section 3.2 of [Task and File Interface Organization](20261015-Organize%20Job%20and%20File%20APIs.md)). After assigning book IDs:
- All tasks will access their original documents through the book's address: `/documents/{book_id}/files/source.pdf`.
- The old address for retrieving the original document based on the task will be removed in a later iteration.

## Tasks Without Books

The book ID is the sha256 hash of the original PDF. Three types of tasks already have associated books:
- Tasks with upload records: When a task is created, it is automatically linked to a book (using `link_job_to_document`).
- Tasks derived from other tasks (e.g., re-rendering, retries, continuation): These tasks inherit the book ID of the source task.
- Backfilling during startup (`backfill_job_document_links`): This process links existing tasks to books based on upload records and source tasks.

The remaining tasks are those **created from a `source_url`**: The original document is obtained from an OCR service provider (MinerU retrieves it from the result package, Paddle downloads it by address), and no upload record is created for it.
Therefore, these tasks do not have associated books. The frontend, AI services, and command-line tools do not use this method; only direct API calls use it. Currently, none of the two local environments (single-machine and multi-user test) have any of these tasks.

## Implementation

The `job_runner` has a new file `source_document.rs` with a function called `adopt_job_source_document`. The process is similar to uploading:
- Read the original PDF and calculate its sha256 hash, which becomes the book ID.
- **If an upload with the same content already exists**: The book already exists, and the task is directly linked to it, avoiding duplication.
- **If it does not exist**:
  - The original document is copied to the upload directory, and a new upload record and book record are created. The task is then linked to this book.
  - The original document is copied to the upload directory instead of being linked to the task directory because deleting the task directory would also delete the original document.
  - The number of pages is determined by running `lopdf` on the file, as the page count in the upload record represents the number of pages in the book. A value of 0 is also counted as a valid page count.
  - In a multi-user environment, uploads and book records are created under the owner of the task.

This function is called at three points:
1. **When the OCR service receives the original document and writes it to the task** (`ocr_flow`): The original document is available in the book and file list while the task is still running. After the OCR sub-task for a translation task is registered, the parent task is also linked to this book.
2. **When the task is completed** (`lifecycle::job_document`): This is performed as a fallback if a book ID cannot be found through the other two methods.
3. **When the `rust_api` starts** (`app/jobs.rs`, in `build_state`): This is used to assign book IDs to existing tasks. Tasks without original documents are skipped. Individual task failures are logged but do not prevent the API from starting.

Two new queries have been added to the database:
- `upload_with_content_hash`: Finds uploads based on the content hash.
- `jobs_without_document`: Finds tasks that have not yet been linked to a book.

## After Completion

- Tasks with original documents will always have a book ID, and the `source.url` in the file list will always point to the book's address.
- The final `/artifacts/source_pdf` can be removed as a fallback for retrieving the original document on the frontend: the absence of a book ID indicates the absence of an original document.
- The `source` field in the backend file list will still have the old address as a fallback when there is no book ID, and this will be removed in the same iteration as the old address.

## Testing

Three new tests have been added to the `job_runner`:
- **Registering an original document as a book:**
  - The original document is copied to the upload directory, and the number of pages is accurately counted.
  - Deleting the task directory does not delete the original document in the book.
  - Registering the same document again results in no change.
- **An existing upload already exists for the same PDF:** The task is directly linked to the existing book, resulting in only one file.
- **A task without an original document:** No registration is performed. The batch registration performed during startup only processes tasks with original documents.

Additionally, the section that constructs `AppConfig` in the `job_runner` tests has been moved to `test_support::test_app_config`. This allows the process runner tests and this new test to share the same configuration.