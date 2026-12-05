> English translation of [docs/ops/planning/backend-review/20261024-删掉没用上的依赖.md](../../../../../../docs/ops/planning/backend-review/20261024-删掉没用上的依赖.md). The Chinese original is authoritative.

# Removing Unused Dependencies

This is part of the L2 review for backend engineering (see [Backend Engineering Review](20261024-Backend%20Engineering%20Review.md)).

## What was removed

Dependencies that were present in the manifest or code but were not used anywhere within the package (`git grep -w <crate>` returns 0 in the package's `src/`, `tests/`, and `build.rs` directories; removing them does not cause any errors or warnings with `cargo build --workspace --all-targets`):

| Package | Removed Dependencies |
|---|---|
| `backend/api` (rust_api) | `thiserror`, `once_cell`, `mime_guess`, `walkdir`, `hmac`, `getrandom`, `argon2`, `serde_urlencoded` (8 dependencies from the review list) |
| `backend/cli` | `serde` |
| `backend/jobs` (retain-jobsd) | `serde` |
| `retainpdf-runner` | `libc` |

These libraries are still used by other packages and remain in the `Cargo.lock` file (e.g., `argon2` is used in the account package, `mime_guess` is used in the task package). The `Cargo.lock` file only removes the dependencies for the packages that were removed.

## What was not done (Remaining L2 items)

- Two versions of `tower-http` (0.5 and 0.6), and two versions of `tokio-tungstenite` (0.21 and 0.24): Upgrading `tower-http` requires changes to CORS and the usage of `TraceLayer`. Switching to `tungstenite` for the terminal proxy requires changes to frame conversion, and this is related to the AI component (assistant terminal, which will be addressed later).
- Unifying versions in `[workspace.dependencies]` and removing `full` from `tokio`: This would require modifying the manifest for all packages, and the benefit is mainly for code cleanliness, which is a separate consideration.
- `[profile.release]` (LTO, `codegen-units`, `strip`): This would make release builds slower.  Docker on arm64 already takes nearly an hour in QEMU, so we need to measure the impact on size and build time before making a decision.