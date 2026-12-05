> English translation of [docs/core/frontend/library-api.md](../../../../../docs/core/frontend/library-api.md). The Chinese original is authoritative.

# Frontend Integration Guide: Library Data Layer API

> Effective November 24, 2026, the external usage of the library API (book lists, create/read/update/delete operations, book task lists, reading links, translated versions, collections, tags, full-text search, deletion protection, and duplicate uploads) is documented in [`docs/api/13-书库/`](../../api/13-Library/01-Books%20and%20Documents.md). This document will only cover key points for frontend integration.
>
> Please refer to the API documentation located at `docs/api` for the definitive specifications. [See planning document](../../ops/planning/api-reorg/20261124-use-docs-api-as-source-of-truth-for-interface-documentation.md).
>
> The original content of this document (updated September 2, 2026) is available in the git history.

The fields adhere to the following contract: [`library-documents.v1.schema.json`](../../../../../contracts/library-documents.v1.schema.json). The TypeScript types are imported from `@retainpdf/contracts/library-documents`. For task lists, refer to `job-status.v1.schema.json`. All business APIs use the `X-API-Key` header. JSON responses are structured as `{code, message, data}`.

## Key Points for Frontend Developers

- **`document` represents a stable identity for a PDF document** (identified by the SHA256 hash of the file content). Uploading the same PDF multiple times will result in the same `document_id`. Therefore, "successful upload" does not necessarily mean "an additional entry in the list." Tasks are processing records associated with a book.
- To **open the reader**, use `GET /api/v1/documents/:id/reading` to obtain the `job_id` (which represents a merged virtual task for segmented translation). Do not directly use the book card's `active_job_id`. See [Reading Links and Translation Overrides](../../api/13-Library/01-Books%20and%20Documents.md#阅读入口与翻译覆盖).
- To **find a book based on a task ID**, use `GET /api/v1/documents?job_id=`. Do not scan the list to compare against `active_job_id`.
- To **check the status of tasks associated with a book**, use `GET /api/v1/jobs?job_ids=a,b&include_live_stage=true` (in batches of ≤ 500) with the `active_job_id` obtained from the book card. The display name is found in `display_name`, and the stage and progress are found in `stage_snapshot`.
- **Translated Versions** (November 18, 2026): The "Translated Versions" card ( `TranslationVersionsPanel`, `use-translation-versions.ts`) in the book details "Overview" section retrieves data using `GET .../translation-versions?include_hidden=true`. Switching between versions is done via `PUT .../translation-version` (setting `version_id: null` for "Automatic (Latest)"). Renaming, hiding, and restoring versions are done via `PATCH .../translation-versions/:version_id`. The reading link still uses `/reading` (without the `version` parameter) to access the current version. `resolve-reading-target.ts` does not need to be modified. This card is not displayed for books with only one translated version.
- **Fields that are not writable:** `authors_json` (always `"[]"`), `year`, `doi`, `last_opened_at` are read-only. `active_version_id` will not be present starting November 21, 2026.
- **Deletion Protection:** If a book or task has queued or running tasks, a 409 "job_active" error is returned. If other tasks are still using its output, a 409 "job_has_dependents" error is returned. The specific error reason is provided in `error.details.reason`. The frontend should not automatically include `force=true`.
- **Full-Text Search Redirection:** For links from a reading task (obtained via `GET /reading`), use `document_page - 1` to specify the page number. Only use `page_idx` when directly opening a search result with its `job_id`.
- The following endpoints are deprecated and should no longer be used: bookshelf `/api/v1/library/books` (November 22, 2026), favorites `/api/v1/favorites` (September 2026), assets `/api/v1/assets` (October 19, 2026), `/api/v1/ai/*` and the `agent-workspace` for collections (November 3, 2026).