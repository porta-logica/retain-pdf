> English translation of [docs/api/01-任务/05-删除任务.md](../../../../../docs/api/01-任务/05-删除任务.md). The Chinese original is authoritative.

# Delete a Job

`DELETE /api/v1/jobs/{job_id}` (Added 2026-10-19, part of the `lifecycle` for jobs).

This endpoint deletes a job and its associated OCR sub-task ( `{job_id}-ocr`, if it exists).  The following information is preserved: document rows, uploads, and the original PDF.  The "active job" for the book (`active_job_id`) is updated to point to the remaining job(s).  The full-text index is rebuilt based on the remaining job(s). To delete an entire book, use `DELETE /api/v1/documents/{document_id}`.

Any job within a workflow can be deleted, including standalone OCR jobs. Previously, only the bookshelf could delete these, which resulted in a 404 error because the bookshelf treated OCR jobs as "not books."

The following are deleted: the job record and its associated artifacts, events, the job directory (`<data_directory>/jobs/{job_id}`), the download cache (`<data_directory>/downloads/{job_id}.zip`), and the `{job_id}-ocr` sub-task (if it exists).  Rows related to this job are removed from the full-text index, and the index is rebuilt based on the remaining successful jobs for that book.  Uploaded source files are not deleted. Managed credentials imported via inline keys during job creation are also deleted if no other jobs are referencing them (see [Credentials](../14-Credentials/01-Credentials.md#建任务时内联的密钥)).

## Request

| Parameter | Location | Description |
|---|---|---|
| `job_id` | Path | The ID of the job. |
| `force` | Query String, Default: `false` | `true`: Cancels the job (if running) before deleting it; also deletes the job even if other jobs are using its artifacts. |

Other parameters in the query string will result in a `400` error (starting 2026-11-24; previously, they were silently ignored.  A misspelled `forse=true` will be treated as if the `force` parameter is not present).

## Response

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "deleted": true,
    "job_id": "20261019120000-abc123",
    "removed_paths": ["/…/jobs/20261019120000-abc123", "/…/jobs/20261019120000-abc123-ocr"],
    "removed_child_jobs": ["20261019120000-abc123-ocr"]
  }
}
```

Contract: `contracts/library-books.v1.schema.json`'s `LibraryDeleteResultView` (called `JobDeleteResultView` in Rust; the name is retained from the bookshelf era). `removed_paths` contains server-side paths and is only for debugging; the frontend should not read these.

## Errors

| Status | When |
|---|---|
| `400` |  Parameters in the query string other than `force` are present (checked before 404). |
| `404` | The job does not exist (in multi-user mode, jobs belonging to other users also return 404). |
| `409` | Without `force`, there are queued or running jobs within the deletion scope; `error.details.reason = "job_active"`. |
| `409` + `reason: "job_has_dependents"` | Without `force`, other jobs are using the artifacts of the job being deleted: the `source.artifact_job_id` of another job points to it (e.g., a rendering job or a translation job that reuses the OCR), or the parent job `P` still exists while the OCR sub-task `P-ocr` is being deleted.  The `message` lists which jobs are using the artifacts. |

When `force=true`, deleting a running job follows the same path as `POST /jobs/{job_id}/actions/cancel`: the cancellation is registered, the worker process is terminated, and then the rows and directories are deleted.

## Old Endpoint

`DELETE /api/v1/library/books/{job_id}` (Bookshelf Delete) was the previous endpoint for this functionality (same scope, 409 behavior, and `force` parameter, but OCR jobs would return 404). This endpoint was removed on 2026-10-22 after the frontend was updated to use the new endpoint; requests to the old endpoint now return `404` and will not delete the job.  See [Deleting the Bookshelf Old Endpoint](../../ops/planning/api-reorg/20261022-remove-old-bookshelf-URLs.md).