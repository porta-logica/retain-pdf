> English translation of [docs/api/13-书库/03-元数据建议.md](../../../../../docs/api/13-书库/03-元数据建议.md). The Chinese original is authoritative.

# Metadata Suggestions

The suggested book titles are extracted from the title field in the original PDF's Info and from the normalized OCR results. These suggestions are stored and can be retrieved and refreshed. The OCR and the model will not directly modify the book title; instead, they can only be applied through the "Apply" button. The fields are governed by the contract located at [`library-documents.v1.schema.json`](../../../../../contracts/library-documents.v1.schema.json) (e.g., `DocumentMetadataSuggestionView`).

```http
POST /api/v1/documents/{document_id}/metadata-suggestions
GET  /api/v1/documents/{document_id}/metadata-suggestions?limit=20
POST /api/v1/documents/{document_id}/metadata-suggestions/{suggestion_id}/apply
```

## Creating a Suggestion

```json
{ "job_id": "optional, an OCR task", "fields": ["title"], "apply_if_default": true }
```

- `job_id`: This must belong to the book and have a readable, normalized OCR document associated with it. If not provided, the latest available task for this book will be selected (tasks without normalized documents are skipped).
- `fields`: Currently, only `title` is supported (which is the default). Other values will result in a `400` error. This is an array to accommodate future additions like author, year, and DOI.
- `apply_if_default`: This option automatically applies the suggestion only when the book title is the default source, meaning `title_source = "filename"` and `title_locked = false`.
  **The book title is no longer compared to the current filename** (as of 2026-10-19):  If a book is uploaded with a different filename, the title will still be automatically populated. Manually modified book titles (which set `title_source = "user"` and `title_locked = true` via `PATCH /documents/{id}`) will not be overwritten.
- Fields in the request body that are not recognized will result in a `400` error (e.g., a misspelled `apply_if_default` will not silently become "do not apply"). The frontend sends a request like this: `{job_id, fields: ["title"], apply_if_default: true}`.
- Possible sources: The OCR's `structure_role=document_title`, the provider's original type `doc_title`, the old `structure_role=title + layout_role=title`, `layout_role=title` with `sub_type` being `title`/`doc_title`, and the PDF Info's `Title`. Small subtitles and abstracts are not considered.
  Only the first 8 pages of the normalized document are examined; encrypted PDFs do not have their Info read.

Response (the suggestion is first saved to the database and then returned; it can be retrieved via `GET` after a refresh or in case of a disconnection):

```json
{
  "suggestion_id": "meta-20260903123000-a1b2c3",
  "document_id": "…",
  "source_job_id": "…",
  "artifact_sha256": "…",
  "status": "completed",
  "fields": ["title"],
  "title_candidates": [
    {
      "value": "A Reliable Paper Title",
      "source": "ocr_structure",
      "confidence": 0.99,
      "evidence": [
        { "source": "normalized_document", "page_idx": 0, "block_id": "p001-b0001",
          "structure_role": "document_title", "layout_role": "title" }
      ]
    }
  ],
  "selected_title": "A Reliable Paper Title",
  "generation_method": "ocr_structure",
  "needs_ai_review": false,
  "applied": false,
  "can_apply": true,
  "created_at": "2026-09-03T12:30:00Z",
  "updated_at": "2026-09-03T12:30:00Z"
}
```

- The `source_job_id` and optional fields in the evidence (e.g., `page_idx`, `block_id`, `structure_role`, `layout_role`) will not appear if they are not provided.
- The confidence level of the `source` (from highest to lowest): `ocr_structure` (0.99), `ocr_provider_label` (the provider's `doc_title`, 0.97), `ocr_legacy_structure` (0.94), `ocr_layout` (0.84), `pdf_metadata`. The confidence level decreases by 0.03 for each subsequent page (up to a maximum of 5 pages).
- The `source` in the evidence: `normalized_document`, `pdf_info_title`.
- `can_apply`: This is true if the suggestion has not already been applied or if the book title is the default source (not locked and the source is the filename).

## Listing Suggestions

`GET …/metadata-suggestions?limit=20` returns `{suggestions, limit, has_more}`, with the newest suggestions appearing first (`created_at DESC, suggestion_id DESC`).

- `limit` defaults to 20 and can be set between 1 and 100. Values outside this range will result in a `400` error (`limit must be 1..=100`; this silent error was removed before 2026-10-22).
- There is no `offset`. `has_more` indicates whether there are more suggestions available; to retrieve more, increase the `limit`. Other query parameters (including `offset`) will result in a `400` error.

## Applying a Suggestion

```json
{ "expected_document_updated_at": "2026-09-03T12:29:00Z" }
```

- The `expected_document_updated_at` is an optional version check, but it is recommended to include the `updated_at` value displayed in the user interface; otherwise, a `409 revision_conflict` error will occur. Fields in the request body that are not recognized will result in a `400` error.
- The response includes `{suggestion, document}`; the `document` object has the same structure as the `GET`/`PATCH /documents/{id}` response and includes `source_pdf_url`, `cover_url`, and `thumbnail_url` (these keys were missing before 2026-10-19). Applying an already applied suggestion is idempotent.
- For book titles applied automatically, the `title_source` will be either `ocr` or `pdf_metadata`, allowing for differentiation from titles modified by the user.
- The frontend currently only uses `apply_if_default` during suggestion generation and does not call this API directly.

## Errors

Errors are returned in a structured format. The top-level `code` is a string code, and `error.details.reason` is a lowercase, stable reason (as of 2026-10-19). The response is branched based on the `reason`, and the `message` field should not be parsed.
A `404` error (without a `reason`) is returned if the book does not exist or if the original PDF is not found on the disk.

All possible reasons (`field_unsupported`, `job_not_found`, `job_mismatch`, `source_not_ready`, `source_invalid`, `title_candidate_not_found`, `source_too_large`, `suggestion_not_found`, `title_changed`, `revision_conflict`), their corresponding HTTP status codes, and the top-level codes are listed in the [Authentication and Errors · Reasons for Book Metadata Suggestions](../00-Conventions/02-Authentication%20and%20Errors.md#书的元数据建议的原因).
Key points:

- The previous two `422` errors (normalized document corrupted, no available book title) were changed to `409` (a problem state) because the same request can succeed after the normalized document is processed or a different task is used. ([400 and 409 division](../00-Conventions/02-Authentication%20and%20Errors.md#400-和-409-的分工)).
- A normalized document larger than 256 MB results in a `413 source_too_large` error.
- For a specific `job_id` that does not exist, the top-level `code` is still `OCR_JOB_NOT_FOUND` for compatibility with older clients, but the `error.code` is `DOCUMENT_METADATA_JOB_NOT_FOUND` (which is different from the top-level `OCR_JOB_NOT_FOUND` used when creating an OCR task); both have the `reason` of `job_not_found`.