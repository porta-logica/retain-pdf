> English translation of [docs/api/00-约定/03-分页.md](../../../../../docs/api/00-约定/03-分页.md). The Chinese original is authoritative.

# Pagination

The following rules have been in place since 2026-10-19, and are applied to the `/api/v1/jobs` endpoint and the `GET /documents/{document_id}/jobs` endpoint: The `/documents`, `/search`, and metadata suggestion list endpoints for books were updated to follow these rules on 2026-10-22. The default behavior for other endpoints remains as it was previously, and will be updated to align with these rules when possible. The following table will be updated as endpoints are modified (the `/ai/conversations` and `/documents/{document_id}/agent-versions` endpoints, which were previously listed, were removed on 2026-11-03 along with the AI services).
The `/library/books` endpoint was removed on 2026-10-22 (see the table below for details).

## Rules

1.  List endpoints should return the **actual** `limit` and `offset` values that are being used, and include a `has_more` flag to indicate whether there are more items available beyond the current page. Clients should use the `has_more` flag to determine if there is a next page, rather than relying on the number of items returned being equal to the `limit`.
2.  If the `limit` value is out of range (0 or greater than the maximum allowed value), the endpoint should return a **400** error. The `limit` value should not be silently capped to the maximum allowed value. Therefore, the `limit` value returned in the response should always be equal to the value requested in the query (or the default value if not provided).
3.  The `offset` value should be a non-negative integer. If the `offset` value exceeds the total number of items, an empty list should be returned, and `has_more` should be set to `false`.
4.  Only new fields should be added, and existing fields should not be modified. The `total`, `limit`, and `offset` fields, if they exist, should remain unchanged.
5.  Unknown query parameters should return a **400** error. This includes query parameters for translation lists, events, data, quality entries, book task lists, the `/documents`, `/search`, and metadata suggestion list endpoints for books. The error message should include the parameter name (e.g., "unknown field `tag`, expected one of ... in the query string"), but not the parameter value.  The task list endpoint (`GET /jobs`) also follows this rule starting on 2026-11-25 (previously, unknown parameters were silently ignored). Recognized parameters include `limit`, `offset`, `status`, `workflow`, `provider`, `q`, `include_live_stage`, and `job_ids`.
    The same rule applies to endpoints that were previously not subject to these restrictions, but which are now subject to these rules as of 2026-11-24: file exports (`/jobs/{job_id}/files/output|pages|internal/…`, `/documents/{document_id}/files/…`, which recognize `download`, `dpi`, `width`, `watermark`, and `version`), task deletion (`DELETE /jobs/{job_id}`, which recognizes `force`), and streaming progress updates (`/jobs/{job_id}/progress/stream`, which recognizes `after_seq`).  See [Additional Rules and Considerations](../../ops/planning/api-reorg/20261124-fill-in-missed-rules.md) for more details.

The `has_more` flag does not require a `COUNT` query: For task lists, book task lists, and search endpoints, a single additional item can be fetched to determine if there are more items available.  For the `/documents` endpoint, the `page` and `total` values are read from the same snapshot and no rows are skipped, so the `offset + number of items on the page < total` calculation can be used. For other list endpoints, the data is already in memory.

## Default `limit` Values

| Endpoint                                  | Default | Range    | Pagination Method | Returns                                                                                                                  |
| :---------------------------------------- | :------ | :------- | :---------------- | :----------------------------------------------------------------------------------------------------------------------- |
| `GET /jobs`                               | 20      | 1..=500  | `limit` / `offset` | `items`, `invocation_summary`, `limit`, `offset`, `has_more`                                                             |
| `GET /documents/{document_id}/jobs`        | 20      | 1..=500  | `limit` / `offset` | Same as above, plus `total`                                                                                             |
| `GET /documents`                           | 50      | 1..=500  | `limit` / `offset` | `documents`, `total`, `limit`, `offset`, `has_more`                                                                   |
| `GET /search`                              | 20      | 1..=100  | `limit` only     | `query`, `hits`, `limit`, `has_more`                                                                                       |
| `GET /documents/{document_id}/metadata-suggestions` | 20      | 1..=100  | `limit` only     | `suggestions`, `limit`, `has_more`                                                                                     |
| `GET /jobs/{job_id}/translations`           | 20      | 1..=500  | `limit` / `offset` | `items`, `total`, `limit`, `offset`, `has_more`                                                                   |
| `GET /jobs/{job_id}/data/{dataset}`        | 200     | 1..=1000 | `limit` / `offset` | `rows` or `groups`, `total`, `limit`, `offset`, `has_more`, `group_total` (when using `group_by`)                           |
| `GET /jobs/{job_id}/progress/events`       | 500     | 1..=500  | `cursor`         | `items`, `next_cursor`, `has_more`, `limit`                                                                             |
| `GET /jobs/{job_id}/progress/editorial`    | 500     | 1..=2000 | `after` / `next_after` | `events`, `next_after`, `has_more`, `limit` (400 if out of range since 2026-11-24, otherwise silently capped)                |

Notes:

*   For the `data` endpoint, when using `group_by`, the `total` value represents the number of rows **after filtering**, and the `offset` and `limit` values apply to the **groups**. The number of groups is provided in the `group_total` field, and `has_more` is calculated based on the number of groups. When `group_by` is not used, the `group_total` field is not present. For single-object datasets (`kind=object`), `has_more` is always `false`.
*   The `has_more` flag for editorial events uses cursor semantics: the initial "tail" page always has `has_more` set to `false` (only reads forward to the snapshot boundary). See [Event Overview](../02-Progress%20Events/01-Event%20Overview.md) and `docs/core/api/event-feed-v2.md` for more details.
*   For `GET /documents` when a `job_id` is provided, the endpoint retrieves books associated with a specific job, not pages. The `reading_status`, `collection_id`, `q`, and `offset` parameters are ignored, and at most one item is returned. `limit` is still validated (400 if out of range), `limit` and `offset` are echoed in the response as requested, and `has_more` is always `false`. The sorting order is `added_at DESC, document_id DESC`, which ensures that books added in the same second are not skipped or duplicated during pagination.
*   For `GET /documents/{document_id}/jobs`, the `has_more` flag has been updated since 2026-10-22 to fetch one additional item to determine if there are more items available. The `total` value is calculated using `COUNT(*)`, and the list may skip rows that cannot be read. Previously, the `total` value was used to determine if there was a next page, which could sometimes result in a false positive. The `total` value remains unchanged.
*   The `/library/books` endpoint was previously silent about capping the `limit` and did not enforce the `limit` when `job_ids` were provided. This behavior was frozen on 2026-10-19, and the frontend was updated to use `GET /jobs?job_ids=` instead. The endpoint was then removed on 2026-10-22 (it now returns a 404). The `GET /jobs` endpoint still validates the `limit` value (1..=500, 400 if out of range) when `job_ids` are provided, and a list containing more than 500 items must be paginated.
*   The `/ai/conversations` and `/documents/{document_id}/agent-versions` endpoints, which were not previously subject to these rules, were removed on 2026-11-03. The `/collections` endpoint does not support pagination (the number of collections is small, so they are always returned in full).
*   The `/providers/ocr` endpoint does not support pagination: there are only a few OCR providers, so they are always returned in full (as documented on 2026-10-22 in the `ocr-providers.v1` contract).
*   Backups and sync operations do not support pagination (as documented on 2026-10-22): the `items` list for `GET /backups` is always returned in full (subject to retention rules, with a maximum of approximately 27 items); the `pending` list for `GET /sync` shows at most 20 pending items, with the total number of pending items available in the `pending_total` field; the `peers` list shows all devices in the sync folder and is returned in full. None of these endpoints support `limit` or `offset`.
*   The `/glossaries` endpoint does not support pagination (the number of glossary entries is small, so they are always returned in full); unknown query parameters result in a 400 error, and an empty `q` parameter does not filter the results. This was documented on 2026-10-22.
*   Editorial event updates (`GET /jobs/{job_id}/progress/editorial`) use `after` (number of items) for continuation, with a default `limit` of 500 and a maximum of 2000. If the `limit` value is exceeded, a 400 error is *not* returned, and the value is silently capped to the maximum allowed value. This behavior should be updated to conform to the rules described above (as noted on 2026-11-24, see [Restrictions](04-Limits.md)).

Error Response for `limit` Out of Range:

```json
{
  "code": 40000,
  "message": "limit must be 1..=500",
  "error": { "code": "BAD_REQUEST" }
}
```