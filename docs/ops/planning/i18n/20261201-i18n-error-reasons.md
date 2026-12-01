# i18n Step 2 — Use Upstream's Error Codes and Reasons Instead of `message_key` (2026-12-01)

Replaces decision 3 and §4.3/§4.4 (`message_key` + `params`) of
[20261124-i18n-decisions.md](20261124-i18n-decisions.md) and [20261124-i18n-framework.md](20261124-i18n-framework.md)
for API errors. Decided by the owner on 2026-12-01.

## Why

Since the framework draft, upstream made machine-readable errors an official API rule
(`docs/api/00-约定/02-认证与错误.md`, section "machine-readable reasons"; English copy in `translations/en/`):

- every error has a stable `error.code`; many have a stable `error.details.reason`;
- clients branch on those and must not parse `message` (its wording may change);
- reasons and codes are only added, never changed; values go into `error.details`
  (e.g. `PAGE_QUOTA_EXCEEDED` sends `required_pages`, `balance`).

A fork-only `message_key` field would duplicate this. Building on upstream's rule instead means no fork-only API
field, fewer conflicts in the weekly sync, and backend changes that follow upstream's own convention and could be
offered upstream.

## Decisions

1. **No `message_key` / `params` fields.** The frontend derives the catalog key from the response:
   - `errors.<error.code>.<details.reason>` when a reason is present, e.g. `errors.CONFLICT.job_active`;
   - `errors.<error.code>` otherwise, e.g. `errors.USER_NOT_FOUND`, `errors.INVITE_USED_UP`;
   - message parameters are the other fields of `error.details` (`balance`, `max`, `field`, …);
   - unknown code/reason: a generic text per HTTP status (never the Chinese `message`, except in the `zh-CN` UI).
2. **Backend work = make user-facing errors complete:** give them a specific `error.code` or `details.reason`, and
   put every value the text needs into `error.details` (limits, allowed values, counts). Additive only, documented in
   `docs/api/` in the same branch, per upstream's rules.
3. **Order:** feature by feature, starting with the screens the frontend migrates first (accounts/admin), then
   job actions (`conflict_because` reasons exist already), then the remaining plain `bad_request` / `not_found`
   errors that reach users. `internal` errors need nothing (the API already returns only a reference number).
4. **The Chinese `message` stays** (it is upstream's field and still useful for logs and `zh-CN`); "Stage B"
   from the earlier decisions becomes: the frontend stops displaying `message` for errors it can map.
5. **Job progress text (`stage_detail`)** is handled separately: upstream's docs say clients must not rely on it,
   and the frontend already works with stage/substage codes. To be planned after the errors.

## First slice (branch `feat/backend-message-keys`)

Account and admin errors already have one code per case (`USER_NOT_FOUND`, `LAST_ADMIN`, `INVITE_USED_UP`, …).
Missing: values that exist only in the Chinese text. Added to `error.details`:

| Code | Added details |
|---|---|
| `INVALID_INVITE_INPUT` | `min`, `max` (ranges) or `max` (note length), next to the existing `field` |
| `INVALID_SETTING` | `field`, `max_chars` |
| `INVALID_API_PROTOCOL`, `INVALID_THINKING`, `INVALID_OCR_PROVIDER`, `INVALID_TEST_TARGET` | `allowed` (list) |
| `INVALID_MAX_WORKERS` | `min`, `max` |
| `INVALID_QUERY` | `allowed` (list), next to the existing `param` |
