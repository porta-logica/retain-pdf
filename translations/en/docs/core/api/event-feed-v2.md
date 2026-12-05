> English translation of [docs/core/api/event-feed-v2.md](../../../../../docs/core/api/event-feed-v2.md). The Chinese original is authoritative.

# Job Events v2

> Internal design. External request parameters, return fields, and cursor usage are described in the [Event Overview](../../api/02-Progress%20Events/01-Event%20Overview.md) (refer to it for the definitive information);
> This document details the design changes for this upgrade: storage, source merging, recovery, retention, and acceptance.

This is a coordinated, breaking upgrade of `GET /api/v1/jobs/:id/progress/events`
(the old endpoints `/jobs/:id/events` and `/api/v1/ocr/jobs/:id/events` were removed on 2026-10-18).  This release includes the API, generated contracts, SDK, and
first-party web/desktop clients.  The `progress/stream` SSE (formerly `/live-events`) remains
unchanged, and its sequence numbers are not event-feed cursors.

## Requests and Responses

- Initial window: `?start=tail&limit=500` (default).  Full history: `start=head`.
- Continue using `?cursor=<next_cursor>&limit=500`; follow `has_more` until caught up.
- `limit` must be between 1 and 500; values outside this range will return a `400` error (no silent clamping).  `offset`, unknown parameters, and using `start` with a `cursor` are rejected. The cursor scope includes the job and both the regular and OCR routes.
- On success, the API returns the standard response envelope. The data includes `protocol_version: 2`,
  `items`, `next_cursor`, `has_more`, and `limit`.
- Each item has a stable `event_id`; `seq` represents the delivery position. Display events by
  timestamp, deduplicate based on identity, and never synthesize a cursor from either.
- A pagination batch pins its upper watermark. A new batch picks up later
  events, even if their event timestamp is older than the last displayed row.
- A `410 EVENT_CURSOR_EXPIRED` error indicates that the event window for that specific job needs to be reset, and a new head/tail snapshot should be requested.  Invalid cursors return a `400` error; task/OCR/layout guards retain their existing `404`/`409` priority before cursor decoding.

The active UI fetches one tail page, then increments its cursor.  The complete
history is fetched during terminal transitions or by the detail history consumer.
Transient errors preserve visible data and implement retry mechanisms; request generations prevent
old completions from overwriting the state of a new job.

Task, document-task, and library lists validate live-stage projections within a
request-scoped batch.  At most two SQLite queries retrieve owners and direct OCR
children, source versions, authority, retention cutoffs, and stored checkpoints
in a single, short read transaction. File inspection occurs after that transaction.
Complete projections reuse their existing stage basis; jobs that have
never emitted events do not require an empty feed initialization.  If inputs are changed or unavailable,
the system falls back to normal synchronization, including its revision/CAS checks.
There is no cross-request TTL cache, and event cursor semantics are strictly enforced.

## Storage and Recovery

SQLite source UID/version triggers cover both API and jobsd writers, including
pipeline transaction writers. A rebuildable feed stores owner-scoped source
checkpoints, sanitized records, projection epoch, and a bounded live-stage basis.
UIDs are preserved during re-projection; reused raw DB sequence numbers do not reuse identity.

Only Python `pipeline_events.jsonl` is an independent file source. The Rust
`events.jsonl` mirror is not re-imported as a second copy of DB history. Managed
files are append-only: complete lines advance byte offsets, partial lines are queued,
and complete, malformed/oversized lines are counted and skipped.  Detection of file
replacement, truncation, context/source changes, or DB mutations resets the epoch.
Arbitrary, undetected, in-place edits to already consumed middle bytes
are outside the managed append-only contract.  Restore/replacement must invalidate
the source rather than preserving its file identity and boundary fingerprints.

File work runs outside SQLite transactions. Source-version/CAS validation,
deduplication, event insertion, and checkpoint publication are committed atomically.
The initial import is chunked (16384 DB events per chunk; incremental syncs use 1024),
so a 280k-event history commits in approximately 18 operations instead of approximately 275; no cursor is exposed until chronological bootstrap
publication is complete.  Publication renumbers only rows whose chronological position
differs from their import position (usually none: DB events arrive in timestamp order). The initial live-stage basis is derived from that same
publication order in a single streaming pass, including ties with equal timestamps. File
batches target 1 MiB at complete-line boundaries, with a maximum allowed line length of 4 MiB.  Empty warm polls do not re-parse historical JSONL.

Feed retention follows the `RUST_API_EVENTS_RETENTION_DAYS` setting (default is 30 days, 0 disables
cleanup) and applies only to terminal jobs.  A persisted cutoff prevents rebuilding expired
history from retained source files. Original files are not deleted.
The cutoff is floored to UTC midnight: moving it bumps the source revision of every terminal job and forces a full feed rebuild on the next read. Repeated sweeps and restarts on the same day will leave the cutoff unchanged (at most one move per day; events may be retained for up to one extra day).

## Release and Verification

Migrations add source identity/read-model tables and query indexes; old jobs
tables are updated with `document_id` before index migration.  The first access to a feed lazily
imports that job, not all jobs at startup.  Back up the database before upgrading in production
and prevent older clients from using the breaking endpoint.  Roll back the API
and clients together; avoid destructively downgrading the additive schema.

Verification includes tests with >10,000 events, fixed-watermark paging, late events,
concurrent readers, API restarts, source mutation/replacement, parent/child
checkpoint isolation, retention, and credential redaction. Query execution is
bounded independently of job execution (2 running, 128 admitted); downloads maintain
their separate single-flight generation limits and HTTP Range behavior.

See [local query acceptance](query-acceptance.md) for the isolated HTTP fixture,
browser acceptance steps, measured performance, and remaining release boundaries.