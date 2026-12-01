> English translation of [tests/performance/pipeline/README.md](../../../../../tests/performance/pipeline/README.md). The Chinese original is authoritative.

# Pipeline Stage Speed Measurement

This section centralizes the management of speed measurement entry points, metric reading, offline comparisons, and testing. The directory structure is organized by responsibility, remaining within this directory to avoid disrupting the production pipeline.

## Directory Structure and Boundaries

```text
pipeline/
├── run.py / live_smoke.py            # Pre-check of real configuration; --run must be specified to execute
├── offline_profile.py               # Pipeline profiling with synthetic input and fake transmission
├── checkpoint_benchmark.py          # Benchmark of scale with synthetic input and a real temporary disk
├── tools/analysis/                  # Report comparison, prompt auditing, capture checking/offline replay
├── tools/experiments/               # Manual vendor experiments (may incur charges)
├── support/                         # Paths, metrics, synthetic input, and child process probes
├── fixtures/                        # Fixed offline baselines; real credentials/private captures are prohibited
└── tests/
    ├── tooling/                     # CLI, metric, and comparison tool regression
    ├── contracts/                   # Production output and reconstruction baseline contracts
    └── integration/                 # Translation entry/exit integration under fake transmission
```

The root directory contains only four common entry points. Analysis and experiment scripts reside in `tools/analysis/` and `tools/experiments/` (the original named forwarding entry points in the root directory were removed on 2026-10-30). Shared implementations are only placed in `support/` and are not imported from test files.

- **Pure Offline:** Regression tests, `offline_profile.py`, and `checkpoint_benchmark.py` use synthetic input and do not invoke models. Analysis tools only read specified existing evidence, and capture files may contain document content.
- **Real Configuration Pre-check:** `run.py`, `live_smoke.py`, and manual experiments without the `--run` flag may still read real databases, PDFs, or credential stores. The pre-check should not be considered a completely isolated offline test.
- **Real Execution:** The `--run` flag must be explicitly specified to submit tasks or requests. OCR/translation/experiments may incur charges. Do not include default offline CI.

It is recommended to execute regression tests from a unified, isolated entry point (clears vendor environment variables, uses a temporary output directory):

```bash
# Minimum scope: CLI, metrics, and test boundaries
backend/.venv/bin/python backend/pipeline/devtools/run_translation_tests.py --suite tooling
# Peripheral contracts: tooling + contracts + integration
backend/.venv/bin/python backend/pipeline/devtools/run_translation_tests.py --suite benchmarks
backend/.venv/bin/python backend/pipeline/devtools/run_translation_tests.py --suite benchmarks --reverse
# Complete translation offline gateway (not the entire project's tests)
backend/.venv/bin/python backend/pipeline/devtools/run_translation_tests.py
# Independent leak detection audit: collects data but does not execute tests
backend/.venv/bin/python backend/pipeline/devtools/run_translation_tests.py --check-discovery
```

Direct `pytest` usage is suitable for focused debugging but does not replace the environment whitelist provided by the above runners. The benchmark's `conftest` blocks network access before test modules are loaded and sets a temporary output root. Child processes use a shared helper to clean the environment and block network access before importing from production. CLI tests and probes also reject access to the `data/` directory for Python files/SQLite interfaces. This is a test protection to prevent accidental access, not a system sandbox covering native extensions or arbitrary external programs.

Regression tests that include benchmarks will treat unhandled background thread exceptions as failures. Mock DNS pre-warming must be explicitly implemented in unit tests for fake model transmissions. This prevents reliance on global DNS caching or masking network attempts with warnings.

`--check-discovery` compares against actual forward and reverse node IDs, set union classifications, and each expected module. Regular runs also check for misplaced `test_*.py` files in all three test directories. All three test directories must be non-empty. The number of test cases is not fixed; code reviews are still required even if business assertions are removed. A complete module skip that results in zero collection will generate an error and require explicit review.

When modifying directories, always refer to the complete node IDs before and after the migration (allowing path mapping), and keep the fixed baseline content, CLI parameters, and report fields unchanged.

Note: `--help`, offline tests, real configuration pre-checks, and `--run` are distinct concepts. The pre-check does not submit chargeable tasks but may query DNS or read databases/credential stores. The semantics of the manual pre-check will not change in this round.

Run from the repository root. By default, the PDF is `tmp/testPDF/test1.pdf`, and the default is to reuse the latest Qwen task configuration from the local database. It is recommended to fix the configuration using `--config-job JOB_ID`. Browser-submitted settings will not be read.

```bash
# 1. OCR + Standardization
backend/.venv/bin/python tests/performance/pipeline/run.py --stage ocr --run

# 2. Test translation only: replace OCR_JOB with the job_id from the previous step
backend/.venv/bin/python tests/performance/pipeline/run.py --stage translate --source-job OCR_JOB --run

# 3. Test rendering only: replace TRANSLATE_JOB with the translation task job_id
backend/.venv/bin/python tests/performance/pipeline/run.py --stage render --source-job TRANSLATE_JOB --run

# 4. Complete pipeline (including rendering)
backend/.venv/bin/python tests/performance/pipeline/run.py --stage full --run

# Compare two reports without making requests
backend/.venv/bin/python tests/performance/pipeline/tools/analysis/compare.py BEFORE/report.json AFTER/report.json

# Tool regression tests, without involving vendors
backend/.venv/bin/python -m pytest tests/performance/pipeline/tests -q
```

Available options: `--pdf PATH`, `--workers N`, `--batch-size N`, `--timeout SECONDS`. The API is restricted to the local address by default: `http://127.0.0.1:41000`. For local development, if authentication is not the default, set it using the `RETAIN_BENCH_API_KEY` environment variable, not a command-line argument.

## Report and Timing Boundaries

- `result_flush.flush_elapsed_ms` retains its old meaning (page save). New fields `flush_callback_elapsed_ms` and `flush_total_elapsed_ms` cover callback and the entire flush process. `flush_count` is the number of page saves, while `flush_commit_count` is the number of successful callback returns; failures still retain a dirty state.
- `checkpoint_timing` records update/projection/change_validation/persist/snapshot/save/observer/prune/event for the entire session lifecycle. `*_count` represents successful counts, while `*_failed_count` represents failure counts. Timings include failed attempts. Each timing is a nested cumulative value and cannot be added. It is not written to checkpoint-v1.
- `garbled_reconstruction` distinguishes between applied, rejected, no_result, failed, and completed states. `attempted` represents the number of candidate attempts within the budget, not the number of underlying HTTP requests. Candidate progress and page progress are recorded separately.

### Offline Checkpoint Scale Benchmark (without invoking models)

```bash
# Quick verification of 17/100/500 pages, changing only 1 page per round
backend/.venv/bin/python tests/performance/pipeline/checkpoint_benchmark.py --dirty-pages 1 --rounds 2 --repeat 1 --warmup 0

# Multi-round scale measurement: real temporary file, snapshot, and fsync, without modifying existing tasks
backend/.venv/bin/python tests/performance/pipeline/checkpoint_benchmark.py --rounds 20 --repeat 5 --warmup 1
```

By default, each page has 10 items, each with 2KB of source text, covering 0/1/8 dirty pages. The report includes the median, p95, cumulative time by stage, and reconstruction result verification. It uses the native local cache and does not represent cold cache or the total time for the real model. Currently, the cost of `save`'s internal `fsync` is not separated, and file statistics hash bytes are not read additionally.

- Report: `tmp/pipeline-benchmarks/<job_id>/report.json`; the original business product is in `data/jobs/<job_id>/`. The script only copies the metric whitelist and does not copy configuration secrets or original logs.
- `wall_seconds` includes upload, API queuing, execution, and polling errors, and is not the pure stage time. `server_duration_seconds` is calculated only using the server's `created_at → finished_at` (including queuing time). If the timestamp is missing, it is null. The original API `duration_seconds` may only cover the final stage and is saved as `last_stage_duration_seconds` and is no longer used as the total duration.
- `model_executor` reads new request logs from the existing SQLite database. If the old task does not have these records, `available=false`. Fields have `known_count/unknown_count`, and missing values are not zero-padded. Only metrics and configuration fingerprints are exported, not response bodies or credentials. The cost is unknown and not claimed through token counting.
- `phase_elapsed_ms` is the internal timing of the translation (continuous segment review, page strategy, main batch, etc.). Retry timing may overlap with the main task and cannot be added. It is not written to checkpoint-v1.
- `stage_elapsed_observations` preserves timing observations from worker events, including existing standardized and rendered sub-stages. Multiple cumulative values may exist for the same stage and cannot be added; missing values are not zero-padded.
- `ocr_child_metrics` collects timing for independent OCR sub-tasks to avoid reporting errors in the parent task without OCR events.
- Standardization is currently executed with OCR and does not provide a separate re-run entry point. Missing sub-steps internally require subsequent instrumentation, and the tool will not fabricate timing.
- The default local cache is used, and this is not a cold cache test. The OCR reuse status is recorded as `ocr_reused`, and direct claims of performance improvements are not allowed based on different configurations/cache conditions.
- Without `--source-job`, `translate` includes OCR. If provided, the PDF SHA-256 and pre-product are checked to prevent speed measurement using a different PDF. `render` must specify a translated task.
- A new task ID is generated for each run and does not modify old tasks or delete the cache. Timeouts cancel the current task. If `cancel_requested=false`, check the server using the report's job_id and do not resubmit blindly.

The unified entry point is `tests/performance/pipeline/run.py`. The old `benchmark_translation.py` forwarding entry point has been removed.

## Isolated Rust / Qwen Two-Page Real-World Test

`live_smoke.py` defaults to testing pages 1-2 with a concurrency of 2. `--all-pages --workers 8` tests the entire document with a concurrency of 8. The model is Qwen3.8-flash, thinking is disabled, and it reuses the OCR of the specified task. It uses a temporary API port, an independent database, and a product directory, does not restart the current service, does not copy old checkpoint data, and does not automatically resubmit tasks. After the test, the temporary service is closed, and the temporary model credential copy is deleted. The report and products are stored in `tmp/pipeline-benchmarks/rust-live-*/`. The default timeout is 1800 seconds and can be adjusted using `--timeout`. This does not change the maximum request deadline for a single model.

```bash
# Build the current Rust API first, then pre-check (no charge)
cargo build --manifest-path backend/api/Cargo.toml -p retainpdf-api --bin rust_api --offline
backend/.venv/bin/python tests/performance/pipeline/live_smoke.py --source-job SOURCE_JOB
# Real-world test with charges; if the local proxy uses a 198.18/15 Fake-IP, add --allow-fake-ip after review
backend/.venv/bin/python tests/performance/pipeline/live_smoke.py --source-job SOURCE_JOB --run
# Test the entire document with concurrency 8 (add --allow-fake-ip to the local proxy environment using a Fake-IP)
backend/.venv/bin/python tests/performance/pipeline/live_smoke.py --source-job SOURCE_JOB --workers 8 --all-pages --run
```

First successful real-world test on 2026-09-05: 35.28 seconds, all 13 primary operations successful, 13 upstream requests, no retries/repair requests; input 27004 tokens, output 2346 tokens (12416 input tokens cached). Two pages contain 18 items: 16 translated, 2 kept original (formula, number `(1)`). This is a verification of the two-page translation pipeline and does not include OCR, rendering, or overall PDF performance or quality conclusions. The actual cost is unknown.

On the same day, a full-document test (`rust-live-lzo61u8o`): 17 pages, concurrency 8, 93.873 seconds, 84 primary operations all successful, 84 upstream requests, no timeouts, retries, or repair requests. 142 translated, 37 kept_origin (33 formulas, 4 skip_model_keep_origin text). Input 175817 tokens, output 20366 tokens, 110464 input tokens cached; cost unknown. This is a full-document translation using reused OCR and does not include OCR/rendering or a translation quality evaluation; the number of pages is different from the two-page test and should not be used to calculate concurrency speedup.

A shared queue + page-priority test (`rust-live-y4o8_dx1`): also 17 pages, concurrency 8, 49.607 seconds, 95 requests all successful; 142 translated / 37 kept_origin. The main translation stage took 38.094 seconds; input 201815, output 21060 tokens, 123520 input tokens cached. This is 47.2% faster than the previous wall-clock time, but at the same time, the number of batch queues per page increased from 82 to 93, so the benefits cannot be entirely attributed to scheduling. It cannot be claimed that costs have been reduced. The page priority is a dispatch priority, not a page completion barrier; semantic units across pages remain complete.

## Page Reconstruction Experiment (disabled by default)

`--strategy baseline` maintains the original shared queue scheme (default). `--strategy page_local_v1` enables strict independent number filtering and batching by page, with a maximum of 8 items and 2400 source characters, preserving existing low-risk filtering. The strategy is written to the internal engine fingerprint and does not modify old transports, public interfaces, or historical checkpoints.

A new metric `scheduler_metrics` has been added for diagnosis: queue waiting time, peak active tasks, and the first result application time per page. These are not HTTP counts; real requests/tokens are based on the Rust `model_executor`. `first_page_commit_ms_since_run_start` is recorded after the checkpoint is persisted and may include the structure/strategy submission before translation; it cannot be considered the completion time of the first page of translation. The result application time is also not the submission time.

Two successful 17-page/concurrency 8 tests have been completed and will not be re-run:

| Metric | baseline (`rust-live-d83jwzpa`) | page_local_v1 (`rust-live-5_yi9wgo`) |
|---|---|---|
| Wall-clock seconds | 51.823 | 51.651 |
| Upstream requests | 97 (96 primary + 1 repair) | 97 (all primary) |
| Input tokens | 194883 | 196366 |
| Output tokens | 20843 | 20730 |
| Cached input tokens | 94208 | 117504 |
| translated / kept_origin / unresolved | 142 / 37 / 0 | 142 / 37 / 0 |

Conclusion: The candidate has not reached the threshold of reducing requests and increasing input tokens, and the baseline is recommended. The candidate filters 1 number, but the batch size increases from 12 to 15, so there is no net request gain. The candidate character limit and page reorganization will affect the batch size. The two previous consecutive segment processing members have changed by 3 items, so the benefits of batching cannot be attributed solely to this sample. If batching is studied in the future, it is necessary to fix the translation plan in advance for offline comparison, and this round will not additionally call the model.

You can run:
```bash
backend/.venv/bin/python tests/performance/pipeline/live_smoke.py --source-job SOURCE_JOB --workers 8 --all-pages --strategy baseline --run
backend/.venv/bin/python tests/performance/pipeline/live_smoke.py --source-job SOURCE_JOB --workers 8 --all-pages --strategy page_local_v1 --run
backend/.venv/bin/python tests/performance/pipeline/tools/analysis/compare_optimization.py BASELINE/report.json CANDIDATE/report.json --output COMPARISON.json
```

Add `--allow-fake-ip` explicitly if using a fake IP proxy. The comparison tool only reads two reports and checks for item coverage, source/formula/member relationships, final state, and request/token/timing thresholds. It is not a semantic quality evaluator and does not execute chargeable requests.

The unified entry point is `tests/performance/pipeline/run.py`. The old `benchmark_translation.py` forwarding entry point has been removed.

## Prompt Fine-tuning (Offline Verification)

`translation_control_v8_compact_prompt` merges general rules, and titles/references require the addition of semantic role attachments; formula guidance only constrains the content of the translation and does not prohibit the required JSON/tagged output from the caller. User prompts for single and batch direct_typst also follow the specified output protocol. The source text, context window, formula repair capabilities, and reply data structure remain unchanged.

Using the existing two-page products from `rust-live-d83jwzpa`, reconstruct 62 single requests (excluding domain guidance) by matching the Rust primary response hash. The average prompt is 2994.3 → 2085.4 characters; the total of the four fixed templates is 1832 → 947 characters. The number of characters is not the number of tokens, nor is it a verified cost or time saving; the 51-second real-world test occurred before this prompt change. No model calls were added in this round.

The content of the template is included in the prompt hash, and changes in code assembly also increase the internal protocol version to avoid new requests using old cache strategies. Historical products do not need to be modified.

You can repeat the offline audit (only reads page files and SQLite responses, does not start a service, does not call a model, does not output the body or prompt):

```bash
backend/.venv/bin/python tests/performance/pipeline/tools/analysis/audit_prompts.py tmp/pipeline-benchmarks/rust-live-d83jwzpa/report.json
```

By default, it uses the current fast/Simplified Chinese prompt. Other settings are explicitly passed in `--mode sci --target-language 英文`. Verify single, tagged batch, and member continuity by matching the original response member hash, and reconstruct those that cannot be confirmed. Requests that cannot be reconstructed are listed as excluded; repairing them is not reconstructed. Domain, term, and memory guidance are not fully persisted, so it is not an exact replaying of the original HTTP request. Historical tokens and current character statistics are listed separately and cannot be subtracted to calculate token savings.

The current baseline matches all 94 main translation requests: 62 single (average 2085.4 characters), 12 batches (3667.4), and 20 continuous segments (2819.0). The candidate also matches all 95 requests: 60 / 15 / 20. The two have 2 pre-call exclusions, and the baseline has 1 repair exclusion. Before the next paid comparison, it is still necessary to freeze the true pre-translation plan and runtime guidance to avoid mistakenly using this reconstructed result as a strict same-condition input.

### Private Input Snapshot (disabled by default)

Subsequent approved Rust tests can explicitly add `--capture-inputs` to save data to the `private-inputs/` directory of the isolated test run. This parameter does not replace `--run` and does not automatically authorize billing. Currently, it supports local POSIX permission environments; Windows does not implement ACL protection, and enabling it will prevent the process from continuing.

- `plan-*.json`: After continuous segment planning, deduplication, filtering, and page prioritization, this file saves batch information, source text, relationships, context, and static instructions before dispatch. It represents the plan for dispatch in this round and is not a complete document or an automatic recovery checkpoint.
- `request-*.json`: Before the Rust executor submits, this file saves the final Python messages, temperature, response format, stable operation/unit IDs, connection fingerprints, and plan references. It includes the runtime terms/memory instructions that have actually been incorporated; the pre-domain/continuous segment check occurs before plan generation, and the reference can be empty.
- It does not read keys, capabilities, HTTP headers, provider URLs, or the complete runtime configuration. **The file contains document content and instructions and is considered sensitive data.** It is not included in regular diagnostic uploads; the directory permissions are 0700, and file permissions are 0600. Symbolic links are not allowed. Each experiment must use a separate directory.
- Atomic publishing, hash verification, and immutability are enforced. Continuing is rejected if the input for the same request ID changes. If capture is enabled, a write failure will stop the process before submission, preventing evidence from being lost and billing from continuing. Successful capture does not guarantee that the request has been submitted, executed, or billed successfully.

Offline inspection and dispatch input comparison (no network access, no output of the main text):

```bash
backend/.venv/bin/python tests/performance/pipeline/tools/analysis/inspect_capture.py /ABSOLUTE/RUN/private-inputs
backend/.venv/bin/python tests/performance/pipeline/tools/analysis/inspect_capture.py /ABSOLUTE/RUN-A/private-inputs --compare /ABSOLUTE/RUN-B/private-inputs
```

The dispatch input fingerprint excludes prompt/engine versions, allowing for research into prompt variations. `same_dispatch_inputs` does not guarantee that the dynamic instructions are the same, nor does it guarantee performance or quality. The snapshot saves the Python request input, which is not the final Rust provider HTTP body (the model and thinking are handled separately by the connection strategy). This stage provides capture and offline verification, but **does not include paid replay functionality or a way to bypass the production entry point in the previous stage using a snapshot.** Old logs will not be fabricated as precise snapshots.

### Offline Replay with a Mock Model

```bash
backend/.venv/bin/python tests/performance/pipeline/tools/analysis/replay_capture.py /ABSOLUTE/RUN/private-inputs
```

This entry point only supports the built-in mock model and does not accept URLs, keys, real models, or the `--run` option. It first verifies the snapshot hash, filename, plan reference, stable unit/operation ID, connection fingerprint, and complete request coverage, and then replays the saved final messages/temperature/response format in the order of the plan batches. It does not rerun grouping or prompt construction. If a fix input exists, it follows the corresponding primary replay and does not trigger new fixes based on the mock response.

It requires exactly one non-empty plan. A missing primary request due to cache misses or interruptions will result in a clear failure. Requests before plan generation are only counted for exclusion and their execution order is not guessed. The order refers to the page priority task queue order and does not represent the historical concurrency start/completion order.

The test fixture covers single items, batches, continuous segments spanning multiple pages, formulas, static rules, and runtime terms/memory instructions. Network sockets are disabled, and the input is verified to be completely identical before and after being sent to the mock model, without modifying the snapshot. The output only counts the summary hash and does not output the original text or prompts. **This is a round-trip test for input restoration and is not a production translation/rendering process evaluation of speed or quality.** It cannot be used to initiate paid A/B testing.

### Production Entry Point: Zero-Network Contract

`tests/test_production_translation_contract.py` starts from the production `translate_batch` entry point and goes through the actual routing, prompt assembly, result parsing, and verification. In the Rust branch, the executor client is replaced with a mock transmission. In the legacy branch, the HTTP session is replaced. The test also disables sockets and DNS. Cache redirects to a test temporary directory and does not read user cache. Child process isolation prevents old tests from polluting the production import chain by dynamically replacing `sys.modules`.

Currently, it covers the successful paths for single items, tagged batches, and member JSON continuous segments (legacy/Rust) and the message summary, result, and Rust unit ID contract. The Rust continuous segment protocol error limit is a maximum of two primary + repair attempts and one transmission error, and it verifies that no new requests are sent after a failure. It does not cover all retry combinations for the legacy branch, nor does it perform quality/speed testing on the entire PDF file.

The initial layered organization has not changed the access control rules: transmission selection and independent digital policies have been moved to `core/execution_policy.py`; the caller explicitly passes whether tail retry is allowed for scheduling; checkpoint uses observation callbacks injected by the caller to report submitted pages. The fixed order remains snapshot → save → observe → prune → event, and the old executor anomaly import entry point remains available.

### First-Round Parallel Decoupling Records

- Batching: The `BatchDispatchPlan` receives pre-prepared units and is responsible for deduplication, batching, page prioritization, queue allocation, and statistics. It does not perform file/model/memory I/O. `pending_units` retains metadata preparation, snapshots, and execution assembly. The plan preserves the original item references and candidate shallow copy rules and is not a deeply immutable document. It includes compatible export and runner interfaces that have not been removed.
- Prompts: The three existing builder entry points retain their signatures, and the protocol selection, output rules, and single-user message assembly are consolidated into the protocol module. The history of template resources, message bytes, JSON key order, and sci structured-decision remains unchanged and does not include functional fixes.
- Testing: The five retry-translator tests share a normal package import and do not forge packages or replace `sys.modules`. New modules/parent package identities and mock anomaly recovery checks have been added.

`fixtures/refactor_baseline.json` contains only synthetic text and the original 28 complete messages, member IDs, and legacy/Rust engine fingerprints. It is verified word-by-word using `test_refactor_baseline.py`. The baseline for the extended protocol branch is generated from the local `062eeafe` original prompt module, not the refactored output. Do not regenerate the baseline to pass the refactoring tests; legitimate semantic changes should be reviewed separately and the fingerprints and expectations updated.

This round has not modified the Rust ledger, request budget, checkpoint submission protocol, production provider settings, or template text. A reduction in the number of source code lines is not an acceptance criterion. Subsequent fallback facades, provider backward compatibility entry points, and snapshot global lifecycle will be organized separately.
## Offline Phased Timing (Zero Model Cost)

```bash
backend/.venv/bin/python tests/performance/pipeline/offline_profile.py --workers 1 8 --repeats 5
```

This reuses the synthetic IO fixture with 2 pages and 7 items, launches an independent process and a cold local cache each time, replaces the model transmission, runs the actual Python translation stage, page dumping, and checkpoint, and uses a real consumer to verify the output. Network access is disabled. In this case, `rust` is a mock executor client and does not run the Rust HTTP/database service or parse/translate `test1.pdf`.

The results are saved in separate `tmp/pipeline-benchmarks/offline-profile-*/report.json` files and include repeated samples and medians for preparation, continuous segments, policies, batch translation, result application, page writing, checkpoint, and repair entry points. `cProfile` only accounts for the main thread, and CPU usage for workers is not separately tracked. Inclusive rows overlap with each other and **cannot be added**. The process wall clock includes the startup, import, and profiler overhead. A missing timing indicates that it was not observed and is not filled in. Each round also preserves the synthetic output and local profile for debugging purposes. The script does not automatically overwrite existing reports.

This is used to identify local overhead and is not evidence of online model waiting time, cost, or concurrency acceleration ratio. Real Qwen comparisons still require separate approval for paid request budgets, a fixed input plan, and independent performance threshold determination.