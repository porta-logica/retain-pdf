> English translation of [tests/README.md](../../../../../tests/README.md). The Chinese original is authoritative.

# Project Testing Entry Point

Run from the repository root. Module unit tests are kept within the modules themselves. This directory manages performance tools and fixed inputs. The default checks below do not invoke paid models.

The "CI" column corresponds to the steps in `.github/workflows/` (unless otherwise specified, files are in `tests.yml`).  If marked "No," these tests must be run manually, and you must remember to run them whenever you modify related code.

| Scope | Command | CI |
| --- | --- | --- |
| Web | `npm run test:web` | Yes (Frontend Tests) |
| Desktop | `npm run verify:desktop` | Yes (`desktop-frontend-sync.yml`; `tests.yml` only runs `test:desktop`) |
| Rust Workspace (including database) | `npm run test:api` | Yes (Cargo Workspace Tests) |
| Translation Offline (including this directory's `performance/pipeline/tests`) | `npm run test:translation` | Yes (Offline translation regression) |
| Translation Reverse | `python3 backend/pipeline/devtools/run_translation_tests.py --reverse` | No |
| Upstream Protocol | `npm test --workspace=@retainpdf/contracts` | Yes (Test and build @retainpdf/contracts) |
| Protocol Mirror | `python3 backend/contracts/check_parity.py --require-upstream` | Yes (Check backend contract mirror parity) |
| CI and Directory Contract | `python3 -m pytest .github/scripts/tests -q` | Yes (Test backend source resolver) |
| Operations Tools | `python3 -m pytest ops/development/tests ops/release/tests -q` | Yes (Test ops tooling) |
| Performance Tools Offline Testing | `python3 backend/pipeline/devtools/run_translation_tests.py --suite benchmarks` | Yes (Runs with "Translation Offline") |

Python commands require an interpreter with the necessary testing dependencies. It is recommended to first run `uv sync --project backend --extra test --locked` and use the corresponding environment. When running the real pipeline integration tests for Rust, the `retainpdf-pipeline` must be in the PATH of that environment.

Performance tool tests should be run using `run_translation_tests.py`: it cleans up vendor environment variables and isolates the output directory. Directly running `pytest tests/performance/pipeline/tests` is only suitable for focused debugging. Do not include this directory or other test directories in the same `pytest` run—its `conftest` file globally blocks network connections in `pytest_configure`, causing test cases that start loopback services within the same process to fail.

## Directory Structure

- `e2e/agent/` (Deprecated): End-to-end tools for the agent of the AI assistant, removed along with RetainPDF's own AI service on 2026-11-03.
- `performance/pipeline/`: Entry point for benchmarking and offline comparison tools. See the README in this directory for details.
- `fixtures/golden-jobs/`: De-identified snapshots of real jobs. Used directly by Rust (`api_tests/golden_replay.rs`, the stage spec contract for `retainpdf-data`), `backend/pipeline/devtools/tests`, and `ops/release/check_standalone.py`.  Review the README in this directory before making changes.
- `fixtures/pdfs/`: Real PDF regression samples. Used only by manual scripts (`run_golden_flow.py`, rendering speed benchmarks, and the source PDF fallback for `golden_harness.py`), and not by automated tests. New samples must also be registered in `manifest.csv`, otherwise, no entry point will use them.

Real vendor tests, remote Windows tests, and publishing are not included in these default checks and must be specified separately. The `fixtures/` directory contains versioned inputs and should not be used to store credentials, user files, or new run outputs.