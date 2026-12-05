> English translation of [docs/ops/planning/api-reorg/20261019-删标签残留和资产接口.md](../../../../../../docs/ops/planning/api-reorg/20261019-删标签残留和资产接口.md). The Chinese original is authoritative.

# Dropping Tags and Assets

> Date: 2026-10-19
> Branch: `chore/drop-tags-and-assets`
> Reason: [Library API Audit](20261019-library-interface-audit.md) A2, B11, B12; The user defined "remove all" in the second and third lines of the [Library API Deletion](20261019-library-interface-removals-and-retentions.md) section.

## I. Removing Tag Residues

The tag `2026-09-26` was deleted (commit `c3d44ff8`: the `document_tags` table is no longer created, `DocumentRecord.tags`, `ListDocumentsQuery.tag`, and `PatchDocumentInput.tags` are removed), but the following sections are still sending, reading, and writing it, all of which are silently ignored.

| Location | Before | After |
|---|---|---|
| AI Service `list_documents` tool (`backend/ai/retainpdf_ai/tools.py`) | The `tag` parameter is included for the model (with the description "filter by tag, optional"), and the description includes "title, tag, reading status"; each result includes `"tags": null`. | The `tag` parameter and the `tags` field in the result are removed; the description is changed to "title, page number, reading status". |
| AI Service `RustApiClient.list_documents` (`rust_client.py`) | Includes the `tag` parameter; if non-empty, it sends `?tag=`. | Removed. |
| Registration form `router/documents.rs` (book PATCH description) | Describes changing the information of a book (title, tag, reading status, etc.). | Describes changing the information of a book (title, reading status) - `PatchDocumentInput` now only has these two fields. |
| Documentation | `library-api.md` §1 mentions `tag=`, `tags[]`, `tags?`, and the "overall replacement" semantics; the migration path mentions "getting the tag"; `docs/core/api/index.md` and `api-spec/jobs-document-history.md` mention `total` applied to `tag`. | All removed. |
| Tests | `api_tests/library_data.rs` still includes `"tags": [...]` when patching a book. | Removed. |

There is no other code for reading or writing tags in Rust (`git grep`: the remaining `tag` instances are `serde`'s `#[serde(tag = …)]`, XML tag parsing for WebDAV, and a local variable named `tag` in the collection workspace tests). The other `tags` instances in the AI service are capability tags in the `fx` model directory (`fx_openai_bridge.py`) and are not related to the library.
There are no snapshot tests for the description and schema of the AI tool, so they do not need to be re-recorded. The new test `test_list_documents_tool_has_no_tag_filter_or_tags_field` pins the schema, result, and emitted query parameters.

The frontend has already been refactored in `refactor/drop-document-tags` (the book list only sends `limit`, `offset`, `reading_status`, `collection_id`, and `q`; PATCH only sends `title` and `reading_status`). See the latest section of [Frontend Handoff](../../../core/frontend/backend-changes-handoff.md).

**Step not yet completed:** After the frontend and AI stop sending these fields, add `deny_unknown_fields` to `ListDocumentsQuery` and `PatchDocumentInput` to reject unknown fields (400, according to the rules in [Rejecting Unknown Fields in Request Bodies 400](20261019-task-interface-rules-and-removals.md)). This will not be done this time, but will be done separately after both branches are merged into `main`.

## II. Deleting `POST /api/v1/assets` and `GET /api/v1/assets/:asset_id`

These endpoints were used for saving screenshots. Since saving is deprecated as of 2026-09, there are no callers (checked with `git grep` on the frontend, `backend/ai`, `backend/cli`, `scripts`, `ops`, and tests): there is only one Rust test that checks the upload limit). It was originally `closed` in a multi-user environment.

The following were deleted:

- Two lines in the registration form `router/ai.rs`; the `upload_asset_route` and `download_asset_route` functions in `routes/library_extras.rs` (the files remain, the session handling functions are still inside, and the architecture check whitelist entries are still valid).
- `retainpdf-library/src/assets.rs` (`store_asset`, `load_asset`, `AssetDownload`), `api.rs` (`store_asset_view`, `load_asset_view`), and the exported facades in `LibraryDeps.asset_config`.
- `db/assets.rs` (`save_asset`, `get_asset`).
- Core package `AssetRecord`, `config/asset.rs` (`AssetConfig` and `AppConfig.asset`), and the environment variables `RUST_API_ASSET_MAX_BYTES` and `RUST_API_ASSET_ALLOWED_MIMES` are no longer read.
- `classify_param` in the account package (`asset_id` - no routes use this path parameter anymore).
- Test `asset_upload_enforces_configured_stream_limit_without_trusting_content_length` (replaced with `asset_routes_are_gone`: both addresses return 404), and 4 unit tests in `assets.rs` in the library package and 3 unit tests in `config/asset.rs` in the core package were removed along with the files.
- Documentation: `library-api.md` section 5 is changed to "deprecated", the resource entry list and multi-user disable list in `docs/core/api/index.md`, the limit table in `api-spec/storage-and-errors.md`, `BOUNDARIES.md`, `RUST_API_ARCHITECTURE.md`, and `RUST_API_DIRECTORY_MAP.md`; `docs/api/00-接口目录.md` and `backend/api/docs/routes.txt` were regenerated (162 → 160 endpoints).

### `assets` table, synchronization, `data/assets/`: Keep for now

**Decision:** This time, the table and directory will not be deleted, but the code will no longer write or read from them. Reason:

1.  Migration is versioned (`database/retainpdf-db/src/db/schema/migrations/mod.rs`: entries that have been deployed cannot be changed or deleted), and `v02` will still create the `assets` table and add an `asset_id` column to `favorites`. Deleting the table would require a new migration like `v28 DROP TABLE`.
2.  Deleting the table would also require deleting the synchronization: `v19` added three triggers to `assets` to write to `sync_dirty`, and the synchronization engine treats `asset` as an entity (`db/sync.rs`'s `SYNC_KINDS`, `SYNC_SEED_VERSIONS`, `entity_spec`, and `sync/files.rs`'s `SYNCED_ROOTS` and finding files under `assets/` by hash). If the table is deleted but `asset` remains in the entity table, devices that have previously synced will error during the next registration. Removing `asset` from the entity table will cause old versions of the device to continue sending `asset` records as if they were "new versions", which will remain pending (`engine.rs`'s `consider`), and the `asset` rows in the device's `sync_dirty`, `sync_entities`, and pending records will also need to be cleared.
3.  The `favorites` table is also deprecated (the endpoint is deleted, but the table and synchronization type remain), and the `favorites.asset_id` column points to this table. It would be cleaner to remove both tables at once.
4.  The files in `data/assets/` are screenshots that users have previously saved, and it is not appropriate to automatically delete user files when starting. There is currently no code that will create this directory, and synchronization will still include existing files.

**To be done separately (in a separate branch, with favorites and assets):** A new migration will delete the `favorites` and `assets` tables (the triggers will also be removed), remove `favorite` and `asset` from the synchronization type table, `entity_spec`, `SYNCED_ROOTS`, clear the `asset` and `favorite` entries from the device's `sync_dirty` / `sync_entities` / pending records, and have `consider` discard these deprecated entities instead of pending them. The decision of whether to delete `data/assets/` and how to inform users will be made later.

## Impact on the Frontend

- Asset endpoints: No callers, no impact.
- Tags: The frontend has already been refactored in `refactor/drop-document-tags`; this change on the backend simply removes mentions of tags in the documentation and instructions; the endpoint behavior has not changed (`tag` and `tags` are still ignored).