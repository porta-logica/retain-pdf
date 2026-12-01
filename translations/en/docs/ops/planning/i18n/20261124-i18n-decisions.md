> English translation of [docs/ops/planning/i18n/20261124-i18n-decisions.md](../../../../../../docs/ops/planning/i18n/20261124-i18n-decisions.md). The Chinese original is authoritative.

# i18n Framework — Decisions (2026-11-24)

This document addresses the open questions outlined in [20261124-i18n-framework.md](20261124-i18n-framework.md) §9. In cases of disagreement between this file and the draft, this file takes precedence.

## Decisions

1. **Languages:** Initially, support will be provided for `en` (English) and `de` (German). `zh-CN` (Simplified Chinese) will remain a supported language.
2. **Source language is `en`** (this modifies draft principle 4). The `locales/en` directory serves as the reference catalog for type definitions, the `check_locales.py` script, and translators. If a key is missing in any language, it will default to the `en` version, and then to the key itself. There is no fallback to Chinese.
3. **The Chinese `message` field will be removed in stages** (this modifies draft principle 2). This implementation does not adhere to the upstream's "additive only" constraint for this work.
    - Stage A (step 2 of the migration plan): The backend will add `message_key` and `params` alongside the existing `message`.
    - Stage B (after the frontend migration, step 3): The frontend will no longer read the `message` field; the Chinese `message` / `stage_detail` text will be removed from API responses and events. API documentation and snapshots will be updated in the same branch.
4. **Frontend library:** `i18next` + `react-i18next` + `i18next-icu`, as described in draft §4.1.
5. **`stage_detail_key` + `stage_detail_params` will only exist in the event JSON**, not in new table columns. No schema migration is required.
6. **Developer-facing errors** (Python `raise`, Rust `bail!`/`anyhow!` that do not reach the UI) will be converted to English, as a separate, low-priority task. This will be done opportunistically when files are modified, rather than as a dedicated effort. These errors will be plain English strings and will not go through the catalog.

## Impact on the migration plan

| Step | Change |
|---|---|
| 1 | The catalog will be authored in `en` first; `zh-CN` and `de` will be populated from it. A pseudo-locale will be derived from `en`. |
| 2 | No change (additive `message_key`/`params`), i.e., Stage A. |
| 3 | No change. |
| 3b | New: Stage B, removing the Chinese `message`/`stage_detail` text once no frontend code reads it. |
| 5 | Becomes "complete the `de` and `zh-CN` translations". |
| 6 | New: Convert developer-facing errors to English, opportunistically. |