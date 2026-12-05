> English translation of [docs/ops/planning/state-management/20261126-状态梳理-书库和用户数据.md](../../../../../../docs/ops/planning/state-management/20261126-状态梳理-书库和用户数据.md). The Chinese original is authoritative.

# State Analysis: Book Repository and User Data (2026-11-26)

> Appendix, belonging to [Backend State Management Design](20261126-Backend-State-Management-Design.md). Scope: Book repository entries, translation versions, question records, glossary, credentials, backups, and synchronization.
> The original text is a read-only analysis from a proxy agent on 2026-11-26, snapshot 076ec527a. Only the local paths have been removed and the titles standardized; the conclusions remain unchanged.
> **The verification status, severity, and which step in the roadmap each issue belongs to are determined by the "Issue List" in the main file.** The "Reproduce / Read Code / Guess" entries in this document are self-assessments made during the analysis.
> Issue 1 in this document (deleting books without upload records during startup) has been fixed: the local main branch 223267ee8 has been changed to only count and not delete. The original description is preserved below.
> "Previous version" refers to [Translation Status Review](../translation-state/20261126-Translation%20Status%20Review.md).

Original title: User Data State Analysis: Book Repository, Reading, Question Answering, Glossary, Credentials, Settings, Accounts, Backup (2026-11-26)

Read-only review, snapshot `retain-pdf-audit` @ 076ec527a. Following the translation status review ([Translation Status Review](../translation-state/20261126-Translation%20Status%20Review.md)),
items mentioned there (block state, breakpoints, fingerprints, Windows disk writing) will not be repeated. The evidence level remains the same: **Reproduce / Read Code / Guess**.

The following paths omit the prefix: `db/` = `database/retainpdf-db/src/db/`, `lib/` = `backend/packages/retainpdf-library/src/`,
`prov/` = `backend/packages/retainpdf-providers/src/`, `jobs/` = `backend/packages/retainpdf-jobs/src/`, `data/` = `backend/packages/retainpdf-data/src/`.

## Conclusion

1. **The biggest risk is a "startup cleanup" process:** `db.init()` deletes all local user data associated with books that do not have upload records. This deletion is synchronized to all devices.
   When synchronization is enabled, the book and its upload are two independent synchronization entities. Restarting when the book arrives before the upload triggers this. The first two paragraphs have been reproduced in the live code (see Issue 1).
2. The identity of a "book" is maintained by a consistent string: `library_items.item_id` = `item_files.file_id` = `uploads.content_hash` = `jobs.document_id`
   = the `document_id` in the API. There are no foreign keys for books → uploads and books → jobs. Data integrity relies on startup backfilling and cleanup processes to "reconcile" the data, but this reconciliation deletes user data.
3. User-created content is scattered in three places: the database (book metadata, tags, collections, question records, translation version selections), the **task directory** (manually edited translations `revisions.v1.jsonl`), and **private files in the data directory** (credential store, PI sessions). Only the first location has backups, foreign keys, and cascading deletion; the other two are managed by "re-runnable tasks" or are not maintained at all.
4. The "which translation version is being read" issue has no question anchors, and is not included in synchronization (translation versions are only on the local machine). Switching versions, re-translating, or using multiple devices can silently cause incorrect versions to be used.
5. Most of the multi-user code is lazy in single-machine mode, but triggers related to attribution, idempotence, and AI-specific keys run on every request (see section 7).

---

## 1. State List

The "Crash" column indicates the state of the process during writing or after a normal restart.

### 1.1 Book Repository Entries (v36/v37)

| Status | Storage | Truth / Derived | Author | Reader | Lifecycle | Reference | Deletion Cascade | Crash/Restart |
|---|---|---|---|---|---|---|---|---|
| Book (entry) | `library_items` row; `item_id` = PDF content sha256 (multi-user includes account sha256) | Truth | Upload create: `db/uploads.rs:50-61` → `db/documents/crud.rs:224-258` (same transaction); synchronization write `db/sync.rs:1143-1210` | View `library_documents`, synchronization | Create: upload; Modify: only change `updated_at`; Delete: `db/documents/crud.rs:683-689` (delete book, startup cleanup, synchronization delete) | Primary key; `parent_item_id` self-referencing foreign key (not yet used) | Cascade delete book entries, authors, files, book title suggestions, tag relationships, collection members, entry associations; further cascade translation versions, question records | Created in a transaction, safe. **Deleted by startup cleanup** (Issue 1) |
| Book metadata (title, year, DOI...) | `item_references` 1:1 | Truth | Create: `crud.rs:246-249` (title = filename); User modify: `crud.rs:380-395` (locked); Book title suggestions: `db/document_metadata_suggestions.rs:149-205` | View, book folder, book title in task list `crud.rs:264-286` | Follows entry | Foreign key → `library_items` | Follows entry | Safe |
| Book title source, lock, adopted suggestion | `item_references.title_source/title_locked/title_suggestion_id` | Truth | Same as above | Book title suggestion interface determines if automatic change is possible `lib/metadata_suggestions.rs:480-483` | Same as above | `title_suggestion_id` **stores only ID**, no foreign key | None | Safe |
| Author | `item_creators` | Truth | Apply book title suggestion, synchronization | View `authors_json` | Same as above | Foreign key | Follows entry | Safe |
| Book title suggestion | `item_title_suggestions` | Truth (candidate) | `db/document_metadata_suggestions.rs:65` | Book title suggestion interface | Create: User click; not deleted separately | Foreign key → entry; `source_job_id` **stores only ID** | Follows entry; suggestion remains even if the task is deleted | Safe |
| PDF file record | `item_files` (`file_id` = book number) | Truth (file metadata) + several derived columns | `crud.rs:250-256`; Refresh only on duplicate upload `crud.rs:233-238` | View, reading, question record foreign key | Delete: follows entry | Foreign key → entry (nullable column + two triggers to ensure not null) | Cascade translation versions, question records | Safe |
| Reading status | `item_files.reading_status` | Truth | `crud.rs:396-401` (PATCH) | List filtering | — | — | Follows file | Safe; **synchronized** |
| Last opened time | `item_files.last_opened_at` | — | **No writer** | Interface reads, always null | — | — | — | Dead column (Issue 8) |
| Book card pointer | `item_files.active_job_id` | **Derived** (result calculated by the task and stored) | Submitted at `jobs/lifecycle/launcher.rs:177`; revert on failure `crud.rs:644-659`; fix after task deletion `crud.rs:630-634`; fix at startup `crud.rs:71-86` | Book card, view | Follows task | **Stores only ID**, no foreign key | None (fixed by repair function after task deletion) | Submitted writes are "best effort," logs only on failure; `repair_wrong_document_cards` is a fallback; **synchronized**, the other side may not have this task yet |
| Page count | `item_files.page_count` | Semi-derived (page count during upload, refreshed when the task succeeds `crud.rs:672-677`) | Upload, task | List; reading and covering uses actual PDF page count `lib/merge/page_count.rs` | — | — | — | Safe |
| Upload record | `uploads` (`content_hash` corresponds to the book) | Truth (location of the original PDF) | `db/uploads.rs:39-61` | Find original `crud.rs:444-480`, filter books without upload `crud.rs:121-123` (books **not in the list** without upload) | Same PDF can have multiple entries; delete book deletes all; recycle unused after timeout `db/retention.rs:144-190` | `content_hash` → book **stores only ID**, no foreign key | Deleted by code when deleting book `crud.rs:612-617` | Book and upload are **separate synchronization entities**, can only reach halfway (Issue 1) |
| Tag | `tags`; number = `tag-` + name sha256 first 16 characters | Truth | `db/tags.rs:80-131` | Book list, book folder | Number remains unchanged when renamed (existing number calculated by the old name) | Primary key | `item_tags` cascade | Safe; same name on two devices is the same |
| Tag on book | `item_tags` | Truth | `db/tags.rs:136-160` | List filtering | — | Foreign key → entry, tag | Bidirectional cascade | Tag may not arrive during synchronization, and changes to the entire book are paused in the waiting area |
| Collection | `collections` (can be nested) | Truth | `db/collections.rs:13-100` | List | Delete: `lib/collections.rs:71-86`, also delete `data/collections/<id>/` | `parent_id` foreign key SET NULL | Member cascade; sub-collections become top-level | Safe |
| Collection member | `collection_items` | Truth | `db/collections.rs:104-135` | List filtering | — | Foreign key → collection, entry | Bidirectional cascade | Separate synchronization entity, parent row is paused if it hasn't arrived |
| Entry association | `item_relations` | Truth | No interface yet | None | — | Bidirectional foreign keys | Cascade | — |
| Recycle bin | `library_items.deleted_at` | — | **No writer**, view **does not filter** | — | — | — | — | Displays on old devices even though it has been deleted on the new version (5b is known) |

### 1.2 Reading, Translation Version, Derived Cache

| Status | Storage | Truth / Derived | Author | Reader | Lifecycle | Reference | Deletion Cascade | Crash/Restart |
|---|---|---|---|---|---|---|---|---|
| Translation Version | `translation_versions` | Truth ("Which tasks count as one translation version") | Create: `db/translation_versions.rs:50-59`, determined by `jobs/lifecycle/launcher.rs:199-241` | Reading, version list, full-text index, book folder | Rename, hide `translation_versions.rs:128-144`; not deleted separately | `document_id` foreign key → file; `base_version_id` **stores only ID** | Follows book deletion; empty version remains after all tasks are deleted (not displayed in the list) | Created in a transaction, safe; version creation and task hanging are two separate writes, and a crash in between leaves an empty version; hanging version is in the transaction after the task is landed, and a failure only logs |
| Tasks in the translation version | `translation_version_jobs` | Truth | `translation_versions.rs:62-69` | Same as above | — | Foreign key → task, version | Bidirectional cascade | Same as above |
| Current version | `item_files.chosen_version_id` (empty = automatic) | Truth (user selection) | `translation_versions.rs:180-187`; clear when hidden `:140` | `lib/reading.rs:78-113` | — | Foreign key SET NULL | Version row is cleared, but the version itself is not cleared; reading quietly reverts to automatic `reading.rs:100-108` | Only on the local machine, not synchronized (`db/sync.rs:73-80`) |
| Merged reading directory | `data/documents/<book>/merged/<fingerprint16>/`, `reading.json` records participating tasks | Derived cache | `lib/merge/build.rs:180-190` | Virtual task `merged-<book>-<fingerprint>`: `retainpdf-api-base/src/job_loading/merged.rs:103-140` | Clears used versions older than 1 day `build.rs:342-360` | Directory name contains book number; `reading.json` **stores only ID** for tasks | **Not deleted when book is deleted** (Issue 4) | Temporary directory is cleared next time it is started |
| Cover, thumbnail, page preview | `data/documents/<book>/cover.jpg…`, `pages/` | Derived cache | `retainpdf-files/src/derived_artifacts*.rs` | Book repository, reading | Page preview is periodically cleared `derived_artifacts/retention.rs:175-190`; cover is not cleared | Directory name = book number | **Not deleted when book is deleted** | None |
| Full-text index | `blocks_fts` (`document_id`, `job_id`, page, block) | Derived | Task completion, startup backfill `db/documents/backfill.rs:59-70`, background reconciliation `lib/library_refresh.rs:65-84` | Search | Rebuild based on the current version | All **store only ID** | Deleted by code when book or task is deleted `crud.rs:694-699` | The previous round of stamps for the background reconciliation is in memory, and only records in the first round after restart (Issue 9) |
| Book folder | `data/books/<book name>-<8-digit number>/` (Markdown + `meta.json`) | Derived | `lib/book_export/`, refreshed by background reconciliation | Local agent, user | Number remains unchanged when the book name is changed | Anchor `job=<task> item_id page` | — | — |
| Reconciliation stamp | In-memory `LibraryRefresher.content/folders` `lib/library_refresh.rs:33-39` | Derived | Reconciliation loop | Reconciliation loop | Process lifecycle | — | — | **Lost on restart** |
| "Book repository changed" signal | In-process notification `data/library_signal.rs:17-22` | — | Book version or translation changes | Reconciliation loop | — | — | — | Only in the API process; jobsd does not notify, relies on 60-second polling |
| Manually edited translations | **Task directory** `translated/revisions.v1.jsonl` + page files + breakpoints; `pipeline_units` (translate stage) registers | Truth (user-written) | Python `translation-revise`, Rust entry point `jobs/translations/revision.rs` | Rendering, version list "records where changes have been made" `revision.rs:469-487`, stamp `db/documents/change_stamps.rs:39-43` | Follows task | By `item_id` | **Deleted when task or book is deleted**; the database recovery only rolls back `pipeline_units`, not the files (Issue 7) |

### 1.3 Question Records and Local Agent

| Status | Storage | Truth / Derived | Author | Reader | Lifecycle | Reference | Deletion Cascade | Crash/Restart |
|---|---|---|---|---|---|---|---|---|
| A single question | `ask_threads` (anchors split into columns: column, page, block, selected word, original translation snapshot, chapter, page coordinates) | Truth | `db/ask_threads.rs:146-187`; checksum limit `lib/ask_threads.rs:18-150` | List, read once | Create, modify agent/session, change entire question record, delete `db/ask_threads.rs:225-259` | `document_id` foreign key → file; `item_id`, `session_id` **store only ID**; **does not record which task / version is being read** | Deletes when book is deleted; deletes when task is deleted, does not affect version | Safe; **not synchronized** |
| Question record body | `ask_messages` (`position` order) | Truth | `db/ask_threads.rs:126-136` (delete then insert) | Read once | Entire record is overwritten, **no version guard** | Foreign key → question | Cascade | Same transaction, safe |
| Local agent session (PI) | `data/ask-pi/sessions/` (PI's own session file, containing the entire conversation) | Second copy of the conversation record | PI process `prov/acp/pi.rs:250-280` | PI `session/load` (later) | **Never cleaned up** | `ask_threads.session_id` points to it | Deletes when question record or book is deleted (Issue 6) | Persisted, remains after restart |
| Python agent session | In-process `self.sessions` `backend/ask-agent/retainpdf_ask_agent/server.py:157`, `loadSession: false` | — | Agent process | Agent | Discarded when connection ends | The recorded `session_id` is meaningless afterwards | — | **Lost on restart** |
| Local agent installation | `data/acp-agents/{npm,binary}/<id>/<version>/`, `.staging/` | Truth (whether it is installed is determined by the directory) | `prov/acp/install.rs:439-481` | `GET /ai/agents` | Delete the old version when installing a new version | — | — | Temporary directory is cleared next time it is started |
| Installation in progress / reason for failure | In-memory `TRACKER` `prov/acp/install.rs:331-363` | — | Installation task | List `install_status` | Process lifecycle | — | — | **Lost on restart**: the state changes from "not installed" to "installed," and the reason for failure disappears (designed this way) |
| Agent model settings | **Not in the backend**: parameters in the query during each handshake (model, address, protocol, `credential_ref`) `prov/acp/mod.rs:205-237` | Truth on the client side | Client | Bridge | Every connection | `credential_ref` → credential store | — | — |

### 1.4 Glossary

| Status | Storage | Truth / Derived | Author | Reader | Lifecycle | Reference | Deletion Cascade | Crash/Restart |
|---|---|---|---|---|---|---|---|---|
| Glossary | `glossaries` (entire entries in `entries_json`) | Truth | Create `retainpdf-glossaries/src/records.rs:11-34`; modify (can include `expected_updated_at`) `records.rs:39-81` → `db/glossaries.rs:44-75`; delete `db/glossaries.rs:102-109` | Create task to parse | Hard delete, not checked who is using it | Primary key | None | Created in a transaction, safe; writing glossary and task hanging are two separate writes `retainpdf-glossaries/src/api.rs:29-30`; will be synchronized |
| Glossary snapshot in task | `jobs.request_json.translation.{glossary_id, glossary_name, glossary_entries, glossary_inline_entries, *_count}` | Snapshot (created when the task is created and merged with the table) | `submit_job`'s `resolve_task_glossary_request` | Worker; revert and retry, switch to inline entries first, then merge with the current table `jobs/actions/rerun_glossary.rs:19-39` | Follows task | `glossary_id` **stores only ID** | When the table is deleted: the snapshot remains in place and continues to run; the reversion will delete the suggestion | Safe |
| User credentials, settings | ... | ... | ... | ... | ... | ... | ... | ... |



```
- Location: `db/documents/backfill.rs:16, 25-53` (the `cleanup_orphan_documents` function), `db.rs:256-260` (the `init()` function, which is called on every startup by both `rust_api` and `jobsd`).
- It deletes all "documents" that do not have a corresponding `uploads.content_hash`. This includes deleting the document itself, as well as cascading deletions of related entries such as book items, authors, tags, collection members, translated versions, and current selections.  Critically, it also deletes **question records**.  The comment indicates that it only cleans up entries that are not referenced by any collections, but this check is **no longer in place** since the v31 collection table has been removed, meaning there are **no safeguards** preventing the deletion of user data.
- In the synchronization process, documents and uploads are treated as separate entities (`db/sync.rs:86-128`).  Uploads include the PDF file and the process pauses in a waiting state if the file is not available (`data/sync/engine.rs:886-903`).  Documents do not have this dependency and can be added to the library before the upload.  However, if the system is restarted at this point, the document will be deleted.
- Documents that are not part of the `sync_apply_guard` are deleted, and the `sync_dirty_library_items_delete` trigger records this as a local modification.  The system records that the document has been synchronized (`sync_entities.deleted = 0`), and the `export_record` then issues a deletion request (`engine.rs:558-573`).  The clock is updated, and this deletion is propagated to **other devices**.  When a book is deleted on the original device, the upload and any associated tasks become orphaned (`backfill.rs:142-177`). The book is then irrecoverable unless it is re-uploaded.  The backfill process only adds books with an empty `content_hash` for uploads.
- Reproduction Steps: Copy the library package from a temporary directory and run an integration test (not yet committed to the repository).
  Device A creates a book. Device B only synchronizes the book entry (`sync_apply_entity`). Device B then creates a question and a translated version. Device B then calls `init()`.
  The output shows: `book_gone=true ask_threads=0 dirty=[("document", …)] entity_state_deleted=Some(false)`. The deletion section is interpreted as reading code.
- The condition that triggers this issue ("restarting while uploads are waiting for files") is a hypothesis: network interruptions, slow WebDAV connections, or closing the desktop application window could all trigger this. The consequences are severe (user data loss across devices), so this should be addressed as a priority.

### 2. Translated tasks received through synchronization do not belong to any translation version on the local device (reading code).

- Tasks are synchronized, but translated versions and current selections are not synchronized (`db/sync.rs:44-52, 73-80`, noted as "intentional" in 5a). Versions are only created on the **local device when a task is submitted** (`jobs/lifecycle/launcher.rs:199-241`), and synchronization writes are raw SQL queries that do not create versions or perform backfilling.
- Consequences (on Device B, task originates from Device A): The list of available versions does not show Device A's translation. If Device B has selected a version, Device A will never be able to read new translations created on Device A (`lib/versions.rs:188-191`), and `has_newer` will also be false. If Device B only translates a portion of a page, it will use the most recent version from Device B's local library, regardless of any updates made to the entire book on Device A (`versions.rs:23-31`).  The full-text index and book folder follow Device B's selections.
- Similar issue: `link_new_job_to_document` is called outside of any transaction, after the task is persisted in the database.  If the version linking fails, only a log message is generated (`launcher.rs:168-183`).  These tasks are also not associated with any version, and there is no recovery path.

### 3. Question anchors do not record which task or version they belong to (reading code, design flaw).

- `ask_threads` only contains `page`, `item_id`, coordinates, and a snapshot of the text (`db/schema/migrations/v39_ask_threads.sql`), but not `job_id` / `version_id` / generation.
- The meaning of `item_id` depends on which task the reader is opening (page number prefixes have been rewritten during merged reading, see 4.1). The coordinates for `pane=translated` belong to the rendering version.
- After switching versions, re-translating, or re-OCRing, the "question mark" will appear in a different block, and the backend has no information to determine that it has been misaligned. Book folder anchors include `job=`, learning system anchors include the original text and citations, and question anchors are the weakest of the three.  It is recommended to add this column **now, while the cost is still low**.

### 4. Deleting a book does not delete the `data/documents/<book>/` directory (reading code).

- `lib/documents.rs:150-212` only deletes the task directory, download package, and upload directory.  Merged reading directories, cover images, thumbnails, and page previews are located in `documents/<book>/` and are not deleted.
- Merged directories are only cleared after one day if the book is regenerated (`lib/merge/build.rs:334-360`). If the book is deleted, the merged directory will never be cleared. The merged directory contains the entire merged PDF and translations, which can be very large.
- When synchronization receives a deletion request, it will delete this directory (`data/sync/engine.rs:951-958`). The result of deleting a book locally is different from the result of deleting it remotely.

### 5. The book synchronization entity sends the entire `data/documents/<book>/` (including merged reading and page previews) (reading code).

- `data/sync/files.rs:205`: The files for a book are all files recursively under `documents/<book>/`, regardless of whether they are cached or not.
- The book synchronization entity re-sends if any of the columns in the book card, including `active_job_id`, reading status, etc., change (`item_files` trigger). This happens every time a task is submitted.
- As a result, newly generated merged directories (entire PDF + translation JSON), and page previews are included in the synchronization folder, downloaded by other devices, and then deleted from the remote device after one day.
- This results in increased synchronization traffic and synchronization folder size, as well as unnecessary merged directories on other devices. The actual size has not been measured.

### 6. Sessions for pi agents are never cleared, and deleting questions or books leaves the entire text intact (reading code).

- `prov/acp/pi.rs:250-280`: All connections share the `data/ask-pi/sessions/` directory, and pi writes the entire conversation there. The backend only clears the configuration directory for each connection.
- Deleting a question only deletes `ask_threads` and `ask_messages` (`db/ask_threads.rs:253-259`). Deleting a book only cascades deletions of related entries in the library. Users may believe that the deleted conversation is still on disk, and it continues to grow.
- `ask_threads.session_id` points to these files, but there is no code to find files based on this ID.

### 7. User-edited translations are user data, but they are placed in the "re-runnable" task directory (reading code, design problem).

- Revisions are stored in the task directory `translated/revisions.v1.jsonl` and in the page files (`jobs/translations/revision.rs:26`). The database only contains an entry in `pipeline_units`.
- Deleting a task or a book will also delete these revisions. Before deleting, there is no warning that "this task contains N user edits" (`jobs/lifecycle/deletion.rs:161`'s `ensure_no_dependents` only checks for tasks and OCR parent tasks that are still needed). These revisions are not backed up to the database, and when restoring from an old database, the database entries are rolled back, but the files are not. When an entire book is re-translated, the user edits from the old version will not be carried over.
- This contradicts the "runnable" design described in `docs/ops/planning/database-redesign/20261121-书库条目模型.md`: user edits are lost and cannot be re-run.

### 8. `item_files.last_opened_at` has no writing side (reading code, minor).

- The interface, views, and synchronization all read this column, but there is no place in the entire repository that writes to it. It is always null. The reading position (which page was read) is not stored on the backend. Either this column should be removed, or a responsible party should be assigned to write to it.

### 9. The previous stamp used for book library reconciliation is only in memory, and the last modification before restarting may not be included in the full-text index (reading code, speculative).

- `lib/library_refresh.rs:65-84`: After restarting, the first run only records the stamp and does not rebuild the index. The backfill process only looks at "entries without an index" and "successful updates" (`backfill.rs`'s `fts_backfill_targets`).
- If a translation is changed, or a version is switched or hidden, and the process exits within 2 seconds, the index will still show the old version until the book has another change.

### 10. The entire question record does not have concurrent guards (reading code, minor).

- A complete question record is replaced with a `PATCH` request (`db/ask_threads.rs:225-250`), without a condition like `expected_updated_at` (see glossary). If two windows open the same question at the same time, each will continue to ask questions, and the latest written will overwrite the previous few rounds without an error.

### 11. Idempotency keys remain in a "processing" state for 24 hours after a crash (reading code, minor).

- If a processing process crashes, the entry in `idempotency_keys` with the `processing` status remains until it expires (24 hours) (`backend/api/src/app/idempotency.rs:48`), and it is not cleared on startup. The client will receive a 409 error for the `idempotency_key_in_flight` when retrying with the same key. A new key will allow the request to proceed; however, the task may have already been created, so this is not entirely a bad thing. However, the "processing" status should be changed to a state that can be determined (e.g., by checking if a corresponding task already exists) at startup.

---

## 6. Places where the single-user mode status is still in effect.

| Running | Impact |
|---|---|
| `jobs_inherit_owner`, `library_items_inherit_owner` triggers | Inserts an additional update for each insertion; single-user mode always writes `local` |
| `jobs_page_charge_*` triggers | Each task status update performs an empty query on `job_page_charges` |
| Setting collections, glossaries, and tags followed by a separate `set_resource_owner` (`lib/api.rs:138`, `glossaries/src/api.rs:30`) | An additional write and `sync_dirty` |
| `idempotency_keys` by `owner_user_id` | Works normally in single-user mode because it is always `local` |
| AI-specific keys `Principal::agent` (`AuthVia::AgentKey`) | Used in single-user mode, narrowed down by `by(agent)` in the interface registration table (`backend/api/src/auth.rs:191-202`) |
| `scoped_content_hash` | Only effective for browser sessions; if using a multi-user library, the book number is a hash with the user account, and switching back to single-user mode will result in a different book when uploading the same PDF (speculative, edge case) |
| Ownership check middleware, platform settings, page count ledger, account table | Not active in single-user mode (`auth.rs:203-206`, `app/jobs.rs:176`), lazy loaded |

---

## 7. Data that is only in memory and lost on restart.

| Status | Location | What happens when lost |
|---|---|---|
| Local agent installation progress/reason for failure | `prov/acp/install.rs:331-363` | The list changes from "installation failed: reason" to "not installed"; the temporary directory is cleared on the next installation |
| Sessions with self-hosted Python agent | `ask-agent/.../server.py:157` | The recorded `session_id` becomes invalid (currently does not support `session/load`) |
| ACP bridge connection and subprocesses | `prov/acp/bridge.rs` | Connection is lost; the pi's configuration directory is scanned after 2 days |
| Previous stamp for book library reconciliation | `lib/library_refresh.rs:33-39` | See issue 9 |
| "Book library changed" notification | `data/library_signal.rs` | Only wakes up the process; if lost, it waits for 60 seconds |
| Model executor connection pool, rate limiting, 429 wait | `prov/model_executor/mod.rs:44-51` | Requests in progress are marked as "result unknown", and the task side handles this (within the scope of the previous review) |
| Synchronization and backup service running status, last recovery result | `retainpdf-platform/src/sync/mod.rs:59-63`, `backup/mod.rs:104-108` | Harmless |
| Credentials library process-internal lock | `prov/credentials/service.rs:25` | Harmless; cross-process relies on unix `flock` |

---

## 8. Design suggestions

### 8.1 Ideal model for user data

**Three layers, with explicitly defined deletion rules for each:**

| Layer | What it is | Who can delete |
|---|---|---|
| User Data | Entries, books, tags, collections, notes, annotations, questions, **translated versions and selections**, **user edits**, glossaries | Only user actions; go to recycle bin first (`deleted_at`), then permanently delete after clearing the recycle bin |
| Derived Cache | Full-text index, merged reading directory, book folder, cover image, page previews | Can be deleted and rebuilt at any time; record ownership (which book it belongs to); delete the book and clear all related entries |
| Program Products | Tasks, artifacts, events, breakpoints | Limited lifespan; user can delete a task; should not contain user-written data |

Specifically:

1.  **Never hard-delete user data during startup, reconciliation, or synchronization.**  "Book without original file" is a state (`file_missing`), not a reason for deletion. If deletion is necessary, it should go to the recycle bin, and it should not be treated as a local modification to be sent during synchronization.
2.  **Each book should have a single, authoritative record.** The `item_files.file_id` is the unique identifier.  Add foreign keys for `uploads` (linking to `item_files` via `file_id` or a subtable), `jobs.document_id` (with `ON DELETE SET NULL` or `RESTRICT` to ensure deletion of the book happens through a unified process), `active_job_id`, `base_version_id`, and `source_job_id` (all with `SET NULL`).  References in JSON payloads across domains (glossaries, credentials) should be explicitly called "snapshots" and should not be used for direct linking.
3.  **A unified anchor structure for questions, annotations, and notes:** `{file_id, pane, doc_page, quote{exact, prefix, suffix}, rect?, hint{job_id, item_id, version_id, generation}}`.  Prioritize using the document page number + citation (for the original text), and use `hint` only for acceleration; if the citation doesn't match, it should detect and alert the user that "the original text has changed." This is consistent with the design of the learning system and 5d annotations.
4.  **User edits should be stored in the database:** Create a `translation_edits` table (version, `item_id`, original text fingerprint, translation, source user/agent, timestamp).  Display these edits as an overlay on the task artifact during reading. This prevents loss of edits during task deletion, re-translation, or database restoration, and it aligns with the "explicit block state" concept introduced in the previous review: user edits are the source of the `state=translated(owner=user)` block.
5.  **Translated versions should either be synchronized or automatically associated with tasks during synchronization.**  Versions carry information about "which version is being read" and "where user edits are located," making them more like user data than tasks.  The preference is to synchronize versions (even without selections), or at least to create a version when a task is written during synchronization, following the same rules as `link_translation_version`.
6.  The decision to not include question records in the main table is acceptable, but it should be supplemented with: the task and version being referenced (using the `hint` from section 3), concurrent guards (`expected_updated_at`), and a mechanism to delete the agent's session file when a question is deleted. When synchronizing, a specific synchronization type should be provided.
7.  **Deleting a book should have a single exit point:** This process should handle: the library (in a transaction), the `documents/<book>/` directory, task directories, upload directories, and pi sessions (based on `session_id`). Deletions received during synchronization should also go through the same exit point.
8.  **Synchronization should only send the truth:** The book synchronization process should exclude cached directories such as `merged/` and `pages/`. Credentials should explicitly state that they are not synchronized or backed up, and should provide a readable error message for task retries (e.g., "This device does not have this key").

### 8.2 How to integrate with the `database-redesign` plan

- Many of the issues identified here are remnants from the pre-5a era, when books were represented as content hashes and uploads/tasks were linked via strings.
- The "recycle bin only has tables" aspect of 5b aligns with suggestion 1 in 8.1: prioritize filtering out `deleted_at` in read paths and changing the deletion logic to use the recycle bin first.
- The 5c (notes), 5d (annotations) should define the unified anchor structure (section 3) before implementation.
- The decision in 5b about whether to synchronize translated versions (section 2) needs to be revisited based on the specific consequences outlined in the issue description.
- The overall design principle of "complete foreign keys" is still missing for `uploads`, `jobs.document_id`, `active_job_id`, etc. Adding these foreign keys will require rebuilding the table (SQLite), and can be combined with step 5c.

### 8.3 Migration steps and priority

| Step | Description | Effort | Reason for priority |
|---|---|---|---|
| 0 | **Stop hard-deleting books during startup:** Change `cleanup_orphan_documents` to only log (or only delete entries that have never been synchronized and have no user data), and move the reproduction test to the repository. | Very low | This immediately prevents potential data loss across devices, providing the highest return on investment. |
| 1 | Unified book deletion exit: add deletion of `documents/<book>/`, exclude cached directories in book synchronization, delete pi sessions when deleting questions, and clear the "processing" idempotency state on startup. | Low | These are all part of a single function, preventing disk and privacy leaks. |
| 2 | Add anchor `hint` (job_id, version_id) to `ask_threads`, along with the original text and citation, and add `expected_updated_at` (only increment, to be used with the frontend). | Low, migrate to v40 | This should be added before the frontend integrates question recording, as it is a low-cost addition. |
| 3 | Associate tasks received through synchronization with a version (or decide whether to synchronize versions). | Medium | This addresses an issue that only affects users on multi-device setups, but is critical as it results in "new translations not being readable." |
| 4 | Recycle bin read path + complete foreign keys (uploads.file_id, jobs.document_id, active_job_id, etc.) + change all deletion logic to use the recycle bin. | Medium, requires table rebuild | This should be done before 5c, as part of the overall database reorganization. |
| 5 | Store user edits in the database (overlay layer), and integrate with the "explicit block state" concept from the previous review. | High | This depends on the design of the block state feature. |

It is recommended to start with steps 0 and 1, which are independent and have minimal impact. Step 2 should be completed before the question recording frontend integration. Steps 3-5 should be executed in sync with the database rebuild.
```