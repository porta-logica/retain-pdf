> English translation of [docs/api/02-进度事件/03-编辑部事件.md](../../../../../docs/api/02-进度事件/03-编辑部事件.md). The Chinese original is authoritative.

# Editorial Events (Translation Agent)

The translation engine, when using the translation agent (`translation.engine=agent`), triggers a series of events for the "editorial" process, including: reading, translating each page, quality check, re-translation, returning to the original text, proofreading, glossary updates, ambiguity resolution, pausing, and completion. The "progress" panel in the frontend document details view only displays these events.
Legacy tasks do not have editorial events. Added in 2026-10-30.

Schema: `contracts/job-events.v2.schema.json` (`listEditorialEvents`, type `EditorialEventsQuery`, `EditorialEventListView`, `EditorialEvent`).

## API Endpoint

```http
GET /api/v1/jobs/{job_id}/progress/editorial?after=0&limit=500
```

| Parameter | Description |
|---|---|
| `after` | Skip the preceding `n` entries; used to retrieve the next batch of events. If not provided, start from the beginning. |
| `limit` | Maximum number of entries to retrieve per request. Default: 500, range: 1-2000. Values outside this range will result in a 400 error: `limit must be 1..=2000` (enforced starting 2026-11-24; previously silently ignored). |

Other parameters will result in a 400 error. A 404 error indicates that the task does not exist. The behavior in multi-user mode is the same as for other read endpoints for tasks (`signed`).

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "events": [
      { "v": "editorial.v1", "ts": 1761800000.123, "type": "run_started", "pages": 34, "model": "claude-haiku-5-5", "doc_title": "Molecular Orbital Theory", "resumed": 0 },
      { "v": "editorial.v1", "ts": 1761800001.456, "type": "reading_started" }
    ],
    "next_after": 2,
    "has_more": false,
    "limit": 500
  }
}
```

- `events`: The events themselves, in the order they were written.
- `next_after`: The value to use with the `after=` parameter for the next request to retrieve the subsequent batch of events.  If `next_after` is less than the requested `after` value, it indicates that the event file has been re-opened (e.g., due to a change in document or engine version), and the process has been restarted from the beginning.  In this case, start retrieving from `after=0`.
- `has_more`: Indicates whether there are more events available beyond the current `limit`. If `true`, another request is needed to retrieve the next batch.
- `limit`: The actual value of the `limit` parameter used (defaults to 500 if not provided). Added in 2026-11-24. Pagination continues to use `after` / `next_after` instead of `offset`.

If there are no events (e.g., for legacy tasks or tasks where the agent hasn't started the translation process), the `events` array will be empty, and `next_after` will be 0.

**Usage:** The task progress is polled every few seconds using the previous `next_after` value. After completion, the entire event log is replayed from `after=0`. If the last line being written is not complete, it will not be included in the current response and will be included in the next response.

**Tasks with Editorial Events:** All tasks covered by `GET /api/v1/documents/{document_id}/translation-coverage` (represented by `CoverageJobView`) have editorial events if the `engine` is `agent` and `has_editorial_events` is true.

## Event Types

Each event includes `v` (`editorial.v1`), `ts` (Unix timestamp with milliseconds), and `type`.  Only new fields are added; existing fields are not modified.  Unknown `type` values and extra fields are ignored. `page` indicates the page number being processed (starting from 1; 0 for initial reading), and `label` is the page label. In resumed runs (after exceeding the quota), a new `run_started` event is added (with `resumed` indicating the number of completed pages), and completed pages no longer appear.

| type | Fields |
|---|---|
| `run_started` | `pages`, `model`, `doc_title` (original title from the document; empty string if not present), `resumed` |
| `reading_started` / `reading_done` | — / `genre`, `name_policy`, `terms`, `headings` |
| `page_started` | `page`, `label`, `blocks` (number of blocks to be translated) |
| `translate_call` | `page`, `attempt`, `blocks` (list of block IDs), `role` (translator / reviewer / reviser / reader) |
| `tool_call` | `page`, `role` (currently only translator), `tool` (search_book / lookup_term), `query` (maximum 80 characters), `found` (number of search results / number of terms found), `error` (only present in case of an error, e.g., quota exceeded). Tool calls are only available in read-only mode during initial translation (2026-11-19; the formal process is not yet implemented). Multiple tool calls on the same page are grouped within a single `translate_call`. |
| `check_result` | `page`, `attempt`, `ok`, `warn`, `error` (number of blocks in each category for the entire page), `codes` (problem codes → counts) |
| `retry` | `page`, `blocks` (list of block IDs to be re-translated) |
| `fallback` | `page`, `block`, `reason` (first failing problem code) |
| `review_started` / `review_done` | `page`, `blocks` / `page`, `tickets`, `applied`, `rejected`, `withdrawn` (starting 2026-11-20: `rejected` includes the number of rejected sections that the reviewer themselves withdrew, with `must_fix=false`; `rejected` still includes those, and the "reverted" count is `rejected - withdrawn`; legacy events do not have this field, defaulting to 0) |
| `glossary_changed` | `version`, `action` (add / promote / revise / widen / candidate), `source`, `target` |
| `ticket_opened` | `term`, `current`, `proposed`, `page` |
| `page_done` | `page`, `statuses` (`ok`, `warn`, `error`, `fallback_source` are always present) |
| `run_stopped` | `reason` (quota_exhausted / auth_failed / rate_limited / model_unavailable / region_unsupported; the last two were added in 2026-11-23: model unavailable, region unsupported), can be resumed |
| `run_done` | `pages`, `glossary_version`, `tickets` |

The complete set of possible values for `genre`, `name_policy`, and `codes` can be found in [Editorial Visualization and Event Format](../../ops/planning/translation-agent/20261030-Editorial%20Visualization%20and%20Event%20Format.md).

The event file is located in the task directory at `translated/agent/run/events.jsonl` and is written by the translation agent's scheduler (`DocumentRun`).