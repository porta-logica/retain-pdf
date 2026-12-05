> English translation of [docs/api/08-调试诊断/02-translation-debug.md](../../../../../docs/api/08-调试诊断/02-translation-debug.md). The Chinese original is authoritative.

# Translation Debug API

> Addresses have been organized into 8 categories (new addresses are `/jobs/{job_id}/translations`). The corresponding old addresses have been removed on 2026-10-18 (returning 404). See [Task Interface Classification](../01-Jobs/04-Job%20Endpoint%20Categories.md) for a comparison of old and new addresses.

These APIs are used to troubleshoot missing translations, incorrect output, model errors, and replay translations, as well as to manually edit translations (using `PATCH`) and view revision history.
Contract: [`translation-revisions.v1`](../../../../../contracts/translation-revisions.v1.schema.json) (list, single item, re-translation, rewrite, revision history).
Translation diagnosis, quality control, refinement, and formatting reports can be found in [Translation Report](06-Translation%20Reports.md).

```http
GET   /api/v1/jobs/{job_id}/translations
GET   /api/v1/jobs/{job_id}/translations/{item_id}
PATCH /api/v1/jobs/{job_id}/translations/{item_id}
GET   /api/v1/jobs/{job_id}/translations/{item_id}/revisions
POST  /api/v1/jobs/{job_id}/translations/{item_id}/replay
```

These endpoints are read-only and only access the data within the specific job. The items are sourced from `translated/translation-manifest.json` and the page files it references.

## Not Found, Missing

- Job not found: Returns a standard `404` with an empty `error.details` object.
- Translation manifest missing (not yet completed):  For single items, revision history, rewrites (`PATCH`), and re-translations (`replay`), returns `404` with `reason: "not_ready"`, indicating that the `translation manifest` is not yet ready (see [Error Conventions](../00-Conventions/02-Authentication%20and%20Errors.md#404-not_ready_manifest]). For the list endpoint, returns `200` with an empty list.
- Manifest exists, but item does not exist: Returns a standard `404` (`translation item not found: ...`) without a `reason`.
- Invalid item ID (only letters, numbers, `-`, `_`, `:`, and `.` are allowed, maximum 128 characters): Returns `400`.

## Item List

```http
GET /api/v1/jobs/{job_id}/translations
```

Query parameters (returning `400` for other parameters):

- `page`
- `final_status`
- `error_type`
- `route`
- `q`
- `limit`: Default is 20, range is 1-500. Returns `400` for values outside this range.
- `offset`

The response includes `items`, `total`, `limit`, `offset`, and `has_more`. See [Pagination](../00-Conventions/03-Pagination.md) for details. Each item in the list has the following keys:

```json
{
  "item_id": "p006-b014",
  "page_idx": 5,
  "page_number": 6,
  "block_idx": 14,
  "block_type": "text",
  "math_mode": "direct_typst",
  "continuation_group": "",
  "classification_label": "body",
  "should_translate": true,
  "skip_reason": "",
  "final_status": "kept_origin",
  "source_preview": "Formation of heterocycle 9 improves hyperconjugation...",
  "translated_preview": "",
  "route_path": ["direct_typst", "single_item"],
  "fallback_to": "sentence_level",
  "degradation_reason": "transport_error",
  "error_types": ["TranslationProtocolError"]
}
```

If the translation is not complete (no translation manifest), the endpoint returns `200` with an empty list (`items: []`, `total: 0`).  Before 2026-10-19, this would return `404 translation manifest not found`. If the job does not exist, it returns `404`.

Because the data is recalculated based on the page files referenced in the translation manifest each time, `translated_preview`, `final_status`, and the `q` search are always up-to-date after manual edits or refinements (`PATCH`). Only items that were previously generated but whose manifest is no longer available will revert to reading from `translation_debug_index.json` (which is written only once when the translation is complete and not updated with revisions).

## Single Item

```http
GET /api/v1/jobs/{job_id}/translations/{item_id}
```

This endpoint retrieves the original item from the page payload referenced in the translation manifest and returns a `TranslationDebugItemView`:

```json
{
  "job_id": "20260416034152-d12925",
  "item_id": "p006-b014",
  "page_idx": 5,
  "page_number": 6,
  "page_path": "page-006.json",
  "item": {
    "item_id": "p006-b014",
    "source_text": "Formation of heterocycle 9 improves hyperconjugation...",
    "translated_text": "",
    "final_status": "kept_origin",
    "translation_diagnostics": {"route_path": ["direct_typst", "single_item"], "fallback_to": "sentence_level"}
  }
}
```

The `item` field contains the original item data (redacted) and is not a stable structure.

The `{item_id}` also recognizes the four-digit block number (starting 2026-11-19): `p012-b0005`, `p012-b005`, `p012-b5` are the same block, which follows the same rules as `reader_regions` and the data API's `reader_item_id`. Exact matches for the item ID take precedence.  The `item_id` returned is the actual format stored in the item (which may be three digits), and this format is also used in the revision log. Using the reader block number to modify the translation avoids having to try multiple ID formats. This applies to the single item, revision history, rewrite (`PATCH`), and re-translation (`replay`) endpoints.

## Rewrite (Update)

```http
PATCH /api/v1/jobs/{job_id}/translations/{item_id}
```

```json
{
  "translated_text": "The harmonic oscillator is a model system for describing molecular vibrations.",
  "source": "user",
  "reason": "rewording",
  "expected_generation": 48,
  "rerender": false
}
```

- `translated_text` (required, maximum 20000 characters): Uses the same formatting as the item's `protected_translated_text` (`direct_typst` uses display text, and inline formulas are written as `$...$`).
- `source` (required): `user`, `agent`, or `refine`. This field is only for recording purposes and does not affect validation.
- `reason`: Optional, maximum 2000 characters.
- `expected_generation`: Optional, the checkpoint generation number that the caller last saw (for optimistic concurrency). A mismatch returns `409 generation_mismatch` with the `current_generation`.
- `expected_translated_text`: Optional, the previous translated text that the caller read (for optimistic concurrency on content, starting 2026-11-25).  Before writing back, the new translated text is compared to the old one (ignoring whitespace and recognizing both display and placeholder formats).  A mismatch returns `409 text_mismatch` with the `current_translated_text` (the current display format), requiring the caller to re-read and modify.  This field is intended for use by agents, which read the translated text from the book folder and do not have access to the generation number. Both `expected_generation` and `expected_translated_text` can be provided simultaneously and must both match.
- `rerender`: Optional. If `true`, a local re-render is triggered after the successful write (equivalent to `POST actions/retry-stage {"stage":"render","create_new_job":false"`). This should only be included in the last request when modifying multiple blocks, or after completing the modifications.

Behavior:

- Before writing, the new translated text is validated using the same checks as during translation (`review_translation_item`), with only error-level issues blocking the write. Warnings do not block the write.
- If a segment (a paragraph that spans blocks or pages) has one member modified, the entire segment is rebuilt, potentially affecting other pages.
- If the text and status have not changed, the response is `changed: false`, with no other changes made and the generation number remaining the same.
- After writing, the modified page is registered for "flip and view": `GET progress/pages/{page}` returns the new text and a `page_hash` (for successful, failed, and cancelled tasks). `progress/stream` adds a `translation_units_committed` entry for each modified page. The task status remains unchanged, and no new jobs are started. The registration results are reflected in `live_publication`: the `status` is `published`, `current`, `pending` (for pages belonging to a running job, where the worker submits the changes), `unavailable` (if the task has no registered translation records), or `failed`.  There are also per-page details (`pages[]`: `page_idx`, `page_hash`, `status`, `attempt`, `generation`) and an `error` field. If registration fails, the write is not rolled back. Resending the same request (resulting in `changed: false`) or opening the "flip and view" page will trigger a re-registration.

The response is a `TranslationRevisionView`: `job_id`, `item_id`, `changed`, `generation`, `item` (the modified item: `item_id`, `page_idx`, `translation_unit_id`, `unit_source_text`, `translated_text`, `protected_translated_text`, `final_status`), `validation` (`passed`, `error_count`, `warning_count`, `issues[]`), `revision` (the revision record for this change, `null` if no changes), `page_hashes`, `live_publication`, `rerender` (returns `null` unless `rerender=true` was included and the re-render has been queued), and `rerender_error` (the reason for the failed re-render).

Errors (`error.details.reason`):

| HTTP | `error.code` | `reason` |
|---|---|---|
| 400 (422 before 2026-11-25) | `TRANSLATION_REVISION_REJECTED` | `validation_failed` (includes `details.validation.issues`), `item_not_translatable` (policy dictates keeping the original text in this section) |
| 409 | `TRANSLATION_REVISION_CONFLICT` | `job_running` (task is queued or running), `checkpoint_locked`, `generation_mismatch` (includes `current_generation`), `text_mismatch` (includes `current_translated_text`, starting 2026-11-25), `translation_not_committed`, `publication_inconsistent`, `group_members_missing`, `translations_owned_by_another_job` (this task is reusing translations from another task; modify the source task, includes `source_job_id`), `read_only_job` (merged read-only virtual task `merged-…`) |
| 400 | `BAD_REQUEST` |  Invalid fields in the PATCH request (`unknown_field`, includes the field name in the error message), schema mismatch (`schema_mismatch`: missing `source` or invalid value, `422 UNPROCESSABLE_ENTITY` before 2026-11-24), invalid JSON (`invalid_json`), text too long |
| 404 | `NOT_FOUND` | Task or item not found (standard); returns `reason: "not_ready"` if the manifest is missing |

The write operation is performed by a background process, so a disconnected request will not interrupt the process.  If the operation times out (500) after 120 seconds, the write will be rolled back.

## Revision History

```http
GET /api/v1/jobs/{job_id}/translations/{item_id}/revisions
```

Returns `{ job_id, item_id, revisions: [...], total }`, with older revisions listed first. Each revision is a `translation_revision_v1` record from `translated/revisions.v1.jsonl`: `revision_id` (a 32-character hexadecimal string prefixed with `rev-`), `item_id`, `page_idx`, `translation_unit_id`, `ts`, `source`, `reason`, `previous_text`, `new_text`, `previous_final_status`, `validation` (summary: `passed`, `error_count`, `warning_count`, `issue_kinds`), `previous_generation`, `generation`, `page_hashes`. Returns a standard `404` (not an empty list) if the item does not exist.

For `source` values, in addition to the three provided by `PATCH`, `maintenance` is also possible (starting 2026-11-26): This represents changes made by maintenance tools to the block's status, not the text itself (e.g., changing a block that has nothing to translate from "failed" to "kept_origin"). These records include an additional `final_status` (the new status) and `previous_text` and `new_text` (which are usually empty strings). These do not count as user edits, and "N edits" does not include them.

## Re-translation

```http
POST /api/v1/jobs/{job_id}/translations/{item_id}/replay
```

Re-translation is a one-time debug call:

- Does not create a new job.
- Does not enter a queue.
- Does not modify the original task's status.
- Ignores the request body.
- The backend synchronously calls `backend/pipeline/devtools/replay_translation_item.py`: This re-calculates the item using the current policies and re-runs `translate_batch([item])` if translation is still required.
- Can use the current job's translation API key.
- Only re-calculates; does not write back. To write back, use `PATCH /jobs/{job_id}/translations/{item_id}`.
- Returns `400` for invalid item IDs; returns `404` if the item does not exist; returns `409` for a merged read-only virtual task (`merged-…`) with `TRANSLATION_REVISION_CONFLICT` or `read_only_job` (re-translate the source task instead).
- Times out after 300 seconds, resulting in a `500` error and the Python process being killed; a disconnected request will also kill the process.

The response is a `TranslationReplayView`:

```json
{
  "job_id": "20260416034152-d12925",
  "item_id": "p006-b014",
  "candidate": {"translated_text": "Formation of heterocycle 9 improves hyperconjugation...", "decision": "translate"},
  "payload": {
    "policy_before": {"should_translate": true, "final_status": "kept_origin"},
    "policy_after": {"should_translate": true, "final_status": "translated"},
    "replay_result": {"translated_text": "Formation of heterocycle 9 improves hyperconjugation..."},
    "replay_error": null
  }
}
```

- `candidate` (added 2026-11-12) is a stable field for the client: either `{translated_text, decision}` or `null`. If `translated_text` already has the formatting required by `PATCH`, the client doesn't need to read the `payload`. If the model determines that this section should be kept in its original form, `decision: "keep_origin"` indicates that it should not be written back. If the model fails to call (check `payload.replay_error`) or if the item is not translated and the model returns an empty translation, it is `null`. Even if the model fails, the response is `200`.
- `payload` is the output from the script (redacted) and is not a stable structure.

These APIs are intended for local debugging and automated regression testing and are not optimized for batch exports or high-throughput re-translations.

## Redaction Rules

Before returning responses, the Translation Debug and Re-translation APIs redact sensitive values from the job request: Structured key fields (`api_key`, `mineru_token`, `paddle_token`) are cleared, and any keys found within the text are replaced with `[REDACTED]`.  The client should not assume that it can access the original API keys or provider tokens.