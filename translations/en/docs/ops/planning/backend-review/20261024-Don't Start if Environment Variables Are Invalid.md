> English translation of [docs/ops/planning/backend-review/20261024-环境变量填错就不启动.md](../../../../../../docs/ops/planning/backend-review/20261024-环境变量填错就不启动.md). The Chinese original is authoritative.

# Fails to Start If Environment Variables Are Incorrect

> 2026-10-24, Addressing [Backend Engineering Review](20261024-Backend%20Engineering%20Review.md) for M12. Branch `fix/env-parse-errors` (following `fix/loopback-clients-no-proxy`).

## Issue

In `retainpdf-core/src/config/env_vars.rs`, `env_u64`, `env_u16`, etc., silently use default values when they encounter unparsable values. `env_bool` treats unrecognized values as "off":

- `RUST_API_PORT=abc` still starts at 41000.
- `RUST_API_UPLOAD_MAX_BYTES=200MB` becomes unset, using the default 512 MiB.
- `RUST_API_JOBS_SUPERVISE=enabled` is treated as "off"; `RUST_API_JOBS_MODE=remtoe` is treated as "in-process".

The service starts normally, but the limits silently change to different values, making it difficult to debug. `AppConfig::from_env` should return a `Result` and directly report errors.

## Changes Made

- `env_vars.rs`:
  - For numeric types: Remove leading/trailing whitespace before parsing. Unset, blank, `0`, and previously invalid values still use the default. Values that cannot be parsed (e.g., `200MB`, `abc`, `-1`, out of range) now raise an error but still return the default value.
  - Added `env_u64_allow_zero` for cases where `0` has a special meaning (e.g., shutdown wait time, disk lower limit, two cleanup tasks). Replaced three separate instances of similar logic with this new function.
  - For booleans: Recognize `1/true/yes/on` and `0/false/no/off`. Report an error for other values. The default value for all boolean switches is "off". Blank values are also treated as "off".
  - Added `env_choice` for `RUST_API_JOBS_MODE`: Recognizes `remote` and `in_process` (and variations like `in-process`, `inprocess`). Reports an error for misspellings, and defaults to "in-process".
  - "Reporting errors": Invalid environment variables are collected within the `collect_invalid_env` scope and passed to the caller (each variable is only recorded once). If not within the scope (read after startup), a line is printed to stderr, with each variable reported only once.
    The scope uses a thread-local variable. `AppConfig` assembly is synchronous and occurs within a single thread.
- `AppConfig::from_env`, `from_desktop`: The entire assembly process is within `collect_invalid_env`. If unparsable variables are encountered, an error is returned, listing the variable name, value, and expected value. This prevents both `rust_api` and `retain-jobsd` from starting. This error is placed before configuration errors, as the latter are often caused by the former.
- The retention duration for two cleanup tasks (`RUST_API_EVENTS_RETENTION_DAYS`, `RUST_API_ORPHAN_UPLOAD_RETENTION_HOURS`) was previously only read during `rust_api` startup and was not visible during startup checks.
  It has been moved to the core package's `CleanupConfig`, and `RetentionSettings::from_env` now retrieves the values from there.
- The default concurrency for tasks (`RUST_API_DEFAULT_*_WORKERS`) was previously only read during task creation. It has been changed to `env_u32`, and an error is reported if the value is incorrect.

The values in the desktop shell (`frontend/desktop/src/main/backend-env.js`, `plugins/backend.js`), Docker (`Dockerfile.app`, `entrypoint-app.sh`), and CI settings were checked.
They all contain parsable numbers, `1`, `remote`, or paths and will not cause the service to fail to start due to these changes.

## Not Implemented

- The second half of the suggested review (moving scattered `std::env::var` calls into `AppConfig`): This has a large scope and is not the same as "silently changing values to defaults," so it will be addressed later.
- Variables read only after startup (backup interval `RUST_API_BACKUP_INTERVAL_HOURS`, sync interval `RUST_API_SYNC_INTERVAL_SECS`, default concurrency, `RUST_API_PADDLE_TEMPERATURE`):
  The startup process is not blocked. The first three variables report an error once and use default values. The Paddle temperature still uses the original implementation (only read in the runner, range 0-2, and defaults to the default value if out of range).
- String and path variables do not have the concept of "unparsable," so they are not modified.

## Testing

- `retainpdf-core/src/config/env_vars/tests`: Numeric types report an error when not parsable and use the default value. Unset, blank, and `0` are not considered errors. `allow_zero` preserves `0`.
  Boolean switches recognize both forms, report errors for other values, `env_choice` is case-insensitive, each variable is reported only once, and nested collections are handled separately.
- `config/invalid_env_tests/startup_refuses_values_it_cannot_parse`: When `RUST_API_SHUTDOWN_GRACE_SECS=3s` or `RUST_API_JOBS_MODE=remtoe`,
  `from_desktop` returns an error, and both variables are included in the error message. When removed, the assembly process proceeds normally. The reverse test: preventing `reject_invalid_env` from blocking causes this test to fail.