> English translation of [docs/ops/planning/backend-review/20261024-老表补列收拢和升级前备份可强制.md](../../../../../../docs/ops/planning/backend-review/20261024-老表补列收拢和升级前备份可强制.md). The Chinese original is authoritative.

# Legacy Column Handling, Mandatory Pre-Upgrade Backup

M6: The remaining two items (the previous one is described in [Migrating Old Data Correction at Startup](20261024-Migrate%20Startup%20Fixups%20for%20Legacy%20Data.md)).  Review the original text in [Server-Side Engineering Review](20261024-Backend%20Engineering%20Review.md) M6.

## Legacy Columns

The four legacy tables (`jobs`, `events`, `glossaries`, `uploads`) originally had columns added in two separate places: `apply_schema` added some columns before the migration process, and `Db::init` added some more columns, along with `runtime_json`, `failure_json`, four columns in the glossary table, and `uploads.content_hash`. Each column is checked using "`PRAGMA table_info`"; if it doesn't exist, an `ALTER` statement is used to add it. This is done outside of any transaction and without acquiring a write lock.

Problems:

- If `rust_api` and `jobsd` both try to upgrade the same legacy table simultaneously, both will detect the missing columns and attempt to `ALTER` the table. The latter attempt will result in a "duplicate column" error, preventing the service from starting.
- In testing, four processes (threads) simultaneously upgrading the same legacy table result in one of them failing to start in approximately 10% of attempts (measured empirically).
- Columns added only in `init` are not available to processes that only `connect` to the database (e.g., some command-line subcommands).

Current Implementation:

- All legacy columns are now consolidated into a single table `schema/mod.rs` under the `LEGACY_COLUMNS` constant (only new columns can be added). The `ensure_legacy_columns` function adds these columns in `apply_schema`, before the migration process, and `init` no longer adds them.
- Initially, the system checks without locking, and if all columns are present, it proceeds. If any columns are missing, it acquires an IMMEDIATE write lock, re-checks, and then adds the missing columns, similar to how the ID migration works.

Why not include this in the ID migration (review suggestion):  Early migrations (v01 and earlier) require some of these columns (e.g., `jobs.document_id`).  Since the ID migration runs from the current database version forward, older databases must already have these columns before running the v01 migration.  New columns are still added through the ID migration process.

## Mandatory Pre-Upgrade Backup

If the pre-upgrade backup cannot be created, the system defaults to logging an `error` and proceeding with the upgrade (the backup directory is not writable, and the program should not fail).  A new configuration `RUST_API_DB_REQUIRE_UPGRADE_BACKUP` (`DbConfig.require_upgrade_backup`, default: off) has been added. When enabled, if the backup cannot be created, an error is raised, the upgrade is halted, and the `Db` connection fails, preventing the service from starting. The error message clearly indicates that this configuration is the cause.  An incorrect value for this configuration will prevent the service from starting, similar to M12.

## Not Yet Implemented

- Migration without downtime or checksum verification:  Currently, the pre-upgrade backup provides a fallback. This can now be made mandatory.
- Storing state as JSON strings and using CAS comparisons (last item in the M6 review):  This would require modifications to all SQL statements that read or write state, which is a separate issue.

## Testing

- `retainpdf-db`:  This test uses a legacy database (all four tables are missing the columns added later) and verifies that after `init`, all columns are present, the migration runs to the latest version, and a subsequent start does not require adding any columns.  (The expected column names are hardcoded in the test, not directly copied from `LEGACY_COLUMNS`.  If a column is missing, the test fails - removing `runtime_json` causes the test to fail).  It also verifies that four processes can simultaneously upgrade the same legacy table, with a success rate of approximately 90% (when the write lock is removed, it fails approximately 30% of the time).  The test verifies that if the pre-upgrade backup cannot be created, the system defaults to allowing the upgrade (logging an error), but if a backup is required and it fails, the system reports an error that includes the configuration name, and if the backup is successful, the system proceeds with the upgrade and actually creates the backup.