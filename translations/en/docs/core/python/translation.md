> English translation of [docs/core/python/translation.md](../../../../../docs/core/python/translation.md). The Chinese original is authoritative.

# Translation Layer Description

This document describes the stable boundaries, directory responsibilities, and troubleshooting entry points of the current Python translation layer. It describes the main contract and does not document temporary migration processes.

## Location and Responsibilities

The translation layer is an independent package, `retainpdf-translation` (imported as `retainpdf_translation`), and is alongside the pipeline, formula, and base packages:

```text
backend/translation/retainpdf_translation/
```

The `backend/pipeline/retainpdf_pipeline/translate/` directory contains only the worker shell (`__main__.py`, `entrypoints/`, `translation_stage.py`): Rust is still started using `python -m retainpdf_pipeline.translate --spec ...`, the shell reads the spec, creates the job directory, and then calls the `retainpdf_translation.public` module. The translation package only depends on `retainpdf_base` and `retainpdf_math`, and does not import the pipeline. Translation tests are still located in `backend/pipeline/devtools/tests/translation`.

Starting November 20, 2026, the translation package will be split into a base package and two engines ([proposal](../../ops/planning/translation-package/20261120-Split%20the%20Translation%20Package%20into%20a%20Base%20Layer%20and%20Two%20Engines.md)):

| Package | Directory | Responsibilities |
|---|---|---|
| `retainpdf-translation` (Base) | `backend/translation/retainpdf_translation/` | Reading documents, handling paragraphs, page strategies, backfilling, breakpoints, checklists, quality control, request layer, prompts, usage; execution entry points and engine registry (`workflow/engines.py`) |
| `retainpdf-translation-classic` (Classic Translation Engine, `translation.engine=legacy`) | `backend/translation-classic/retainpdf_translation_classic/` | Batch translation, streaming translation following OCR, handling garbled text, fallback mechanisms, pre-translation preparation, proofreading, editorial department, task memory, result caching |
| `retainpdf-table-agent` (Table Agent, split from the classic translation engine on November 25, 2026) | `backend/table-agent`: Core: `retainpdf_table_agent` (uses only standard library), connector: `retainpdf_table_agent_engine` (depends on the base package) | Table translation: one loop per table, cell-by-cell verification, preserving the original text for the entire table; the pipeline directly calls the table translation stage |
| `retainpdf-toc-agent` (Table of Contents Agent, November 25, 2026) | `backend/toc-agent`: Core: `retainpdf_toc_agent` (uses only standard library), connector: `retainpdf_toc_agent_engine` (depends on the base package) | Table of Contents translation: translating the entire table of contents at once, checking each item, matching the translated name to the corresponding title in the main text; when `translation.toc=agent`, it runs in parallel with the classic translation, and the result is passed to the engine (base package `workflow/fixed_translations.py`) as a fixed translation |
| Agent Engines (`translation.engine=agent`) | `backend/translation-agent`: Core: `retainpdf_translation_agent` (uses only standard library), connector: `retainpdf_translation_agent_engine` (depends on the base package) | Reading, translating by section, proofreading |

The directory structure of the classic translation package is the same as the base package (the directories mentioned in "Directory Structure" below are partially located in both packages), and it depends on the base package, which does not import it.

It is only responsible for transforming standardized OCR documents into renderable translation outputs:

```text
document.v1.json
-> per-page translation payload
-> translation-manifest.json
-> translation diagnostics/debug index
```

The translation layer is not responsible for:

- Calling the OCR provider, downloading the provider zip file, or parsing the provider raw JSON.
- Modifying the source PDF, removing English text, generating Typst overlays, or writing the final PDF.
- Directly handling HTTP requests for the Rust API or the job state machine.

The stable upstream input is `ocr/normalized/document.v1.json`. The stable downstream output is `translated/translation-manifest.json` plus per-page JSON payloads.

## Main Entry Points

External systems and stage workers should not directly reference internal translation modules. Instead, use the following entry points:

- `python -m retainpdf_pipeline.translate --spec <job_root>/specs/translate.spec.json`
  `translate.stage.v1` worker, requires `--spec <job_root>/specs/translate.spec.json`.
- `python -m retainpdf_pipeline.translate.entrypoints.domain_prewarm --spec <job_root>/specs/domain-prewarm.spec.json`
  An auxiliary process that performs domain recognition during OCR (`domain_prewarm.stage.v1`, not a task stage): After submitting OCR, Rust starts it (only for academic mode and tasks that use Python requests). It only reads the text layer of the first two pages of the source PDF and stores the results in a shared domain cache for each task. When the translation stage starts, it "hits the shared cache." Tasks with selected pages are not started (November 26, 2026): It reads the entire uploaded file, and the translation stage reads the sub-PDF. The text preview is different, and the cache may not match. It does not change the task status or write event streams. If it fails or does not receive a response, it only asks the translation stage. Logs are in `logs/domain-prewarm.log`.
- `retainpdf-pipeline translate-from-ocr --spec <job_root>/specs/book.spec.json`
  One of the entry points for continuing translation and rendering after provider/normalize (the top-level shim has been removed, only the package's internal entry point `backend/pipeline/retainpdf_pipeline/translate/entrypoints/from_ocr_pipeline.py` and the console subcommand are available, only compatible with desktop footnotes).
- `backend/translation/retainpdf_translation/public`
  The public interface of the translation package; the worker shell `backend/pipeline/retainpdf_pipeline/translate/translation_stage.py` enters the translation execution through here.

Rust always uses the configured `PYTHON_BIN` to start the above module entry points, and does not fall back to older scripts.
`retainpdf-pipeline translate-only` can still be used to manually call the same translation stage.

The `start_page` / `end_page` in the current stage spec are 0-based page numbers. `end_page=0` means that only the first page is processed and should not be treated as an unset value.

## Directory Structure

The top-level directories are divided by responsibility:

| Directory | Responsibilities |
|---|---|
| `workflow/` | Translation process orchestration: loading inputs, generating execution plans, running continuations/policies/batches, writing manifests and summaries. |
| `ocr/` | Only reads `document.v1.json`, extracts translatable blocks, and projects them into translation payload items. |
| `payload/` | Payload protocol, templates, formula protection, result backfilling, manifest writing. |
| `policy/` | Whether to translate, technical block hints, main text filtering, mode configuration. |
| `context/` | Translation context, neighboring windows, execution context models. |
| `continuation/` | Candidate for continuous paragraphs on the same page/across pages, rules, and reviews. |
| `orchestration/` | Translation unit, layout zone, document-level orchestration metadata. |
| `batching/` | Collecting pending items, deduplication, fast path, batch splitting, concurrent queue entry point. |
| `results/` | Applying translation results, expanding repeated items, updating job memory, periodically flushing to disk. |
| `llm/` | Provider runtime, prompt protocol, caching, response parsing, retry, and validation. |
| `memory/` | Candidate for job-level terminology/abbreviations/stable translations, filtering, summarization, and persistence. |
| `terms/` | Terminology normalization, prompt injection, and terminology hit statistics. |
| `diagnostics/` | Translation diagnostics, debug index, item-level location information. |
| `classification/` | Suspicious block classification in `precise` mode. |
| `fast_path/` | Keep-origin fast path for items that clearly do not require model translation. |
| `postprocess/` | Lightweight post-translation fixes, such as garbled text reconstruction. |

The compatibility shim for the historical path `backend/scripts/runtime/pipeline/book_translation_*.py` has been removed. New code should not depend on `runtime.pipeline.book_translation_*`.

## Data Contracts

### Input

The translation layer only consumes the formal fields of `document.v1` by default:

- `geometry`
- `content`
- `layout_role`
- `semantic_role`
- `structure_role`
- `policy`
- `provenance`

The whitelist for the main text is:

```text
content.kind == "text"
policy.translate == true
```

Whether to enter the translation process should be explicitly determined by the normalize/adapter stage. The translation layer no longer guesses at main text from provider raw fields, the old `sub_type`, or `metadata`.

### Output

The translation output is fixed as:

```text
translated/
  translation-manifest.json
  page-001.json
  page-002.json
  ...
artifacts/
  translation_diagnostics.json
  translation_debug_index.json
```

The filename for each page does not include the model name (`default_page_translation_name` in `workflow/legacy/page_translation.py`). Before October 30, 2026, it was `page-001-deepseek.json`;
The directory for old tasks can still be read (the reading side only recognizes the path registered in `translation-manifest.json`), for tasks that start before the upgrade and run after the upgrade, the existing old file names will be used for the page with the old name (`page_translation_path`), and there will not be two files for the same page.

Formal fields are placed at the top level of each page payload, for example:

- `block_kind`
- `layout_role`
- `semantic_role`
- `structure_role`
- `policy_translate`
- `asset_id`
- `reading_order`
- `raw_block_type`
- `normalized_sub_type`

`metadata` is only used for debugging, provider tracing, and a small amount of bridging information, and is not a formal semantic entry point for new logic.

## Execution Flow

The main process can be simplified as:

```text
load document.v1
-> extract text items
-> ensure page payload templates
-> initial continuation pass
-> optional continuation review
-> page policy/classification
-> finalize orchestration metadata
-> annotate context windows
-> collect pending translation units
-> dedupe / fast path / queue split
-> LLM translate with cache/retry/validation
-> apply results and flush pages
-> garbled reconstruction
-> write manifest, diagnostics, debug index
```

The batch execution has been separated from the old runtime pipeline:

- `batching/` determines which items enter which queues.
- `workflow/batch_runner.py` executes batches serially or in parallel.
- `results/` is responsible for backfilling and flushing.

### Streaming Translation (`ocr_stream_dir`, November 31, 2026)

When the spec for the translation stage includes `inputs.ocr_stream_dir` (the `ocr/` directory for the task), it does not wait for the OCR process to complete: each time the OCR (GLM-OCR; Paddle's official cloud service performs parallel submissions per sheet, November 1, 2026) completes a sheet, the previous pages are published to `ocr/stream/` (contract `retainpdf_base/ocr_stream.py`), and `workflow/streaming_flow.py` follows the rounds. Each round: new pages are read in →
**Monitors** recalculate cross-paragraph and cross-page stitching for all known pages (the reviewed stitching is recorded in `review_memo` and will not be resubmitted) → page policies, context windows →
translate the blocks that can be translated in this round: only the last block that can be connected to the next page of the latest page is reserved (along with its stitching group), and it is only translated when the next page arrives and the stitching is determined, so it will not translate half a sentence and then re-translate. After the OCR is complete, the entire round is translated without reservation, and then the same finishing steps as translating the entire book are performed (`book_flow.finish_book_translation`).

- Breakpoint: The normalized document changes with each round, and the fingerprint recognizes the original PDF's SHA256; new pages are not considered "already completed blocks that have become pending for translation."
- Tasks with selected pages (`ocr.page_ranges`) will not go through this process (Rust `ocr_streams_pages`, November 26, 2026): The original PDF in the spec is the entire uploaded file, and it does not match the OCR document based on sub-PDF page segmentation. If you have gone through this path before, the breakpoint fingerprint left behind is the hash of the entire uploaded file. Afterwards, it is always translation based on sub-PDF, so it cannot be connected. The first retry will start from the beginning (the table and page labels in that breakpoint were originally made based on the wrong page).
- For agent engines and tasks with pre-translation preparation enabled: the entire book will be translated after the OCR is complete ( `execution._wait_for_whole_document_if_needed`).
- If OCR fails (the checklist has `failed=true`), the process waits for one side to throw `OcrStreamFailed`. The stage duration is accumulated per round in the logs.
- When rerunning the streaming OCR for the same task (November 26, 2026, state management Z5 / S46), the `seq` in the checklist continues from the old checklist (the `OcrStreamWriter` reads the old checklist when it starts), the side that reads only recognizes the new version it has seen; the old checklist is cleared if it is `failed`. The Rust process also clears once before starting the OCR and translation (the temporary filename in `ocr_stream.rs` is different each time, previously fixed as `.manifest.json.tmp`). The current execution path does not encounter this situation (the parent task's attempt is created in the translation stage when streaming, so it will not be re-run), but it is reserved for "re-running OCR in place" in the future.

### Translation Engine Agent (`translation.engine=agent`)

Starting October 30, 2026, it can be selected in the task, but by default it still uses the above process (`legacy`). The branch is in `workflow/execution_runner.py`: `legacy` uses the `book_flow.translate_book_with_global_continuations` of the classic translation package, and `agent` uses the connector `retainpdf_translation_agent_engine/agent_flow.py`'s `translate_book_with_agent` (both are loaded through `workflow/engines.py`). The two share the first half `book_flow.prepare_book_payloads` (up to "annotate context windows") and the subsequent checklist, quality control, and breakpoint cleanup.

The actions performed by `agent_flow.py` are:

- Each template record is translated using a translation agent package (`backend/translation-agent`). The `PageInput` includes: the `sub_type` is changed to the agent's block classification, and inline formulas are written directly using `$…$` (with `math_mode` forced to `direct_typst`). Footnotes are represented using `{{fn:40}}` instead of the original `$ ^{40} $`, which is converted back to the original format when writing back.
- `__cg__`: Continuous sections are placed in the header of the first page, and the second half of cross-page sections are also translated on that page. Continuous sections within the agent are translated as a single block. Validation, re-translation, proofreading, and rejection of the original text are all treated as complete segments. Before submitting, the text is split back into individual blocks according to the original ratio (using `units.py`). Each section is either entirely translated or entirely returned to the original.
- `DocumentRun`: The entire document is translated page by page: first, a complete read-through is performed, and each page is proofread (`read_first=True`, `review=True`). The state and requests are cached under the `agent/` directory in the translation manifest. If the block ID, original text, model, or agent version changes, the cache is cleared and the process is restarted. Fingerprints (in `checkpoint/identity.py`) now include the engine and agent versions. The `legacy` fingerprints remain unchanged.
- After each page is processed (`on_page` callback): Individual blocks are written back using `apply_revised_member_text`, and continuous sections are rebuilt as a complete unit using `apply_revised_unit_text` (similar to re-translating the entire section). The data is saved, `checkpoint.update("translating", …)` (real-time translation continues), and the progress of `translation_batches` is tracked (based on blocks). Each request that is actually sent generates a row in the usage log.
- The translation method for titles and book names is defined by the reader (`reader.py`). Identical titles in the original text are only asked once. The book title (`document.title`) is translated separately and stored as `book_title`. Titles are treated the same way as book names, and short blocks that are identical to the original text and the defined title (e.g., the capitalized book title, subtitle, and chapter name on the title page, which are recognized as body text) are translated using the same translation (2026-11-20).
- Before submitting to the agent, blocks that should not be translated are marked as "keep original" (`final_status=kept_origin`, which does not count as "not translated"). This includes: header text recognized by OCR (`skip_running_header`), indexes at the end of the book (`skip_back_matter_index`), and blocks that should not be translated (defined by the user in 2026-11-20) – only blocks with citations ("35. Brown-Saracino 2014, 43.", `skip_citation_only`). Formulas, code, subscripts, and URLs are removed before checking if a block contains any English words (pure numbers, symbols, URLs, code, and entire formulas are excluded). Blocks containing only English words are considered prose.
- Once marked, the data is saved immediately (including pages that are entirely kept as the original). The rules for this are defined in the agent's core in `checks.nothing_to_translate`. Books that have already been translated can be reclassified using `python -m retainpdf_translation_agent_engine.reclassify <task directory> [--apply]`, which will reclassify failed blocks according to the same rule without re-translation. The `--apply` flag uses the revision submission entry (`workflow/revision.py`'s `commit_item_maintenance`): it holds a lock on the checkpoint, saves the page file, checkpoint page hash and snapshot, and revision log (one entry per block with `source=maintenance`) together. If a checkpoint has not been submitted, the process is rejected (2026-11-26). Previously, the page file was directly modified, which caused the rendering to fail if the checkpoint hash could not be read. Subsequent revisions would be reverted to the snapshot. Originally, only translated blocks were checked for quality. Failed and "keep original" blocks were not included in `qa_violations`. These labels are registered in `core/payload/parts/policy_state.py::ENGINE_KEEP_ORIGIN_LABELS`, and are similar to `reset_policy_state` for page policies and `skip_model_keep_origin` for model definitions. They prevent the status from being changed back to "to be translated" (`final_status=kept_origin` and `should_translate=False`). Previously, changing the status to "to be translated" would trigger a `regressed` error, causing the process to fail repeatedly. Page policies have their own skip rules (for titles, references, etc.) that are re-evaluated during re-translation. New labels for keeping the original text are added to the engine and are checked by `test_agent_flow.py`.
- Blocks that the agent returns with `fallback_source` are marked with `mark_translation_failed_policy_state` and a dead-letter diagnosis (`fallback_to=dead_letter_queue`, `degradation_reason=agent_fallback_source`), and do not block the release process.
- If the quota is exhausted, the API key is incorrect, or there is continuous throttling (agent's `StopRun`): An `AgentRunStopped` exception is raised, the process fails, the progress is preserved, and the process resumes from the checkpoint upon retry. Cached requests are not charged.
- The model requests use `make_http_transport(task's API key, url=base_url + "/messages")` and do not read the server's `ANTHROPIC_API_KEY`.
- In `execute_translation_request`, `math_mode=direct_typst` and `preparation=off` are enforced for the agent. When writing the rendering spec in Rust, `preparation` is turned off for the rendering phase after the agent translates the text (manual fine-tuning is still enabled).
- The initial translation, re-translation, and revised drafts are submitted as plain text (each block starts with `@@ block number`, starting in 2026-10-31). Blocks that are not submitted in the correct format or are truncated (`stop_reason` is `max_tokens` or `model_context_window_exceeded`; answers from OpenAI are replaced with `max_tokens` if truncated or filtered, 2026-11-23) are treated as not submitted and will be re-translated. The initial translation, proofreading, and quality assurance processes still use the tools. Array fields that are written as a single JSON string are parsed if possible, and otherwise are treated as empty.

Testing: `backend/pipeline/devtools/tests/translation/test_agent_flow.py` (tests the entire flow with a mock model, dead-letter handling, process interruption, and continuous section writing).

### Handling Blocks that Span Multiple Sections: The Model Translates the Entire Section, the Program Splits it into Individual Blocks

Continuous sections and abstract sections (`cg-*` and `abstract:*`) that span columns or pages are treated as a single translation unit (`__cg__:…`):

1. **Concatenate Original Text**: The original text of the members is concatenated into a single segment in reading order (`core/payload/parts/units.py::join_member_sources`).
   Hyphens at the end of columns are appended directly. If OCR completes half a word at the end of the previous block and leaves the other half at the beginning of the next block (e.g., "calculations." + "tions in…"), the partial word and the extra period are removed.
   If an independent formula block is inserted between two blocks (e.g., "… the x component is [formula], the remaining components are similar…"), the formula's original text `$$ … $$` is placed on a separate line between the two blocks (`core/payload/parts/formula_gaps.py`, only in `direct_typst` mode; the member is tagged with `translation_unit_formula_before`).
   If the request contains `$$` in the original text, a message is displayed to indicate that the original formatting is preserved in place without modification, re-arrangement, or conversion to inline formatting.
2. **Translation**: The model translates the entire section without knowing or being responsible for the boundaries of the blocks.
3. **Splitting into Individual Blocks**: `core/payload/parts/group_split.py::split_group_protected_translation` first splits the section at the inserted formula (the formula is treated as a separate block on the page and is removed), removes the independent formula, and then splits the remaining section based on the length ratio of the original text of each member. The split points prioritize sentence endings and punctuation marks after sentences, ensuring that the next block does not start with a punctuation mark. Punctuation marks immediately following a sentence (e.g., "。$^{55}$") are moved to the previous sentence. Formulas (`$…$`, `$$…$$`, `<f1-abc/>`, `[[FORMULA_n]]`) cannot be split. If the original text does not contain `$$` but the translation is written as an independent formula, it is converted back to inline `$…$`. In `direct_typst` mode, if `$` is not balanced, the entire section is placed in the first block without splitting. This behavior is the same in the agent engine (`translation-agent`'s `units.py` and `breaks.py`).
   Only blocks that should be translated are split: If a group contains blocks that should not be translated (`should_translate=False`), those blocks are not translated, and the translated text previously assigned to that section is discarded, resulting in a missing portion of the translation (`core/payload/parts/apply.py::apply_group_translated_entry`, 2026-11-26).

During re-translation, existing translations are not modified (`core/payload/translations.py::migrate_translations`, 2026-11-26). If `$` is not balanced or the translated section is in the form of a model's JSON shell, only a single line of log `translation load: … keeps N suspect translations as is` is written without clearing the fields or writing back to disk. Previously, 6 translated text fields were cleared and written to disk. Agent-approved translations, such as `echo $HOME`, are also erased, and the block is reverted to a pending state, triggering a `regressed` error for the checkpoint. The judgment of whether `$` is balanced is only made once by `retainpdf_math.spans.has_balanced_inline_math_delimiters` (inline code `$` and `\$` are not counted). The classic quality check, request cache, and page read log share the same implementation. The agent core only allows the use of standard libraries, and `checks.dollars_balanced` is a sample implementation. `test_dollar_balance.py` ensures consistency on both sides and prevents inline code from being split.

During re-translation, the groups are re-grouped (`core/orchestration/units.py::keep_translated_blocks_out_of_mixed_groups`, 2026-11-26). Units where members were previously translated together and are now in a new group are kept together. Blocks that cannot be re-integrated into the original unit are moved to a separate group, and the translation of the unit is replaced with the translation of that specific block. If the translation of that specific block is empty, it is still considered translated (the content is in another member's translation), and the checkpoint guard will report a `regressed` error.

The model should not return the translated text by the original section boundaries: In English, a sentence may be split across columns, or the word order may not match in Chinese (e.g., placement of adverbs before the verb, or compound words being split). The model might move half a sentence across the column boundary into the previous translated section, and return the second half of the sentence as is. This can make it difficult to detect the error through a complete check.

### Prompt Structure for Per-Segment Requests

The user message for per-segment requests (re-translation of failed batches, continuous sections, and long sections) follows a fixed order (`llm/shared/prompt_protocols.py::direct_typst_single_user_prompt` / `plain_text_single_user_prompt`):

```text
Task Instructions
[Beginning of Previous Text (for understanding only, do not translate into output)]…[End of Previous Text]
[Beginning of Subsequent Text (for understanding only, do not translate into output)]…[End of Subsequent Text]
[Beginning of Original Text]…[End of Original Text]
Notes on this section of the original text (formula delimiters, terminology, structure, style, continuity, and how to handle incomplete sentences)
Now, directly output the translation of [Original Text]… (last line)
```

The response requirement must be the last line, and no additional context should follow the original text. In the past, the response requirement was sometimes placed in the middle or followed by "Subsequent Context: …", which caused the model to automatically add a "Translation:" and write the translation.
Avoid using post-processing to remove labels. If a label appears in the model's output, check where the space was left in the prompt.

Only these two functions need to be changed to prevent translation cache invalidation: the `prompt_hash` in the cache key only updates `prompts/*.txt`.

## Credentials and Page Range

API keys are not written to the stage spec. The spec only contains:

```json
"credential_ref": "env:RETAIN_TRANSLATION_API_KEY"
```

The actual key is injected from the environment variable at runtime.

The page range field is a closed interval with a 0-based index:

- `start_page=0, end_page=0`: Process only the first page.
- `start_page=0, end_page=-1`: Process from the first page to the last page.

The stage spec loader must preserve the valid `0` and cannot use `value or default` to parse page numbers.

## Debugging Entry Points

When troubleshooting translation issues for a specific job, first check:

```text
data/jobs/<job_id>/translated/translation-manifest.json
data/jobs/<job_id>/artifacts/translation_diagnostics.json
data/jobs/<job_id>/artifacts/translation_debug_index.json
data/jobs/<job_id>/logs/pipeline_events.jsonl
```

To determine why an item was not translated, downgraded, or kept as the original, follow these steps:

1. Find the item in `translation_debug_index.json`.
2. Check the `route_path`, `output_mode_path`, `error_trace`, and `fallback_to` in `translation_diagnostics`.
3. To reproduce the issue, use the existing replay/debug tools instead of modifying the payload manually.

## Verification Commands

After making changes to the translation layer, run at least:

```bash
uv run --project backend python -m compileall -q backend/translation/retainpdf_translation backend/pipeline/retainpdf_pipeline/translate
uv run --project backend python -m pytest backend/translation/tests -q
PYTHONPATH=backend/pipeline uv run --project backend python -m pytest backend/pipeline/devtools/tests/translation -q
PYTHONPATH=backend/pipeline uv run --project backend python backend/pipeline/devtools/check_pipeline_architecture.py
```

If you have modified the stage spec, page range, or provider-backed workflow, also run:

```bash
PYTHONPATH=backend/pipeline uv run --project backend python -m pytest backend/pipeline/devtools/tests/document_schema/test_normalize_stage_spec.py -q
PYTHONPATH=backend/pipeline uv run --project backend python -m pytest backend/pipeline/devtools/tests/test_stage_spec_contract.py -q
```

You can manually run `check_stage_specs_contract.py` with a real job directory:

```bash
PYTHONPATH=backend/pipeline uv run --project backend python backend/pipeline/devtools/check_stage_specs_contract.py data/jobs --strict
```

Note the `--strict` flag: Without it, the script will return 0 without checking any spec (a clean checkout and CI environment have an empty `data/jobs` directory). The pytest command in CI runs the command above, which uses a golden job directory (`tests/fixtures/golden-jobs/chem-6ada81-10p`) as input and additionally asserts that the set of params keys written by Rust is identical to the set of fields in the Python loader.

## Boundary Rules

The translation layer is not allowed to have reverse dependencies on:

- `render`
- provider-specific raw structures
- `runtime.pipeline.book_translation_*`

New code should be placed in existing directory structures. The architectural boundary is defined by:

```text
backend/pipeline/devtools/check_pipeline_architecture.py
```