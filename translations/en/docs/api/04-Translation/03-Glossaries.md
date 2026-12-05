> English translation of [docs/api/04-翻译/03-术语表.md](../../../../../docs/api/04-翻译/03-术语表.md). The Chinese original is authoritative.

# Glossary

The glossary can be referenced by its resource ID or included inline within the task request.

## Task Fields

```json
{
  "translation": {
    "glossary_id": "glossary-xxx",
    "glossary_entries": [
      {
        "source": "bond",
        "target": "bond",
        "note": ""
      }
    ]
  }
}
```

- `glossary_id`: References a glossary. Returns a `400` error if it doesn't exist or is disabled (`enabled=false`) (previously `404` if it didn't exist, but still usable if disabled; this behavior will change on 2026-10-22).
- `glossary_entries`: User-provided entries that are merged with the glossary during task creation, overriding existing entries (see "Overriding Entries" below).
- The following fields are written by the server and will override any values provided by the client:
  - `glossary_name`, `glossary_resource_entry_count`, `glossary_inline_entry_count`, `glossary_overridden_entry_count`;
  - After a task is created, the `glossary_entries` field becomes a **snapshot** of the merged glossary (only for read-only access);
  - `glossary_inline_entries`: The user-provided entries after normalization and de-duplication (this field will not be included if it's empty, starting 2026-10-22).

## Glossary API

```http
POST /api/v1/glossaries/parse-csv
GET /api/v1/glossaries
POST /api/v1/glossaries
GET /api/v1/glossaries/{glossary_id}
PUT /api/v1/glossaries/{glossary_id}
DELETE /api/v1/glossaries/{glossary_id}
GET /api/v1/glossaries/{glossary_id}/export.csv
```

The request and response structures are defined by the contract `contracts/glossaries.v1.schema.json` (starting 2026-10-29; the `rust_api::api_tests::glossaries_contract` unit test verifies the key set against the actual API), and the frontend uses this contract to generate types and request functions.  The CSV export is a direct file download without any wrapping.

The `POST /api/v1/glossaries/import` endpoint was removed on 2026-10-22 (it only accepted JSON, not CSV, and was redundant with the `POST` and `PUT` endpoints, and had no callers).

To import from a CSV file, use `parse-csv` → preview → `POST` / `PUT`.

### Listing

`GET /api/v1/glossaries` does **not** support pagination; it returns the entire glossary list at once (because the number of glossaries is typically small).  Optional filters: `enabled=true|false`, `source_lang`, `target_lang`, `q` (searches by name, description, or ID, case-insensitive; no filter if empty).  Unknown parameters return a `400` error.

Use `?enabled=true` for the dropdown list in the task creation screen.

The response is `{items: [...]}`, with each item being a summary: `glossary_id`, `name`, `description`, `source_lang`, `target_lang`, `enabled`, `entry_count`, `created_at`, `updated_at`.  It **does not** include the glossary entries. `GET /glossaries/{glossary_id}` retrieves the full details, including the `entries` field; creating or updating a glossary also returns the full details.

### Creating and Updating

The request body for `POST` and `PUT` requests is the same:

```json
{
  "name": "Quantum Chemistry Terminology",
  "description": "",
  "source_lang": "en",
  "target_lang": "zh-CN",
  "enabled": true,
  "entries": [{"source": "DFT", "target": "Density Functional Theory", "level": "canonical", "match_mode": "case_insensitive", "context": "", "note": ""}],
  "expected_updated_at": "2026-10-22T08:00:00.123Z"
}
```

- `name` and `entries` are required fields (a `400` error with `error.details.reason = "schema_mismatch"` is returned if they are missing; this behavior will change on 2026-11-24, when it will return a `422` error). The `entries` field replaces the entire set of entries.
- `description`, `source_lang`, `target_lang`, and `enabled` are optional: they use default values if not provided (empty string, `true`).
  **`PUT` requests preserve the original values** (starting 2026-10-22; previously, these fields would be cleared, and `enabled` would be reset to `true`). An empty string will clear the field.
- The `context` and `note` fields within the entries are not preserved: providing empty strings will clear the values.  When editing, the existing entries are returned as is.
- `expected_updated_at` (optional, only applicable to `PUT` requests): If provided, the glossary is only updated if its `updated_at` field matches the provided value. Otherwise, a `409` error is returned with `error.details.reason = "glossary_changed"`, requiring the client to re-read the glossary and retry the update. If not provided, the update proceeds normally.
- `PUT` requests only modify existing glossaries: a `404` error is returned if the glossary does not exist (including if it was deleted after being read).  A `PUT` request will not recreate a deleted glossary.
- The `updated_at` field is precise to the millisecond (starting 2026-10-22; older glossaries are only precise to the second).  Each save operation updates the `updated_at` field to a later time.
- The `glossary_id` field in the request body is ignored (previously, it was used to distinguish between creating a new glossary and updating an existing one in `POST /glossaries/import`), but it's retained to avoid returning a `400` error for older requests that include it. Unknown fields in the request body return a `400` error.

### Entry Fields

- `level`: `preserve` (keep the original text), `canonical` (use a fixed translation), or `preferred` (use the recommended translation). An empty string is equivalent to `preferred`.
- `match_mode`: `exact` (exact match, case-sensitive), `case_insensitive`, or `regex`. An empty string is equivalent to `exact`.
- The JSON API (`POST`, `PUT`, and `glossary_entries` in the task creation request) supports both English and Chinese aliases, but **returns a `400` error for unknown values**. The original word is included in the error message. CSV files are more lenient: unknown values are assigned default values.
- If `match_mode=regex`, the original word must be a valid regular expression, or a `400` error is returned along with the original word. The translation uses Python's `re` module, so syntax that is not supported by Rust (e.g., lookarounds, backreferences) will be rejected.
- If `level=preserve`, the `target` field can be empty, in which case the backend will set it to the `source` field. If either `source` or `target` is missing, a `400` error is returned.
- Entries with all fields (original word, translation, note, and context) empty are skipped; this rule also applies to CSV files (previously, only the first three fields were checked).

### Overriding Entries

The same key is used for de-duplication and overriding inline entries: **(original word, context)**. The original word is compared in lowercase for `match_mode=case_insensitive`; `exact` and `regex` are case-sensitive. The entry with the latest value takes precedence.

For example, entries for "US" (United States) and "us" (microsecond) will both be preserved, as will entries for the same word ("bond") with different contexts (e.g., "bond" in chemistry vs. "bond" in finance). Previously, only the "original word with spaces removed and converted to lowercase" was used as a key, and entries were silently merged into the last one (this behavior changed on 2026-10-22).

### CSV Import

Users can select or drag and drop a CSV, TSV, TXT, or XLSX file (maximum 2 MB) in the "Settings → Glossary → Import File" section, or paste text directly.

The file is decoded locally, supporting automatic detection of UTF-8, GBK/GB18030, and UTF-16 with BOM. Users can manually select the encoding if the decoding fails.

Excel XLSX files can be imported directly by selecting the desired sheet. Older XLS files must be saved as XLSX or CSV. A CSV template with a complete header is provided.

Before importing, the first 5 rows are displayed as a preview, along with the number of rows, the number of duplicate entries, and any field validation errors. Users can adjust whether the first row is treated as a header, the delimiter, and the mapping of columns to the six fields.

By default, the import process performs a "merge" operation, de-duplicating entries based on the original word and context. Imported entries override entries with the same key. Users can also choose to "replace the current entries."

The import results are first displayed in an editing area, showing the number of entries and the number of duplicates. Clicking "Save" writes the entries to the glossary.

If the result is empty, the parsing fails, or the merge results in more than 1000 entries, the original draft is preserved. Unparsed import content must be imported or cleared before saving.

The glossary list can be searched, and the editing area can search for the original word, translation, note, or context. Users are prompted to save any changes before switching, creating, or closing.

The editing area allows users to modify the context, select entries, and select all visible entries. Batch deletion requires confirmation, and deletions take effect after saving. Hidden selected entries are also included in the deletion range.

`parse-csv` only parses the file and does not save it; it returns the `entries` and `entry_count`, as well as the `duplicate_count` (number of rows discarded due to de-duplication, added on 2026-10-22).

- If a header row is present, the columns are recognized based on the header. **Both the original word and the translation columns must be recognized for the header to be valid.** Column names are case-insensitive and ignore leading/trailing whitespace. The following aliases are recognized:

  | Field | Header Aliases |
  |---|---|
  | Original word (`source`) | `source`, `src`, `term`, `original`, `原词`, `原文`, `术语` |
  | Translation (`target`) | `target`, `dst`, `translation`, `translated`, `译文`, `翻译`, `目标译文` |
  | Note (`note`) | `note`, `notes`, `comment`, `comments`, `备注`, `说明` |
  | Level (`level`) | `level`, `glossary_level`, `mode`, `action`, `类型`, `模式`, `动作` |
  | Match mode (`match_mode`) | `match`, `match_mode`, `match-mode`, `匹配`, `匹配模式` |
  | Context (`context`) | `context`, `上下文`, `语境` |

  If no header row is present, the column order is `original word, translation, note`, and columns 4 and beyond are ignored. `level` defaults to `preferred`, and `match_mode` defaults to `exact`.
- The values for `level` and `match_mode` in the cells are also recognized using the same aliases as in the JSON API:
  - `preserve`: `keep`, `keep_origin`, `keep-original`, `do_not_translate`, `not_translate`, `no_translate` (and hyphen variations), `不翻译`, `保留`, `原文保留`;
  - `canonical`: `fixed`, `fixed_translation`, `fixed-translation`, `required`, `强制翻译`, `固定翻译`, `专业译法`, `标准译法`;
  - `preferred`: `prefer`, `推荐`, `推荐译法`, `建议译法`;
  - `regex`: `正则`; `case_insensitive`: `case-insensitive`, `ci`, `ignore_case`, `ignore-case`, `大小写不敏感`, `忽略大小写`;
    `exact`: `精确`, `精确匹配`, `区分大小写`.

  Example: `{"csv_text": "Original word,Translation,Level,Match Mode,Note\nHartree-Fock,,Keep,Ignore Case,Keep the original\nDFT,Density Functional Theory,Fixed Translation,Ignore Case,Fixed translation\n"}`.
- Commas, tabs, and semicolons are automatically detected as delimiters. The parser follows the CSV quoting rules: a header row is prioritized, and if not found, the parser checks if multiple columns can be split. If the first row can be split into multiple columns using the tab character, the tab character is assumed to be the delimiter (this applies to cells copied from Excel that do not have quotes; commas within a non-quoted field will not be treated as delimiters, starting on 2026-11-09), and then the number of rows and columns is checked for consistency.
- Error messages include the row number: `row 3: glossary entry requires both source and target`. (Row numbers start at 1, including the header row).
- If a cell starts with `'` followed by `=`, `+`, `-`, `@`, a tab, or a carriage return, the `'` is removed (it is added during export; see below).

`GET /glossaries/{glossary_id}/export.csv`: Returns a `text/csv; charset=utf-8` file with a UTF-8 BOM at the beginning. The `Content-Disposition` header is `attachment; filename*=UTF-8''<name>.csv`, where `/` and `\` in the `<name>` are replaced with `_`.
The columns are `source,target,note,level,match_mode,context`. Cells that start with `=`, `+`, `-`, `@`, a tab, or a carriage return have a `'` added to the beginning to prevent spreadsheet software from interpreting them as formulas; this `'` can be removed when pasting into `parse-csv`.

## Limits

| Item | Limit | Action if exceeded |
|---|---|---|
| Name | 1-120 characters | `400` |
| Description | 500 characters | `400` |
| `source_lang`, `target_lang` | 64 characters | `400` |
| Number of entries per glossary (after de-duplication) | 1000 | `400` |
| Original word, Translation | 200 characters each | `400` |
| Note | 500 characters | `400` |
| Context | 500 characters (starting 2026-10-22) | `400` |
| Number of entries in the task request (including inline entries) | 1000 | `400` |
| Request body (including `csv_text` in `parse-csv`) | 2 MB (default) | `413` |

## Snapshots and Retries

- The `glossary_id`, `glossary_name`, merged `glossary_entries`, and several counters are included in the snapshot stored in the task request. The user-provided `glossary_inline_entries` are also stored separately.  The translation uses only the snapshot: changes to the glossary after the task is created or deleted do not affect the translation; a task that fails during processing will not cause changes to the glossary. Re-rendering or minor edits do not trigger a re-parse of the glossary.
- When a task is **re-run** (`POST /jobs/{job_id}/actions/resume` continues a paused task, `retry-stage` creates a new task for the OCR/translation stage, `resolve-ocr-ambiguity` triggers a confirmation), the **current glossary is used**, along with the user-provided inline entries that were present when the original task was created.  First, the `glossary_entries` are replaced with the `glossary_inline_entries`, and then the process is the same as when the task was originally created (starting 2026-10-22).  Therefore, any changes or deletions made to the glossary after the task was created, or any translations that were added or deleted, will be reflected in the re-run.
  - Before 2026-10-22, if a task did not have a `glossary_inline_entries` field, `glossary_inline_entry_count` was 0, which meant that there were no inline entries.  If it was not 0, it was unclear which entries were inline, so the old behavior was used: the entire snapshot was treated as inline entries.
  - If the glossary used by the original task no longer exists (including if it was deleted after being read), a `409` error is returned with `error.details.reason = "glossary_missing"`. If the glossary is disabled, a `409` error is returned with `glossary_disabled`.  The `overrides.translation.glossary_id` field in `retry-stage` can be used to specify a different glossary or an empty string to bypass the glossary lookup; the `resume` operation only accepts overrides for the translation model key, and changes to the glossary must be done by recreating the task.  These reasons are only known at submission time and are not included in the `disabled_code` field of `GET /jobs/{job_id}/actions`.
  - Re-rendering tasks do not use the glossary; the snapshot is passed through unchanged.

## Frontend Rules

- Glossary management is handled through the `/glossaries` endpoint.
- When creating a task, prioritize providing the `glossary_id`. Use `GET /glossaries?enabled=true` for the dropdown list.
- A small number of temporary terms can be provided inline in the task using `glossary_entries`.
- When saving changes, the `context` field of each entry is passed through unchanged. The `updated_at` field from the details is included as `expected_updated_at` to trigger a `409 glossary_changed` error if the glossary has been modified.
- The glossary injection strength is controlled by the `translation.glossary_mode` field: `matched` (default) includes only the terms from the original text that appear in the glossary in the prompt; `all` includes the entire glossary, and `off` disables glossary injection.
  String replacement is not performed. The standard translation engine checks if the original text includes glossary terms, but if the translated text does not contain the expected translation (for `preserve` level entries, the original word is checked; for other levels, the translation is checked), a `glossary_term_missing` warning is generated. A repair stage (enabled by default, subject to a usage limit) re-translates the affected sections using the glossary. Automatic term extraction suggestions are only included in the prompt and are not checked or modified (see `retainpdf_translation/llm/shared/control_context.py`, `llm/validation/quality.py`, and `services/agents/repair.py` in the translation engine package). Agent translation uses a different process for defined terminology and paragraph-level review. If a glossary is enabled, the translation manifest (`translation-manifest.json`), diagnostics, and process summary include a summary of glossary usage.
- Excel files are read by the frontend and converted to CSV text, which is then passed to `parse-csv` or directly as a JSON object. The backend does not parse Excel files.
- `DELETE /glossaries/{glossary_id}` returns the details of the deleted glossary.