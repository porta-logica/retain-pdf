> English translation of [docs/ops/planning/api-reorg/20261022-设置与平台接口删留.md](../../../../../../docs/ops/planning/api-reorg/20261022-设置与平台接口删留.md). The Chinese original is authoritative.

# Configuration and Platform Interface Deletion/Modification

> Date: 2026-10-22
> Reason: Based on the findings of the "[Configuration and Platform Interface Audit](20261022-settings-and-platform-interface-audit.md)" (Section 3), user input was required.

On 2026-10-22, the user confirmed the following four changes based on the audit recommendations:

| Task | Decision |
|---|---|
| Glossary terms used during re-runs and stage retries | **Use the existing table**, and add the user's inline entries: <br>• Store the actual inline entries within the task request (only increment `translation.glossary_inline_entries`); before re-running, revert to the original glossary and then parse it; <br>• For older tasks without this field, maintain the original behavior; <br>• If the glossary table has been deleted, return a 409 `glossary_missing` error during a re-run. |
| Glossary PUT operation: Removing fields not displayed in the interface | • Backend: Top-level fields not present in the request will retain their original values; `name` and `entries` remain mandatory fields; <br>• Frontend: When editing a row, the original `context` of the glossary entry will be preserved; <br>• Creating a task with a table where `enabled=false` will result in a 400 error; the list will include `?enabled=true` for use in the dropdown. |
| Interfaces with no calling parties | • Delete `POST /api/v1/glossaries/import` and `POST /api/v1/internal/model/jobs/:job_id/capability`; <br>• Keep `GET /api/v1/providers/ocr`, and update the contract to remove the "server-only" option that was previously the default; <br>• Keep the 5 credential interfaces, and update the documentation to clarify "when copies created for task import are cleared"; `PUT` operations are not allowed to modify the `kind` field. |
| CORS for single-machine mode | Tighten the restrictions and create a separate entry: First, determine which origins are used by the desktop shell, `file://`, and the development stack, and then verify with the frontend. Then, restrict the single-machine CORS to only allow access from the local page and the desktop shell. |

The following changes were made based on the audit recommendations, without explicit user input:
- The key used for glossary deduplication was changed to "exact match, case-sensitive + `context`"; the `parse-csv` response now only increments `duplicate_count` (Section 3, item 3).
- Only the frontend placeholder in the CSV paste box was modified; the backend default column order remains unchanged; the backend error message now includes the row number (Section 3, item 4).