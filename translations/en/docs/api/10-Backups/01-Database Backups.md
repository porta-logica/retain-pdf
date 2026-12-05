> English translation of [docs/api/10-备份/01-数据库备份.md](../../../../../docs/api/10-备份/01-数据库备份.md). The Chinese original is authoritative.

# Database Backup

This section describes how to back up and restore the book library database (including the catalog, reading status, collections, tags, glossary, task records, etc.). Backups are stored in the `<data directory>/backups/db/` directory, with each backup being a compressed file. The original text, translated text, and generated PDF files are not included in the backups, and restoring will not modify them. The four API endpoints related to backups adhere to the [`platform-settings.v1`](../../../../../contracts/platform-settings.v1.schema.json) contract (updated 2026-11-24). The functions `getBackupStatus`, `createBackup`, `deleteBackup`, and `restoreBackup` are used.

- **Automatic Backups:** The background process checks for backups every hour. If the latest automatic backup is older than `RUST_API_BACKUP_INTERVAL_HOURS` (default: 24 hours, set to 0 to disable), a new backup is created.
- **Pre-Upgrade Backups:** A backup is automatically created before a database structure upgrade (when the application is launched for the first time with a new version). If the backup fails (due to insufficient space in the backup directory or insufficient disk space), the default behavior is to proceed with the upgrade and log an error. If `RUST_API_DB_REQUIRE_UPGRADE_BACKUP=1` is set (starting 2026-10-24), the upgrade and application launch will be blocked until sufficient space is available or permissions are corrected.
- **Retention Policy:** The following retention policy is applied:
    - The 7 most recent automatic backups are retained.
    - For each of the previous 4 weeks, the most recent automatic backup is retained.
    - The 10 most recent manual backups are retained.
    - The 3 most recent backups created before a restore and before an upgrade are retained.
    - Any backups exceeding these limits are automatically deleted.

Backups are performed as consistent snapshots (using SQLite `VACUUM INTO`) and do not require the service to be stopped.

### Backups are Not Full Backups

Only the database file is included in the backup. The following files and directories, located in the data directory, are **not** included in the backup and are not modified during a restore:

| Not Included in Backup | Description |
|---|---|
| `uploads/` | Original PDF files uploaded by users. |
| `jobs/` | Directories for each task, containing OCR results, translated text, generated PDF files, and derived Word and comparison PDF files. |
| `documents/` | Book covers, page previews, and merged reading results.  The `ai/` workspace (previously used for RetainPDF's AI functionality) is no longer located here. |
| `secrets/credentials.json` | Credentials file: stores models and API keys for OCR services. |
| `assets/`, `agent-calculations/`, `operations/`, etc. | Other files stored in the data directory (the latter two directories were previously used for AI calculations and AI-modified documents and are no longer used). |

Therefore, restoring only reverts the database file. This means:

- Books and tasks that were deleted after the backup were created will be restored to the database, but the corresponding files will be missing, resulting in "file not found" errors when accessed.
- Books and tasks that were added after the backup was created will not be restored, even if they exist in the database. The database periodically cleans up records, and these files will not be automatically deleted; they must be manually removed.
- Task records contain references to credentials (`credential_ref`). The credentials file is not restored, so credentials that were deleted after the backup was created will not be available for restored tasks and will need to be re-entered.

To create a complete backup that includes all files, shut down the application (or stop the service) before copying the entire data directory.

- **WebDAV Passwords are Not Included in Backups** (starting 2026-10-22): Before creating a backup, this entry is removed from the snapshot and then compressed. Because the restore process preserves the synchronization settings from before the restore (see "When synchronization is enabled" below), the restored application should automatically reconnect to the WebDAV server. Copying the backup directory and sharing it with others will not expose the NAS password. Backups created before 2026-10-22 may still contain this information, so delete older backups if this is a concern.
- Backup files are only readable and writable by the local user (permissions `0600`, starting 2026-10-22).

## `GET /api/v1/backups`

```json
{
  "dir": "/…/data/backups/db",
  "auto_interval_hours": 24,
  "last_auto_at": "2026-10-09T03:00:00.000Z",
  "running": false,
  "restore_blockers": [],
  "last_restore": null,
  "items": [
    {"id": "auto-20261009T030000000Z-v19", "kind": "auto", "created_at": "2026-10-09T03:00:00.000Z",
     "schema_version": 19, "bytes": 9650000}
  ]
}
```

- `items`: Listed in order from newest to oldest. `kind`: Indicates the type of backup (`auto`, `manual`, `before-restore`, `before-upgrade`). `bytes`: The size of the compressed backup file.
- `restore_blockers`: Indicates what must be completed before a restore can be initiated. An empty array indicates that a restore is possible. Currently, the only blocker is the presence of tasks in a queued or running state ("N tasks are queued or running"). Previously, this also included "AI is modifying documents" and "AI has unfinished calculations," but these features and the associated directories were removed (database version 31) on 2026-11-20.
- `running`: Indicates whether a backup or restore operation is currently in progress (including post-restore reconciliation).
- `last_restore` (added 2026-10-22): Records the most recent restore operation (successful or unsuccessful). If no restore has been performed, the value is `null`. This information is stored in memory and will be `null` after a service restart. If a restore request is interrupted (e.g., by closing the settings page or a CLI timeout), the restore process will continue in the background, and the status can be checked by refreshing the page.

  ```json
  {"backup_id": "auto-20261009T030000000Z-v19", "ok": true,
   "safety_backup": "before-restore-20261009T101500123Z-v19", "reason": null, "error": null,
   "started_at": "2026-10-09T10:15:00.100Z", "finished_at": "2026-10-09T10:15:02.400Z"}
  ```

  `safety_backup`: The "before-restore" backup created before the main restore. If this value is `null`, it means the backup did not reach that stage. `reason`: Explains the reason for a rejection (similar to the `error.details.reason` in a `409` response, but with `not_found` if this backup is not available), or `null` if the restore was successful or an internal error occurred. `error`: Provides a human-readable explanation of any errors.

## `POST /api/v1/backups`

Initiates a new backup. After the backup is completed, the response will include the information for the newly created backup (an entry in the `items` array). If the request is interrupted, the backup process will continue in the background. `running` will revert to `false` after the backup is complete (before 2026-10-22, it would remain `true` until the next automatic backup).

## `POST /api/v1/backups/{id}/restore`

Replaces the current book library database with the specified backup. The response will be:

```json
{"restored": "auto-20261009T030000000Z-v19",
 "safety_backup": "before-restore-20261009T101500123Z-v19",
 "status": { "…": "same as GET" }}
```

- **Process:** The restore process involves the following steps: checking for running tasks, waiting for any ongoing synchronization processes to complete and pausing them, verifying the integrity and version of the backup, creating a `before-restore` backup, applying any necessary database structure upgrades and resetting synchronization counters, clearing process IDs, checking again for running tasks, performing the database replacement, and reconciling the tasks after the restore. If any step fails (including a `500` error), the original database remains unchanged.
- **Before-Restore Backup:** A `before-restore` backup is automatically created before the main restore. This allows for reverting to the previous state if the restore process fails. Backups that are damaged or from newer versions of the application are not used to create a `before-restore` backup (starting 2026-10-22; previously, a `before-restore` backup was created for every failed restore, potentially overwriting the most recent and usable `before-restore` backup). If a running task is detected during the verification stage before creating the `before-restore` backup, the `before-restore` backup is deleted.
- **Background Operation:** The entire restore process is performed in the background (starting 2026-10-22). If the request is interrupted, the restore process will continue. Synchronization and other backup/restore operations will be delayed until the restore process is complete. The `last_restore` field in the `GET` response will indicate the status of the restore operation. If the synchronization settings (using `PUT /sync`) are changed during the restore process, the changes will not be applied until the restore is complete.
- **No Restart Required:** The database can be restored while the service is running, and other processes will immediately reflect the changes. The user interface should be fully refreshed after the restore. Backups from older versions of the application will automatically trigger a database structure upgrade upon restoration.
- **Tasks in Queue or Running** (starting 2026-10-19): Tasks that were in a queued or running state before the restore will resume in the same state after the restore. However, no processes will be running these tasks. The process IDs of the worker processes associated with these tasks are cleared (these processes are no longer running and their process IDs may have been reused by other processes), and the tasks are reconciled according to the same rules as when the service is restarted. This includes resuming tasks with resumable checkpoints and marking tasks without checkpoints as `failed` (with `failure_code=worker_process_missing`). Book metadata and full-text indexes are updated as usual. If a task is running in the API process (by default), it will complete before the restore interface returns. If a task is running in a separate task service (jobsd), the jobsd service will handle the resumption of these tasks (checks every 30 seconds, and queued tasks will be restarted approximately 2 minutes later). Newly created task directories and files will not be deleted.
- **`409`:** The request is rejected without any changes. The `error.details.reason` field provides an explanation (available starting 2026-10-22):

  | `reason` | Condition |
  |---|---|
  | `restore_blocked` | Tasks are in a queued or running state (the `message` field provides details about what is being waited for). The system checks for this condition at the beginning of the restore process and again before the database is replaced. The restore will proceed after these tasks are completed. Before 2026-11-20, this also included "AI is modifying documents" and "AI has unfinished calculations." |
  | `backup_damaged` | The backup file is corrupted (cannot be unpacked or integrity checks fail). This was a `400` error before 2026-10-22. |
  | `backup_newer` | The backup is from a newer version of the application. An upgrade is required before restoring. This was a `400` error before 2026-10-22. |

- `404`: The specified backup does not exist.
- **Concurrent Operations:** Only one backup or restore operation can be performed at a time. If a restore request is submitted while another operation is in progress, the new request will be queued.
- **In-Progress Restores** (starting 2026-10-28): During the period between checking the backup and replacing the database, attempting to create, build, or run tasks will result in a `409 restore_in_progress` error, and no changes will be made. Any tasks created during this short period will be discarded when the database is replaced, and any file uploads will also be lost. The synchronization settings, book metadata, collections, and tags can be modified during this period, but these changes will be lost during the restore.
- **When Synchronization is Enabled:** After a restore, the computer will be assigned a new device ID. This prevents the restored data from being treated as new changes and being sent to other devices (preventing overwriting data on other devices). The next synchronization cycle will start from the beginning of the synchronization folder, so any changes that were not yet synchronized (including changes made on this computer) will be re-downloaded. Changes that were not yet synchronized before the restore will be lost.

## `DELETE /api/v1/backups/{id}`

Deletes a backup. The response will include the latest status (same as `GET`). `404`: The specified backup does not exist.