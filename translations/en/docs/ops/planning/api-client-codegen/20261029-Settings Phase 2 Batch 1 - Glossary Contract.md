> English translation of [docs/ops/planning/api-client-codegen/20261029-设置类第2批-术语表契约.md](../../../../../../docs/ops/planning/api-client-codegen/20261029-设置类第2批-术语表契约.md). The Chinese original is authoritative.

# Batch 2 of API Endpoints: Glossary Contract (2026-10-29)

[Section 4: "Batch 2 of API Endpoints" in the Interface List (20261022-第1期接口清单.md)] includes 25 endpoints related to: glossary, credentials, synchronization, backup, service providers, fonts, and AI configuration.  These are not yet included in the contract. The frontend team has determined the order in which these will be implemented (in batches, with a frontend-generated batch for each completed backend batch):

1. Glossary (6 endpoints) - **This document**; involves the most manual coding and requires addressing 7 different URL paths.
2. Credentials (4 endpoints)
3. Service Providers (4 endpoints) + Font endpoint (`GET /fonts`) (Font upload will be in Batch 3)
4. Synchronization (4 endpoints)
5. Backup (4 endpoints) (placed after the "Recovery" marker, merged on 2026-10-28)
6. AI Configuration (2 endpoints) (AI functionality will be addressed later).

The `reports/translation-qa` and `layout-fit` endpoints are not being implemented and will not be included.

## Glossary Endpoints

The frontend team specified 6 endpoints, but the actual implementation involves 7 (defined in `frontend/packages/api/src/glossaries.ts`): list, create, read a single entry, save the entire glossary, delete, export to CSV, and parse CSV.  The export functionality returns a file (`text/csv`, `attachment`), so the contract specifies `transport: binary` and does not include an `output` field. All 7 endpoints include the `client_name` field.

New Contract: `glossaries.v1.schema.json`

| Endpoint | `client_name` | Request | Response |
|---|---|---|---|
| `GET /api/v1/glossaries` | `listGlossaries` | `ListGlossariesQuery` | `GlossaryListView` |
| `POST /api/v1/glossaries` | `createGlossary` | `GlossaryUpsertInput` | `GlossaryDetailView` |
| `GET /api/v1/glossaries/:glossary_id` | `getGlossary` |  | `GlossaryDetailView` |
| `PUT /api/v1/glossaries/:glossary_id` | `updateGlossary` | `GlossaryUpsertInput` | `GlossaryDetailView` |
| `DELETE /api/v1/glossaries/:glossary_id` | `deleteGlossary` |  | `GlossaryDetailView` (the deleted entry) |
| `GET /api/v1/glossaries/:glossary_id/export.csv` | `exportGlossaryCsv` |  | File (`binary`) |
| `POST /api/v1/glossaries/parse-csv` | `parseGlossaryCsv` | `GlossaryCsvParseInput` | `GlossaryCsvParseView` |

- The `GlossaryEntryInput` is copied directly from `create-job.v1` (used in the `translation.glossary_entries` field of the task creation process), and the consistency is enforced by `tests/glossaries-shared-definitions.test.mjs`.
- The description text follows the code structure: The list is sorted by `updated_at` from newest to oldest.  The `q` parameter searches for the name, description, and ID (case-insensitive). The `level` parameter accepts `preserve`, `canonical`, and `preferred`.  The `match_mode` parameter accepts `exact`, `case_insensitive`, and `regex` (all recognize aliases, with default values for empty strings).  PUT requests include `expected_updated_at`, and a 409 "glossary_changed" error is returned if they are inconsistent.

## Changes Made

- Contract: `contracts/glossaries.v1.schema.json`, mirrored from `backend/contracts/glossaries.v1.schema.json` (identical byte-for-byte, as verified by `check_parity.py`).
- Generation: The `scripts/generate-types.mjs` script has been updated to generate `src/glossaries.ts` and `dist/glossaries.{js,d.ts}`; `package.json` exports `./glossaries` and the original schema; the `lint-schemas.mjs` list has been updated; and `.gitattributes` ensures that generated files are saved as LF.
- Testing: `endpoint-client-names.test.mjs` pins the names, methods, URLs, request and response types for all 7 endpoints; `package-boundary.test.mjs` pins the exported and generated types; a new `glossaries-shared-definitions.test.mjs` has been added; and the `api_tests::glossaries_contract` test in the Rust API has been updated (to verify that 6 out of the 7 JSON key sets are correct and that the export endpoint returns a `text/csv` file; the 4 request types have the same fields as the contract).
- Documentation: `contracts/README.md`, `docs/api/04-翻译/03-术语表.md`, `docs/api/README.md`, and the frontend handover documentation have been updated. The API behavior has not changed.

## Verification

- Contract: `lint:schemas` (21 files), `generate:check`, `typecheck`, and `npm test` (39 tests passed); `check_parity.py --require-upstream` confirms consistency.
- Rust API: `glossaries_contract` (2 tests) and `route_manifest` (all endpoints registered in the route manifest) passed.  A reverse check was performed: adding a key to both the list items and the request body in the contract caused the tests to fail, and reverting the changes restored the tests to pass.

See the merge description for a complete pre-merge check.