> English translation of [backend/pipeline/devtools/README.md](../../../../../backend/pipeline/devtools/README.md). The Chinese original is authoritative.

# Devtools

The `devtools/` directory contains local diagnostics, migration helpers, probes, and other scripts that are useful during RetainPDF development but are not part of the production pipeline.

## OCR Classifier Viewer

`devtools/ocr_viewer/`: An offline viewer for RetainPDF's block classification draft, a two-page complex PDF document with predefined answers for each classification, and visualizations of these classifications.
See the usage instructions in [ocr_viewer/README.md](ocr_viewer/README.md).

## Translation Agent Test System

`devtools/agent_lab/`: This system sends an entire page to the translation agent, performs block-by-block verification, and generates an offline report (overlaying the translated text on the original page and highlighting blocks that could not be translated).
See the usage instructions in [agent_lab/README.md](agent_lab/README.md).

## Offline Translation Regression Testing

From the repository root (using the selected Python environment):

```bash
.venv/bin/python backend/pipeline/devtools/run_translation_tests.py
.venv/bin/python backend/pipeline/devtools/run_translation_tests.py --reverse
.venv/bin/python backend/pipeline/devtools/run_translation_tests.py --suite benchmarks
```

By default, the tests include the runner's own regression tests and all translation and benchmark tests, including concurrency, checkpoint recovery, full-message golden fixtures, and production-entry fake transport contracts. The `--reverse` flag reverses the order of files, not individual tests. The `--collect-only` flag lists coverage information without executing the tests. The runner has a 300-second timeout and propagates pytest's exit status.

This is a curated offline test entry point, not a network sandbox. Tests must replace external services, and subprocess probes must install their own network security measures. It does not inherit provider keys, proxies, executor capabilities, or pytest startup options. Only OS/runtime essentials and `TYPST_BIN` are retained; the runner creates a temporary `OUTPUT_ROOT` for default translation/domain/render caches and removes it upon exit, including test failures and timeouts. Direct `pytest` calls bypass this runner-level isolation, so individual tests must still scope their own external dependencies. The runner does not launch `live_smoke.py` or promptfoo. Live evaluations require separate explicit authorization. The main `Tests` workflow runs the complete devtools suite in complementary non-Typst and Typst selections, then runs this entry point with `--suite benchmarks`. The translation tests and architecture gates are already covered by the devtools suite. The manual `Translation Offline Order Check` workflow runs the full translation suite in reverse file order. Neither workflow requests provider secrets or launches a live evaluation. The CI system installs Typst 0.15.1 for the real formula compilation regression; locally install Typst or set `TYPST_BIN` to its executable.

Keep these layers separate: component tests locate individual rules; static golden fixtures lock complete messages and identities; capture replay checks saved-input integrity; production-entry fake transport checks routing and repair budgets. Never automatically refresh golden expectations to make a refactor pass.

### Public Translation IO Contracts

`tests/performance/pipeline/tests/test_translation_io_{success,failure,recovery}.py` tests the `translate_book_pipeline` against a two-page synthetic normalized document. Only model transports are replaced; the final files are read by the real rendering consumer. The harness rejects unknown model protocols and never uses real provider credentials. The success test covers legacy/Rust, workers 1/8, single items, a formula, a URL skip, and a cross-page group. Page selection uses independent pages without group hints. Domain/glossary configuration is not part of this fixture.

`test_translation_io_batch.py` tests the ordinary tagged multi-item protocol on the second page with a batch size of 8. The page-leading continuation fragment runs as a single item; the two independent paragraphs must share one initial request. Replies are reversed, and separate cases inject one missing ID or a conflicting duplicate ID into only the first batch reply. Subsequent replies are valid. Both transports retain validated members and repair only missing or invalid IDs. Duplicate IDs are discarded rather than resolved by "first/last-write wins." Rust repairs retain the original unit identity and primary/repair request budget. Assertions check both consumer-visible artifacts and per-member request counts.

`test_translation_io_page_scope.py` retains provider cross-page hints while selecting only one page for both transports. Requests, renderer output, and unit members must remain within the selected page; the fixture does not authorize expanding translation to an unselected page.

`test_translation_io_exhaustion.py` verifies Rust batch exhaustion without a success manifest, then fresh-process resume without re-requesting committed items. Its legacy case covers all six requests, including the agent-repair and final recovery protocols. Exhausted items remain failed and translatable, with source and dead-letter diagnostics preserved; they block complete-manifest publication. A fresh-process retry must translate the failed item and publish a clean result. Intentional formula/code/URL policy skips remain distinct from failed recovery.

`test_translation_io_concurrent_failure.py` repeats the two-worker failure case three times. Both fake model requests enter before one fails; the other returns success only after observing the real failure latch. The test checks persisted page hashes, the absence of a success manifest, and fresh-process resume without re-requesting the committed success. No production failure state is injected.

### Cache, Flush, and Publication Boundaries

- Unit cache keys include normalized prompt context and an explicit cache-key version. Old cache entries are left on disk but are not reused under the new identity; existing document outputs are not rewritten.
- The concurrent result consumer checks for pending writes during queue timeouts, not just when another result arrives. The flush interval is still subject to the result-queue polling interval and filesystem latency, not a hard real-time guarantee. Sequential execution remains unchanged.
- Checkpoint-backed renderer input must represent a completed, consistent publication. Historical manifest-only output remains supported; this does not automatically migrate old completed jobs or create a second publication schema. If a checkpoint exists but lacks valid page hashes, reading is rejected rather than downgraded to unchecked manifest-only compatibility; files remain intact.

### Persistence and Measurement Boundaries

- The garbled reconstruction application reports `applied`, `rejected`, or `no_result`. Only `applied` increments the reconstructed candidate/unit count; this is not a count of individual cross-page members. Rejected output still dirties its diagnostic pages, even when the stage has zero successful repairs. Candidate selection, quality validation, and model request budgets remain unchanged.
- `save_pages` defaults to writing the supplied payload without changing unit metadata. Initial preparation and repair stages explicitly refresh units where required; the explicit `refresh_units=True` compatibility option remains. Garbled reconstruction unions its original dirty pages with every page actually changed by the subsequent unit refresh, so changed cross-page peers are saved. This tracking takes a deep copy only when reconstruction reports dirty pages; it does not change checkpoint ordering or the selected-page scope.
- Sequential and parallel `apply_elapsed_ms` measure only the applier. Model latency, waiting, and file flush are excluded. Failed runs record available apply/flush/tail statistics and close phase timing while preserving the error; they do not emit the successful batch-completion event.
- `applied_batches` remains a count of result batches handed to the applier, including empty failure mappings in the concurrent path, not a successful translation count. Use output item statuses to establish completed work.
- `compare_optimization.py` validates the manifest and pages through the real rendering consumer. Invalid baseline/candidate artifacts produce an explicit rejected JSON comparison; stale files outside the manifest are not compared. Fixed-dispatch comparisons additionally require source/config/cache-policy evidence, a verified private dispatch capture, and matching executor profiles. Missing evidence rejects comparability rather than assuming equal inputs. Provider cache warmth and runtime scheduling are not controlled by these checks; a passing single-run comparison is not causal proof of a speedup.

Recovery repeats real checkpoint interruption and fresh-process resume three times, verifying that committed translations are not requested again and the skipped URL `p001-b002` remains completed. Policy reset preserves completed model/fast-path keep-origin results; checkpoint regression guards remain unchanged. Rust bounded failure and legacy repair-success are covered. The earlier legacy exhaustion timeout was caused by an unsupported agent-repair protocol in the fake transport; this is now recognized. Legacy exhaustion and fresh-process recovery are now covered without changing retry counts or sleeps; the earlier timeout is not evidence that the normal retry chain takes over 30 seconds.

### Execution Ownership and Refactoring Guards

- The garbled reconstruction process prepares the cleaned text and a quality assessment without modifying page elements. The application uses this assessment directly, without requiring another model request or quality review, and reports the pages that were processed (including those rejected for diagnostic purposes) for persistence. The original functionality that only provides the outcome is maintained; candidate budgets, group application, and request scheduling remain unchanged.
- The placeholder syntax and text helpers are located in `retainpdf_translation/core/placeholder_tokens.py` and have dependencies only on the standard library. Policy and formula protection utilize this module; the previous LLM validation module remains a compatibility export of the same objects. The two policy-to-LLM frozen import exceptions have been removed.
- The standard `execute_translation_request` function acquires the output lease before the plan preparation phase, which opens the request journal or infers the domain context. The checkpoint initialization process borrows this lease after the complete plan is available; a "copied-resume" rejection must reuse this lease rather than acquiring it recursively. Journal cleanup is performed on both success and failure, and cleanup errors should not mask the original execution error. This refers to output-directory exclusion, not global model deduplication across different jobs or output directories.
- The prompt context snapshots the values previously read through `raw_item`. Existing plan/item reference identities remain unchanged; this is not a deep, immutable rewrite of every context field, nor is it a disk schema migration.
- The parallel pool construction is purely a helper function. The prepared plan selects the queue strategy, while executor failure checks, the tail-retry policy, and the single consumer's apply/flush/checkpoint sequence remain within their existing execution boundaries. No additional background page writer is introduced.
- Fine-grained layer mapping and field-writer detector regression tests are part of the offline translation gate. Historical cross-layer dependencies are frozen by exact file/module pairs, not blanket directory permissions. Static writer checks cover literal-key mutation forms; dynamic keys/aliases do not constitute a complete object-level proof of exclusive mutation ownership.

## Code Size

Run the repository code counter from the project root:

```bash
python backend/pipeline/devtools/count_code.py
```

Useful options:

- `--json` prints the same totals in JSON format.
- `--all` relaxes the default source and directory filters while still skipping `.git`, binary files, and files larger than 2 MiB.

The default scan skips obvious dependencies, caches, build outputs, temporary data, and job data such as `node_modules/`, `target/`, `dist/`, `build/`, `__pycache__/`, `.venv/`, `data/jobs/`, and `tmp/`.

## Render Engine Comparison (`render_compare/`)

This section renders sample jobs using `render.engine = typst` and `rpr` on copies (with refinement disabled, LLM credentials cleared, and original job directories hash-checked before and after), and generates side-by-side PNG images, a metrics table (`report/metrics.md` + `metrics.json`), line-count agreement, and the most divergent blocks with crops. Sample jobs and variants are located in `render_compare/cases.json`. From the repository root:

```bash
UV_PROJECT_ENVIRONMENT=$HOME/Code/retain-pdf/backend/.venv \
  uv run --no-sync --project backend python backend/pipeline/devtools/render_compare/render_compare.py \
  --workdir <scratch dir> [--cases quantum-chem] [--report-only] [--all-pages]
```

This requires `backend/rendering-engine/node_modules` (`npm ci --omit=dev --ignore-scripts`), Node ≥ 22.8, and Typst installed and on the PATH.