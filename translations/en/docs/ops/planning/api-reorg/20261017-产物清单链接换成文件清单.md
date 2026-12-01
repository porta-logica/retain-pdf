> English translation of [docs/ops/planning/api-reorg/20261017-产物清单链接换成文件清单.md](../../../../../../docs/ops/planning/api-reorg/20261017-产物清单链接换成文件清单.md). The Chinese original is authoritative.

# Product List Links Replaced with File List Links

> Date: 2026-10-17
> Reason: Based on section 3, "No Change for This One," of the document "[Link Change List for Returning Links](./20261017-Link Change List for Returning Links.md]," which lists items that should not be changed. The frontend has already updated the code to read from `/jobs/{id}/files` instead of `/artifacts` and `/artifacts-manifest`. This change can now be implemented.
> Branch: `refactor/links-to-files`, to be merged after the frontend branch.

## What Has Changed

The field names remain the same; only the values have changed. `{id}` represents the job ID, and `{doc}` represents the document ID. The prefix `/api/v1` is consistent.

| Field                        | Old Value                 | New Value                 |
|------------------------------|---------------------------|---------------------------|
| `artifacts.manifest_path` / `manifest_url` | `/jobs/{id}/artifacts-manifest` | `/jobs/{id}/files`       |
| `actions.open_artifacts`     | `/jobs/{id}/artifacts`   | `/jobs/{id}/files`       |
| `links.artifacts_path` / `artifacts_url`  | `/jobs/{id}/artifacts`   | `/jobs/{id}/files`       |
| `links.artifacts_manifest_path` / `artifacts_manifest_url` | `/jobs/{id}/artifacts-manifest` | `/jobs/{id}/files`       |
| `source_pdf`'s `resource_path` / `resource_url` (when the document ID is known) | `/jobs/{id}/artifacts/source_pdf` | `/documents/{doc}/files/source.pdf?download=1` |

- The structure of the data returned by the new endpoint (`JobFilesView`: `job_id`, `output`, `pages`, `internal`) is different from the old endpoint.
  The code that reads these links must parse them based on the `/files` structure and not the `ArtifactLinksView` or `JobArtifactManifestView` structure.
- The old `/artifacts/<name>` endpoint defaulted to downloading the file, so the new link includes `?download=1`.
- The method for obtaining the document ID is the same as in the document library: first, check the job's upload history; if not found (for jobs created from reused product artifacts from other jobs), then check the job table for a manually entered ID.
  If neither is found, the `source_pdf` will continue to use the old URL.
- The old `/artifacts` and `/artifacts-manifest` endpoints (including those under `/ocr/jobs/`) are still registered and have not been removed.
  For directories without new file names, the `resource_path` will still be the old `/artifacts/<name>`.

## Contract

`contracts/reader-data.v1.schema.json` (identical copy of the file in `backend/contracts/`):

- A new endpoint `GET /api/v1/jobs/:job_id/files` has been added, returning `JobFilesView`, along with the definitions for `JobFileEntryView` and `JobPagesView`.
  The fields and the Rust `JobFilesView` (including `attempt`, `source`, entry `updated_at`, and `stage` from the `feat/files-view-extras` feature) are mapped one-to-one:
  - `job_id`, `attempt`, `source`, `output`, and `pages` are required; `source` and `output` refer to the same `JobFileEntryView` entry.
  - `internal` is only available to administrators (and single users); if it's not present, the entire field does not appear and is therefore not required.
  - `size_bytes`, `updated_at`, `stage`, and `page_count` can be `null` (the fields always exist).
- The `/artifacts` and `/artifacts-manifest` entries have been added with a `note` indicating that they are deprecated and replaced by `/files`. Because the structures are different, they are not aliases and are listed separately.
- The generated TypeScript types (`contracts/src/reader-data.ts` and `contracts/dist/reader-data.d.ts`) have been regenerated.

## Testing and Snapshots

- A new test has been added to `job_view_contract.rs`: It uses the file export snapshot fixture (with a document and registered artifacts) to make a real request to `/files`, validates it against the contract, and compares the field names layer by layer, including `source` (which points to `/documents/{doc}/files/source.pdf` when a document ID is available), and verifies that the task details include links to `/files`, and that the `source_pdf` in the product list points to the same file.
- The `book_document_id` used for finding the document ID in the product list and for the `/files` `source` is the same one used by the task view and document library views. A separate one has not been written.
- `models/view/tests.rs`: The assertions for `open_artifacts` and `links.artifacts_*` have been changed to `/files`.
  There is one test case each for the `source_pdf` with and without a document ID.
- The file export snapshot `file-responses.txt` has been regenerated, with only 10 lines changed, all related to the fields mentioned above:
  Each example includes `open_artifacts`, `manifest_*` (both places), and the `source_pdf` entry in the product list.

## Frontend Tasks

- The code that reads `artifacts_path`, `artifacts_url`, `manifest_path`, `manifest_url`, `actions.open_artifacts` should now request data in the `/files` structure. As mentioned, the frontend has already been updated to read from `/files`. This section is a confirmation: avoid any code that assumes these links return the old structure.
- If the frontend uses the `source_pdf` link (when the document ID is known) for any logic, it needs to be updated accordingly. The link has changed from `/artifacts/source_pdf` to `/documents/{doc}/files/source.pdf?download=1`.