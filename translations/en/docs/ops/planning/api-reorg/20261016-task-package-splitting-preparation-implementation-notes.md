> English translation of [docs/ops/planning/api-reorg/20261016-拆任务准备实现记录.md](../../../../../../docs/ops/planning/api-reorg/20261016-拆任务准备实现记录.md). The Chinese original is authoritative.

# Record of Preparation for Task Decomposition

> Date: 2026-10-16
> Branch: `refactor/jobs-crate-prep` (following `main` a34ae46e)
> Reason: Both tasks and the library need to be separated. User request received on 2026-10-16. The architecture check contains over 100 instances where the paths `services/jobs` and `services/library` are directly written. If a single instance is missed when moving code, the rule will silently fail to check anything. Therefore, the process will be done in two steps: first, only the checks will be modified without moving any code; then, the code will be moved.  The decision of which package each task belongs to is detailed in [Decision on Assigning Tasks to Task Packages](20261016-decision-to-put-task-creation-in-task-package.md)

## What was done

Only the `backend/api/scripts/check_architecture.py` file and its unit tests were modified. No Rust code was changed.

### 1. Rules specify logical paths, while actual directories are registered only in one place.

- For tasks and the library, all rules now specify the logical path `src/services/<domain>/...`. The original 68 instances of `SRC_ROOT / "services" / "jobs" / ...` have been changed to `abs_src(Path("src/services/jobs/..."))`.
- The actual directory corresponding to the logical path is registered only in `DOMAIN_MOUNTS`. Currently, both are `None`, indicating that they are still under `services/<domain>/`. When moved into a package, they will be changed to:
  ```python
  DOMAIN_MOUNTS = {"jobs": lambda: extracted_domain_root("jobs") / "src", ...}
  ```
  After moving into the package, the facade will change from `mod.rs` to `lib.rs`, and `abs_src()` and `rel()` will work accordingly.
- The new `scan_logical()` function is used to scan files by directory, which also scans related domains. The original 8 instances of `scan_rs_files(SRC_ROOT)` and `scan_rs_files(SRC_ROOT / "services")` have been replaced.
- The paths in the error messages remain logical paths (`src/services/jobs/...`), and no entries in the whitelist or frozen list have been modified. Modules like `job_runner` and `db`, which were separated in 2026-07, are also handled in the same way.

### 2. Rule path self-check (`check_rule_paths`)

Each time the check is run, it verifies:
- That each `Path("src/...")` specified in the rules exists and can be either a file or a module directory. Paths that the rules require to "not exist" are registered in `RULE_PATHS_MUST_NOT_EXIST`. If a path is registered but not used in a rule, an error is reported.
- That the relative paths for the file artifacts (`FILES_ARTIFACT_*`) also exist.
- That modules that have been moved (`_CRATE_OF_MODULE`) and related domains must not directly specify `SRC_ROOT / ...`, but must use `abs_src()` and `scan_logical()`.
- That `scan_rs_files(SRC_ROOT)` or `scan_rs_files(SRC_ROOT / "services")` should not be used directly.

**After adding these checks, two rules that were already invalid were immediately detected:**
- `check_worker_command_boundary` was scanning the `job_runner` directory under `rust_api`. The `job_runner` was moved into the `retain-jobs` package in 2026-07. This rule has been scanning an empty directory for several months. It was changed to `abs_src(Path("src/job_runner"))`, which does not violate any rules in the actual code.
- The second part of `check_state_recovery_boundary` was checking for `src/app/state_recovery.rs`, which file no longer exists.  Therefore, it had not been detected before. The recovery function is now in `job_runner/startup_recovery.rs`, so the check has been updated to look there.
- The entry for `src/app/state_recovery.rs` in the model facade rules is similarly removed.

### 3. Added unit tests and re-ran them in the "moved" layout.

- The unit test tool `check_sources` registers files for tasks and the library using `abs_src()`, and specifies where they are located.
- The other modules are still placed under the temporary `src/` directory, and an assertion has been added to prevent them from being placed outside the temporary directory.
- (During the process, there was an instance where a file was placed in the system's temporary directory, and it was deleted after discovery.)
- Of the 10 rules related to tasks and the library that previously lacked unit tests, 10 new unit tests have been added, with each test containing at least one "report an error if a violation occurs":
  - The download layer does not generate artifacts.
  - The stage view only uses shared build functions.
  - The display layer queries the ready state.
  - Translation debugging reads artifacts.
  - The reading area reads artifacts.
  - The summary reads shared files.
  - The snapshot factory does not assemble commands.
  - The external system interacts with `job_runner` through the `runtime_gateway`.
  - `ProcessRuntimeDeps::new` is only used in assembly.
  - The model is imported from the facade.
- A new `MovedDomainMounts` test was added: This test runs 7 test cases in the "tasks and the library have been moved into a package, and the facade is `lib.rs`" layout.
- If any rule still directly scans `src/` under `rust_api`, this test will fail.
- The number of unit tests increased from 58 to 124:
  - 10 new unit tests were added for the rules, and 4 for the self-check.
  - 52 tests were added by re-running them in the moved layout.

## How it was verified

- **New and old checks produce the same results:** 8 types of violations (`AppState`, interacting with `job_runner`, assembling artifact paths, `ProcessRuntimeDeps::new`, importing the model directly, reading request fields directly, assembling paths for translation debugging, and the download layer spawning subprocesses) were introduced into 4 files of real tasks and library code. The old check and the new check reported the same 10 errors.
- **Intentional modifications trigger detection:**
  - Changing a rule back to directly scan `SRC_ROOT` caused 3 test cases in the moved layout to fail.
  - Changing a path back to `SRC_ROOT / "services" / "jobs" / ...` caused a unit test to fail, and the self-check also reported an error in the actual code.
- **Complete rehearsal:** The `services/jobs` and `services/library` directories were actually moved into `backend/packages/retain-pdf-{jobs,library}/src` (renaming `mod.rs` to `lib.rs`) in a temporary copy.
  - Only 3 changes were made: `DOMAIN_MOUNTS`, `EXTRACTED_DOMAINS`, and the line following the `services/mod.rs` file.
  - The checks passed, and all 124 unit tests passed.
  - The same violations were reported when placed in the moved location.
- All pre-merge checks passed as usual (see development log).

## Next Steps

Decompose the task:
- Move the code according to the template.
- Change `DOMAIN_MOUNTS["jobs"]` to point to the package.
- Add it to `EXTRACTED_DOMAINS`.

Keep the 5 test files that depend on the entire application in `rust_api`. Decompose the library after decomposing the task.