> English translation of [docs/ops/reports/local-auth-migration.md](../../../../../docs/ops/reports/local-auth-migration.md). The Chinese original is authoritative.

# Local Authentication Configuration Migration (2026-09-06)

The default development configuration is now located at `backend/api/auth.local.json`. The automatic fallback to the old `services/api/auth.local.json` has been removed. The rules regarding `RUST_API_ROOT`, the desktop user directory, and the precedence of configuration files over environment variables remain unchanged. No changes have been made to keys, concurrency settings, ports, or data paths.

## Migration and Verification

- The new configuration is identical to the old file byte-for-byte, with the same owner and permissions set to `600`.
- The fallback code was initially retained for verification during the first reboot. Subsequently, the old configuration was backed up, the fallback code was removed, and the system was rebooted a second time.
- Both API and AI health checks were successful after the two reboots. Valid keys allowed access to read-only task interfaces, while invalid and missing keys were rejected. Finally, `/ready` indicated that the db, ai_service, and jobsd were all healthy.
- 18 related Rust tests passed, covering aspects such as file priority for isolated processes, fallback mechanisms for missing/empty keys, error reporting for corrupted files, and reporting when no valid key is available. There is also an ignored test that is only called by these subprocesses.
- 14 tests of the development startup tool passed, and the Rust workspace binary build was successful.

No new translation tasks were executed, nor were any paid models called, CI triggered, or remote pushes performed. The entire Rust workspace tests were not re-run during this process.

## Preservation and Rollback

The old configuration and the API binaries from before the migration are preserved in a local, restricted-access backup and have not been committed to Git. The old empty `services/api` directory has been removed; however, the old `services/data` and `.env` directories have not been cleaned up, so the entire `services` directory cannot be considered deletable. Existing data locations remain unchanged.

If a rollback is necessary, first stop the development services, restore the backup configuration and old binaries, then start the services using the original run mode and ports, and verify the authentication. Do not overwrite subsequent updates to the configuration, and do not commit real configurations or backups.