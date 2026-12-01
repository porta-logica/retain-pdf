> English translation of [backend/api/README.md](../../../../../backend/api/README.md). The Chinese original is authoritative.

# Rust API Documentation

This index answers one question:

**Which document should I read first when exploring the `rust_api` documentation?**

## Recommended Reading Order

1.  External HTTP API, library interfaces, and frontend integration:
    [`docs/api/`](../../docs/api/README.md) (the only external API documentation);
    A table of all interfaces (methods, addresses, who can use them, old addresses, generated from the interface registry):
    [`docs/api/00-接口目录.md`](../../docs/api/00-接口目录.md)
2.  How the current system actually runs:
    [`CURRENT_API_MAP.md`](CURRENT_API_MAP.md)
3.  First, check the directory to know where to make changes:
    [`RUST_API_DIRECTORY_MAP.md`](RUST_API_DIRECTORY_MAP.md)
4.  Team collaboration boundaries and layering rules:
    [`RUST_API_ARCHITECTURE.md`](RUST_API_ARCHITECTURE.md)
5.  The four boundaries of Rust-side artifacts:
    [`10-Rust 侧 Artifact Boundary.md`](../../docs/core/rust_api/10-Rust%20%E4%BE%A7%20Artifact%20Boundary.md)
6.  The contract between Rust and Python stages:
    [`STAGE_EXECUTION_CONTRACT.md`](STAGE_EXECUTION_CONTRACT.md)
7.  Stage events and failure protocols:
    [`../docs/core/rust_api/11-阶段事件与失败协议.md`](../../docs/core/rust_api/11-%E9%98%B6%E6%AE%B5%E4%BA%8B%E4%BB%B6%E4%B8%8E%E5%A4%B1%E8%B4%A5%E5%8D%8F%E8%AE%AE.md)
8.  The `job_runner` runtime boundary:
    [`../docs/core/rust_api/12-job_runner 边界.md`](../../docs/core/rust_api/12-job_runner%20%E8%BE%B9%E7%95%8C.md)
9.  The OCR provider boundary:
    [`OCR_PROVIDER_CONTRACT.md`](OCR_PROVIDER_CONTRACT.md)
10. Summary of Paddle OCR asynchronous API:
    [`../packages/retainpdf-data/src/ocr_provider/paddle/API_SUMMARY.md`](../packages/retainpdf-data/src/ocr_provider/paddle/API_SUMMARY.md)
11. Paddle Markdown / artifact boundary:
    [`../docs/core/paddle_ocr_api/06_job_artifact_boundary.md`](../../docs/core/paddle_ocr_api/06_job_artifact_boundary.md)

## What problem does each document solve?

-   [`CURRENT_API_MAP.md`](CURRENT_API_MAP.md)
    Only covers the currently running main chain, and primarily answers the question: "After a request comes in, how do Rust and Python actually work together?"
-   [`RUST_API_DIRECTORY_MAP.md`](RUST_API_DIRECTORY_MAP.md)
    Only covers the responsibilities of the current directories, and primarily answers the question: "Which directory should I modify the code in?"
-   [`RUST_API_ARCHITECTURE.md`](RUST_API_ARCHITECTURE.md)
    Only covers the current team collaboration boundaries, and primarily answers the question: "Where should I make changes, and which layers should not be crossed?"
-   [`10-Rust 侧 Artifact Boundary.md`](../../docs/core/rust_api/10-Rust%20%E4%BE%A7%20Artifact%20Boundary.md)
    Only covers the Rust-side artifact boundary, and primarily answers the question: "What is the responsibility of each of the four layers: provider raw / normalized / published artifact / download API?"
-   [`docs/api/`](../../docs/api/README.md)
    Only covers external HTTP behavior, and primarily answers the question: "How to call the API, what is returned, and which fields are part of the official contract?"
-   [`docs/core/api/`](../../docs/core/api/README.md)
    Covers the internal design of backend APIs: how runtime, configuration, storage, and events are stored.  `API_SPEC.md` will only contain links to these documents starting November 24, 2026.
-   [`STAGE_EXECUTION_CONTRACT.md`](STAGE_EXECUTION_CONTRACT.md)
    Only covers the specification contract for the stage worker, and primarily answers the question: "How does Rust pass execution input to Python?"
-   [`../docs/core/rust_api/11-阶段事件与失败协议.md`](../../docs/core/rust_api/11-%E9%98%B6%E6%AE%B5%E4%BA%8B%E4%BB%B6%E4%B8%8E%E5%A4%B1%E8%B4%A5%E5%8D%8F%E8%AE%AE.md)
    Only covers the official protocols for status/events/failures, and primarily answers the question: "How does Python send events, how does Rust canonicalize them, and which fields should the frontend consume?"
-   [`../docs/core/rust_api/12-job_runner 边界.md`](../../docs/core/rust_api/12-job_runner%20%E8%BE%B9%E7%95%8C.md)
    Only covers the runtime execution layer boundary, and primarily answers the question: "When modifying the `job_runner`, which module should the logic be placed in?"
-   [`OCR_PROVIDER_CONTRACT.md`](OCR_PROVIDER_CONTRACT.md)
    Only covers the provider adapter boundary, and primarily answers the question: "Where are MinerU and Paddle distributed and collected?"
-   [`../packages/retainpdf-data/src/ocr_provider/paddle/API_SUMMARY.md`](../packages/retainpdf-data/src/ocr_provider/paddle/API_SUMMARY.md)
    Only covers the Paddle OCR asynchronous API contract, and primarily answers the question: "How does the `submit` / `poll` / `result download` process work?"
-   [`../docs/core/paddle_ocr_api/06_job_artifact_boundary.md`](../../docs/core/paddle_ocr_api/06_job_artifact_boundary.md)
    Only covers the Markdown publishing boundary, and primarily answers the question: "Why can't the provider raw be directly used as a job markdown artifact?"

## Current Recommended Learning Path

-   To quickly understand the system:
    `README -> RUST_API_DIRECTORY_MAP -> CURRENT_API_MAP -> RUST_API_ARCHITECTURE`
-   To modify backend code:
    `RUST_API_DIRECTORY_MAP -> RUST_API_ARCHITECTURE -> 10-Rust 侧 Artifact Boundary -> CURRENT_API_MAP -> Corresponding source code`
-   To integrate with the frontend or a third party:
    `docs/api/README.md -> CURRENT_API_MAP`

## Current Query and Event Boundaries

-   `JobQueries` only receives database and data root information; it does not include task submission, execution, or replay capabilities.
-   Synchronous queries are limited by the independent `QueryExecution` to prevent blocking operations; downloads use `JobDownloads` and an independent scheduler, allowing shared execution for the same output.
-   Ordinary/OCR events (`/jobs/:id/progress/events`) have been upgraded to cursor v2; old `offset` requests are no longer supported; the API, contract, SDK, and first-party client must be released together. Real-time push via SSE remains unchanged (the address is now `/jobs/:id/progress/stream`; the original `/live-events` was removed on October 18, 2026).
    See [Event v2 protocol and migration instructions](../../docs/core/api/event-feed-v2.md).

## Architectural Gatekeeping

Backend changes require at least these checks to pass:

-   `python3 backend/api/scripts/check_architecture.py`
-   `python3 -B -m unittest discover -s backend/api/scripts -p 'test_check_*.py'`
-   `uv run --project backend --locked --all-extras python backend/api/scripts/check_test_filters.py`
-   `uv run --project backend --locked --all-extras cargo build --locked -p retainpdf-api`
-   `uv run --project backend --locked --all-extras cargo test --locked -p retainpdf-runner --lib job_runner::process_runner::tests::execute_process_job_injects_provider_and_translation_envs -- --exact`
-   `uv run --project backend --locked --all-extras cargo test --locked -p retainpdf-api --lib api_tests::jobs_security::job_detail_and_events_routes_redact_secrets -- --exact`

These commands are executed from the root of the repository. `check_test_filters.py` only confirms that the two exact filters match the actual tests (the tests may be compiled, but not executed) and fails if there is no match; it cannot replace the actual tests that follow. Runtime tests are now located in `retainpdf-runner`, and HTTP security tests are located in `retainpdf_api::api_tests`; do not continue using the migration path for crates/modules.

The first check addresses the most easily reversible architectural issues:

-   `AppState` is flowing back to `services/job_runner/ocr_provider`
-   `routes` directly depends on `job_runner`
-   `routes/jobs/*` is being rewritten without partial `route_deps(...)`
-   Migrated jobs read/download routes are being reassembled with the complete `JobsFacade`; Reader AI / translation replay commands are excluded.
-   `JobQueries` / download modules (including the split sub-modules) are being re-introduced with task submission, runtime control, upload, or replay capabilities.
-   `routes` directly access `state.db` / `state.config` or bypass the facade to import internal services.
-   Libraries / glossaries / upload routes are not entering through `*_api` entry points.
-   `ProcessRuntimeDeps::new(...)` is being arbitrarily assembled outside the `app` boundary layer.
-   `JobPersistDeps` is being re-exposed from the leaf helper boundary.
-   The `runtime_deps` struct is being redistributed to multiple runner files.
-   `state.rs` is re-mixing stale running job recovery into the bootstrap process.
-   `lifecycle.rs` is being degraded back into a large function, losing the already closed helper boundaries.
-   The artifact/download boundary layer is re-starting to understand the internal fields of the provider raw.
-   The published markdown artifact is being re-derived from `provider_raw_dir/full.md|images`.