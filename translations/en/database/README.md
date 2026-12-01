> English translation of [database/README.md](../../../../../database/README.md). The Chinese original is authoritative.

# Data Layer

`retainpdf-db/` is the database implementation within the root Cargo workspace. Existing migration SQL scripts, migration versions, and internal tests are retained within the database module. `retainpdf-data` re-exports the original `db` path to maintain compatibility with existing callers.

This directory should not contain actual database files, credentials, or uploaded files. The current location for user data remains unchanged. The data layer should not rely on API calls, task scheduling, or model invocations for its implementation.