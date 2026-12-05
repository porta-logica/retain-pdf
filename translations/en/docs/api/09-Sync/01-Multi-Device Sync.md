> English translation of [docs/api/09-同步/01-多设备同步.md](../../../../../docs/api/09-同步/01-多设备同步.md). The Chinese original is authoritative.

# Multi-Device Synchronization

Several computers can share a library through a "sync folder" without requiring any server-side component. The sync folder can be:

- **Cloud storage folder:** A local directory synchronized by a cloud storage client like iCloud, KooCloud, or Dropbox.
- **WebDAV:**  NAS devices (Synology/QNAP), Nextcloud, KooCloud, etc.

The format and merging rules are defined in `backend/packages/retainpdf-data/src/sync.rs` and `sync/store.rs`.

The request and response contracts for the four API endpoints are defined in `platform-settings.v1` (`../../../contracts/platform-settings.v1.schema.json`) (2026-11-24). This contract defines the functions `getSyncStatus`, `updateSyncSettings`, `runSyncNow`, and `testSyncTarget`.

The settings are stored in the backend database (following the data directory structure) and are the same for desktop, web, and Docker versions. Once enabled, the backend synchronizes the data approximately every `RUST_API_SYNC_INTERVAL_SECS` (default 60) seconds. Synchronization is also triggered by configuration changes or a manual "sync now" request.

## What is synchronized?

- **Synchronized data includes:** Uploaded original documents, book metadata (title, reading status, title suggestions, tags, etc.), collections and collection members, tags, saved items and screenshots, completed tasks (success, failure, or canceled, including OCR results, translations, and manual edits, along with the final PDF, events, and progress), glossaries, AI conversations (including all messages and branches), AI-generated calculations and graphs, AI-edited document operations and outputs, and document versions (all versions are synchronized, even those pending user acceptance, which can be adopted on another device).
- **Data not synchronized includes:** Tasks that are still in the queue or running, AI calculations that are not yet complete, AI-edited documents that have not yet been finalized (synchronized after completion), intermediate rendering files and Word downloads (re-generated on each device as needed), ongoing AI conversations (continued on the local device), credentials and API keys, and user interface preferences.
- New data types introduced in newer versions will initially be placed in a "pending" area for devices running older versions. These updates will be automatically applied after the device is upgraded, ensuring no data loss.
- The file paths of the received data (uploaded original documents, task output lists, product registration, AI-generated outputs, and document versions) must reside within the local data directory. Absolute paths or paths containing ".." will be rejected and logged as a warning (starting 2026-10-24). Normal synchronization data is converted to relative paths within the data directory before transmission to avoid issues. This measure prevents shared WebDAV accounts from being used to write records that point to arbitrary files on a local machine.

## `GET /api/v1/sync`

Returns the synchronization status:

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "enabled": true,
    "transport": "folder",
    "webdav_url": null,
    "webdav_username": null,
    "webdav_has_password": false,
    "folder": "/Users/me/Library/Mobile Documents/com~apple~CloudDocs",
    "sync_root": "/Users/me/Library/Mobile Documents/com~apple~CloudDocs/RetainPDF-Sync",
    "device_id": "6ce4ea829f53da8e",
    "device_name": "书房的 Mac",
    "running": false,
    "interval_seconds": 60,
    "last_run": {
      "started_at": "2026-10-09T08:00:00Z",
      "finished_at": "2026-10-09T08:00:03Z",
      "ok": true,
      "error": null,
      "exported": 2,
      "applied": 5,
      "deleted": 0,
      "files_uploaded": 1,
      "files_downloaded": 9,
      "rejected": 0,
      "folder_changed": false,
      "device_renewed": false
    },
    "pending_total": 0,
    "pending": [],
    "peers": [{ "device_id": "fedcba9876543210", "name": "办公室的 Mac", "segments_read": 12 }]
  }
}
```

- `transport`:  `folder` (cloud storage folder) or `webdav`.
- `folder`: The folder selected by the user; `sync_root`: The actual read/write location. For cloud storage folders, if the selected folder already contains synchronization data (`format.json`), it will be used directly. Otherwise, a `RetainPDF-Sync` directory will be created within the selected folder. For WebDAV, this is the `webdav_url`.
- `webdav_has_password`: This field only indicates whether a WebDAV password has been saved; it is not read.
- `peers`:  Records of other devices observed during the last synchronization (the status is checked without accessing the synchronization folder).
- `pending`:  Items that are waiting for files to be downloaded from the cloud storage or for related books and tasks to be synchronized (up to 20 items are displayed). These items will be automatically updated.
- `last_run.folder_changed`:  Indicates that the synchronization folder has been changed, and the entire local library has been re-synchronized.
- `last_run.device_renewed`: Indicates that the data directory was copied from another computer, and this device has been added with a new device ID.
- `last_maintenance`: The date of the last synchronization folder cleanup (see "Cleanup" below).  If no cleanup has occurred, this field is `null`: `{"at", "segments_compacted", "packs_retired", "packs_deleted", "bytes_freed", "bytes_repacked", "error"}`. `bytes_freed` represents the space saved by deleting unused packages, and `bytes_repacked` represents the size of the repackaged data for retained content.

## `PUT /api/v1/sync`

Updates the settings. Unspecified fields remain unchanged, and the updated status is returned:

```json
{ "enabled": true, "transport": "folder", "folder": "/absolute/path", "device_name": "书房的 Mac" }
```

```json
{
  "transport": "webdav",
  "webdav_url": "http://100.122.161.7:5005/webdav/retainpdf",
  "webdav_username": "sync-user",
  "webdav_password": "……"
}
```

`webdav_url` specifies the synchronization folder itself (which will be automatically created if it does not exist; the parent directory must exist).  `webdav_password` is saved if provided (an empty string clears the password) but is not otherwise modified; the password is stored only in the local database and is not included in synchronization data or database backups (starting 2026-10-22, see [Database Backup](../10-Backups/01-Database%20Backups.md)). This field is never returned in any API response.

All validations are performed before writing, and the operation is completed within a single transaction. If validation fails (`400`), no changes are made (starting 2026-10-22; previously, the synchronization method and address were updated first, and then the availability of the target was checked. If validation failed, only the first part of the process was completed). When enabling synchronization, the values in the request are merged with the saved values.  Invalid fields in the request body (e.g., a misspelling of `webdav_pasword`) will result in a `400` error, with the field name included in the `message` (starting 2026-10-22; previously, invalid fields were silently ignored and a `200` response was returned).  Changes made to the settings during a database recovery period will not take effect until the recovery is complete.

`400` errors occur in the following situations: The request body contains unrecognized fields; synchronization location has not been configured when enabling synchronization; `transport` is not `folder` or `webdav`; the folder path is not an absolute path, does not exist, is not a folder, cannot be written to, or is located within the RetainPDF data directory; the WebDAV address is not HTTP(S), is missing a hostname, or includes the username and password in the address; or the device name exceeds 64 characters.  An empty string can be used to clear a field.

## `POST /api/v1/sync/test`

Performs a test read, write, and delete operation using the settings provided in the request (missing fields use the saved values, such as using the saved password if the password field is left blank).  This test does not save the settings or modify the synchronization data. If the connection fails, this is not considered an API error; the result is indicated in the `ok` / `error` field.

```json
{ "code": 0, "message": "ok", "data": { "ok": true, "location": "http://100.122.161.7:5005/webdav/retainpdf", "latency_ms": 2658, "error": null } }
```

- The request body is the same as for `PUT`, and invalid fields result in a `400` error.
- A separate client is used for WebDAV (starting 2026-10-22): Each request (including the connection) is waited for up to 10 seconds; if no response is received, it is not retried. A test typically involves 3 requests (write, read, delete; if the synchronization folder does not exist, it is created first, adding 2 more requests). If the total time exceeds 60 seconds, the response will be `ok: false` (with `error` indicating "test connection timeout").  Previously, the official synchronization client was used (with a maximum request time of 30 minutes, 3 retries, and 5 requests per attempt). Incorrectly configured addresses could take a minute to connect, and even if connected, it could take hours to become unavailable. The official synchronization client remains unchanged.

## `POST /api/v1/sync/run`

Initiates an immediate synchronization.  The response returns the status after the synchronization is complete (if a synchronization is already running, it will complete before starting a new one). If the synchronization is not running, a `409` error is returned with `error.details.reason` (starting 2026-10-22): `sync_disabled` (synchronization is disabled), `sync_not_configured` (synchronization is enabled, but the synchronization location has been cleared. The `message` indicates "Synchronization is enabled, but the synchronization location has not been configured" - previously, this message was "Synchronization is not enabled").

If the request is interrupted, the current synchronization round will still complete, and the result is recorded in `last_run`.  Before the completion of the current synchronization, any other "sync now" requests, background scheduled synchronizations, and database recovery operations will be paused (starting 2026-10-22; previously, the lock was released if the request was interrupted, making it impossible to ensure that "only one synchronization round is running at a time").

## Cleanup

Each device only appends its own modification records and packages to the synchronization folder. Without cleanup, the folder will grow indefinitely, and new devices will have to read the entire history. Each device checks for cleanup once per synchronization round (up to once per day) to clean up its own directory:

- **Modification records:** When the number of modification records exceeds 64, the oldest records are removed, leaving only the last record for each item. Devices that are lagging behind and new devices will start reading from the new records (within a maximum of 10 minutes).
- **Packages:** Packages that are no longer used (deleted books, old PDFs that have been re-rendered, etc.) are marked as inactive and deleted 7 days later.  Frequently used packages are repackaged into smaller packages and the old packages are marked as inactive. During the inactive period, other devices will not write to the inactive packages; if the content is needed, it must be re-uploaded.
- Before the first cleanup, the `format.json` file is upgraded to version 3. Older versions of the program will display a prompt to upgrade before attempting to read the data.
- **Format 4** (2026-11-21, database v32): The `status` and `runtime` fields of task rows are converted to plain text columns.
- Devices running older versions of the program will not be able to read the data, so new programs automatically upgrade the `format.json` file to version 4 upon connection. Devices running older versions must also be upgraded (which will display a prompt to upgrade). The old packages are read as before: legacy task rows are rewritten according to the new columns (using `upgrade_legacy_row` in `retainpdf-db`).
- **Format 5** (2026-11-21, database v33): The runtime information of tasks is split into a separate table called `job_stage_history` (which is synchronized along with the task). The `runtime_json` field is removed from the `jobs` table, and the current stage, last error, and retry time are moved to new columns. Devices running older versions must also be upgraded; legacy entities with `runtime_json` are converted to the new structure (using `upgrade_legacy_entity`).
- **Format 6** (2026-11-21, database v36): Books are converted from a single row + metadata to a "item + detail table" structure. A book's synchronization data is transformed from a single row in the `documents` table + book name and status + title suggestions, to an `library_items` item record, an `item_references` book record, an `item_creators` author record, an `item_files` file record, and an `item_title_suggestions` title suggestion record. The book ID remains the same (the automatically generated book ID). Devices running older versions must also be upgraded. Legacy book structures are rewritten into the new structure, and the timestamps for the fields are also updated (using `upgrade_legacy_sync_record`). The last synchronized data for the book is rewritten during the library opening process. Note that the granularity of merging has changed: book name, year, and DOI are in the `item_references` table, and changes to different fields on different devices are calculated as a full table change (previously, it was calculated on a per-column basis). Book name and reading status (in `item_files`) are updated as before. The chosen version of the translation for a book (`item_files.chosen_version_id`) remains only on the local device and is not synchronized. When changes are written to other devices, file rows are overwritten by the primary key, and the translation versions attached to the files on the local device are not affected.
- **Format 7** (2026-11-21, database v37): A new entity type `tag` (one tag per entity) is introduced. The synchronization data for books includes item tags (`item_tags`), item relations (`item_relations`), and collection members are changed from `collection_documents` (members are book files) to `collection_items` (members are items). The entity type remains the same, and the key remains the same. Devices running older versions must also be upgraded. Legacy collection members are rewritten according to the new table names and column names, and the field timestamps are also updated. The last synchronized data for collection members is rewritten during the library opening process. Tags applied to a book will be written after the book itself (similar to other "waiting for related data"). The tag ID is calculated from the name, and tags with the same name created on different devices are considered the same.
- If the NAS (e.g., Synology) has recycle bin enabled, deleted packages will first be moved to the `#recycle` directory, and the space will be freed only after the recycle bin is cleared (the recycle bin can be configured to automatically clear periodically in the shared folder settings).

## Speed

Each request in WebDAV involves a round trip. Files are packaged in segments (approximately 32MB per package). The initial synchronization of a book requires only a few requests, while a synchronization round with no changes requires only a few requests. The transfer speed is primarily limited by network bandwidth. When accessing the NAS via Tailscale without a direct connection, the traffic is relayed, which significantly reduces bandwidth. A direct connection is much faster.