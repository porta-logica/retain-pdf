> English translation of [docs/ops/planning/api-reorg/20261016-账号拆包实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-账号拆包实现记录.md). The Chinese original is authoritative.

# Account Domain Decomposition Implementation Record

> Date: 2026-10-16
> Branch: `refactor/crate-accounts` (following `refactor/crate-providers`)
> Approach: Following the "template for decomposing a domain package" described in the [Record of Terminology Table Decomposition Implementation](20261016-glossary-package-splitting-implementation-notes.md); the account domain is the second to be decomposed, according to the order outlined in the [Record of Platform Decomposition Implementation](20261016-platform-package-splitting-implementation-notes.md).

## What was done

The account domain has been separated into a new package called `retain-pdf-accounts`, located in `backend/packages/retain-pdf-accounts`. This package handles the following:
- Authentication and sessions;
- Access control (`access`);
- Backend administration and invitations;
- Quotas and platform settings.

Support for multi-user mode will be discontinued starting 2026-10-16. This change only involves moving the code; the underlying logic remains the same.

The decomposition followed the provided template:
- The entire directory was moved, and `mod.rs` was renamed to `lib.rs` to serve as the facade.
- Paths were changed to directly reference the package name, and where service providers were used, the path was updated to `retain_pdf_providers::…`.
- Items exported from the facade were changed from `pub` to `pub(crate)`. Items that were originally `pub(super)` (visible to the entire `services` module) were changed to `pub(crate)`.
- In `rust_api`, `pub(crate) use retain_pdf_accounts as accounts;` was added to import the new package. The original 35 lines referencing `crate::services::accounts::…` were left unchanged.
- The package was added to `EXTRACTED_DOMAINS`, workspace members, the `Dockerfile.app` (two stages), and the `cargo test` run before the merge.

## Differences from previous decompositions

**1. This is the first package that depends on another domain package.**
- The account domain uses the service provider's credential library (stored in platform settings and used for connectivity checks), so `retain-pdf-accounts` depends on `retain-pdf-providers`.
- The architecture check previously only looked for `crate::services::<domain>` within the `services/` directory to determine dependencies between domains. Because the decomposed package uses the package name directly, the check could not find it, resulting in the error message "The dependency between 'account' and 'service provider' is registered but not used."
- Now, `check_domain_dependency_direction` also scans the decomposed packages, treating references to `retain_pdf_<domain>` within the package as a dependency (excluding tests and comments), and comparing it to `ALLOWED_DOMAIN_DEPENDENCIES`. Two unit tests have been added, for a total of 64 unit tests.

**2. The `Principal` extractor was also moved into the package.**
- The code directly used `principal: Principal` as a function parameter, relying on the `FromRequestParts` implementation provided by `auth.rs`.
- After moving `Principal` into the account package, implementing external traits for external types violated the orphan rule, causing a compilation error.
- This implementation was moved to the account package, immediately following the `impl Principal` block, with no code changes.

**3. The random number source for generating salts must be explicitly declared.**
- The salt used for password hashing comes from `OsRng`, which requires the `rand_core` feature.
- In `rust_api`, this feature was accidentally enabled by a dependency on `tokio-tungstenite` (which depends on `rand`). The account package failed to compile without it.
- Now, the `Cargo.toml` file for the account package explicitly declares this dependency.

**4. Publicly exported items previously intended for testing are now exported publicly.**
- Originally, there were two sets of items exported with `#[cfg(test)]` for use in `rust_api` tests:
  - `route_policy` and `RoutePolicy`: used for creating snapshots of the API specification.
  - `save_platform_settings` and related items: used for creating snapshots of task results.
- Because `#[cfg(test)]` only applies during the compilation of the package's own tests, the `rust_api` tests could not see these items. Therefore, they were changed to be publicly exported, with comments explaining their purpose.
- `route_policy` was originally intended to be the public interface for this domain, and other items such as `classify_param` and `ParamClass` were exported along with it.

**5. Two tests that scan the routing source code are kept in `rust_api`.**
- `every_route_param_is_classified` and `every_signed_route_without_owned_param_is_reviewed` require reading the routing source code from `rust_api`.
- These tests, along with the registry table `SIGNED_WITHOUT_OWNED_PARAM`, were moved to `api_tests/route_access.rs` without any changes.
- New path parameters are classified in `access.rs` using the `classify_param` function. The paths in `CLAUDE.md` and the collaboration documents have already been updated.

## How to ensure that the behavior has not changed

- The three snapshots have not changed.
- The function bodies have not been modified; only the paths and visibility have changed, and one trait implementation has been moved.
- The total number of tests remains the same (see development log).

## Next steps

Decompose the ingestion module next. It depends on the account domain, which has already been decomposed.