> English translation of [docs/ops/planning/api-reorg/20261019-任务接口规矩和删留.md](../../../../../../docs/ops/planning/api-reorg/20261019-任务接口规矩和删留.md). The Chinese original is authoritative.

# Rules and Deprecations for Task APIs

> Date: 2026-10-19
> Reason: Section 2 and Section 5 of the [Task API Audit](20261018-task-interface-audit.md) require user confirmation.

## Rules

Confirmed by user on 2026-10-19, based on the audit recommendations. These rules are documented in `docs/api/00-约定/` and will be applied to all future APIs:

1. **400 and 409:**  If the current state of the task or product does not allow the requested operation, return 409. If the request itself is malformed (invalid fields, unsupported combination), return 400.
2. **Not Yet Available:**
   - Raw files and reports: If not available, return 404 with `error.details.reason` set to `not_ready`. If the task itself does not exist, return a standard 404 without this reason.
   - Summary types (quality summary, usage, various lists): Continue to return 200, with empty parts represented as null, empty lists, or 0.
   - The wording for "not yet available" for file exports should be standardized to `<name> not ready`.
3. **Pagination:** All lists must return the actual effective `limit` and provide a `has_more` flag. Out-of-bounds `limit` values should always return 400, and should no longer be silently truncated.  Only add new fields; do not modify existing fields.
4. **Unknown Fields:** Any unknown fields in the request body should return 400 (`deny_unknown_fields`). Before tightening this, check what fields the frontend is actually sending.

When changing the status code of an existing API (e.g., changing 400 to 409, or changing silent truncation to 400), confirm with the frontend team first.

## Deprecations

| API | Decision |
|---|---|
| `POST /translate/bundle` | Deprecated. Only `/health` will be kept on port 42000. |
| `GET /jobs/:id/ai/reading-path`, `GET /jobs/:id/ai/canvas` | Directly deprecated, along with the product types and relay logic that are only used by them. |
| `POST /jobs/:id/actions/rerun` | Renamed to `actions/resume`. `rerun` will be marked as an old address in the documentation: `old "/api/v1/jobs/:job_id/actions/resume"`. The behavior remains unchanged.  The frontend will be updated to read `resume` before this is removed. |