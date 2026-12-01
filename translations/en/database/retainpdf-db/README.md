> English translation of [database/retainpdf-db/README.md](../../../../../database/retainpdf-db/README.md). The Chinese original is authoritative.

# retainpdf-db

This SQLite persistence crate resides within the repository-root Cargo workspace. It owns `src/db.rs` and all files under `src/db/**`, including existing versioned schema migrations and unit tests. The migration SQL and `PRAGMA user_version` numbering remain unchanged by the directory move.

`retainpdf-data` re-exports `retainpdf_db::db` for existing clients. Credentials, OCR providers, worker commands, and event delivery remain within `backend/packages/retainpdf-data`.

The only allowed internal dependency is `retainpdf-core`, which provides models, configuration, and storage-path helpers. Do not depend on the API, job orchestration, or `retainpdf-data`, as this would reverse the intended boundaries.

To run the tests, execute the following command from the repository root: `cargo test --locked -p retainpdf-db`.
Real user databases remain at the configured runtime data location and are never stored in this directory.