> English translation of [docs/api/04-翻译/05-translate-stage-spec.md](../../../../../docs/api/04-翻译/05-translate-stage-spec.md). The Chinese original is authoritative.

# translate.stage.v1

`translate.stage.v1` is a stable internal contract for the Rust API to launch Python translation workers. External callers typically do not need to write this file directly, but understanding it is helpful for troubleshooting tasks.

## Execution Entry Point

The Rust code initiates the process with:

```bash
python -m retainpdf_pipeline.translate --spec <job_root>/specs/translate.spec.json
```

The Python executable is configured via the `PYTHON_BIN` setting and no longer falls back to older scripts.

## Spec Structure

```json
{
  "schema_version": "translate.stage.v1",
  "stage": "translate",
  "job": {
    "job_id": "20260616120000-abcdef",
    "job_root": "/data/jobs/20260616120000-abcdef",
    "workflow": "book"
  },
  "inputs": {
    "source_json": "/data/jobs/xxx/ocr/normalized/document.v1.json",
    "source_pdf": "/data/jobs/xxx/source/book.pdf",
    "layout_json": "/data/jobs/xxx/ocr/result.json"
  },
  "params": {
    "start_page": 0,
    "end_page": -1,
    "batch_size": 1,
    "workers": 100,
    "mode": "sci",
    "math_mode": "direct_typst",
    "skip_title_translation": false,
    "classify_batch_size": 12,
    "rule_profile_name": "general_sci",
    "custom_rules_text": "",
    "glossary_id": "",
    "glossary_name": "",
    "glossary_entries": [],
    "context_mode": "needed",
    "glossary_mode": "matched",
    "memory_mode": "matched",
    "model": "deepseek-flash",
    "base_url": "https://api.deepseek.com/v1",
    "credential_ref": "env:RETAIN_TRANSLATION_API_KEY",
    "preparation": "off",
    "reviewer_model": "",
    "reviewer_base_url": "",
    "reviewer_credential_ref": "",
    "tables": "keep"
  }
}
```

## Security Considerations

- API keys are not written directly in the spec.
- `credential_ref` points to a runtime environment variable.
- The Rust worker injects `RETAIN_TRANSLATION_API_KEY` at startup.
- If a reviewer key (`reviewer_api_key` or `reviewer_credential_ref`) is configured, `reviewer_credential_ref` should be set to `env:RETAIN_REVIEWER_API_KEY`, and the corresponding environment variable is injected when the worker starts. If not configured, it should be an empty string, causing the Python side to fall back to the translation model. When using the Rust model execution engine (`execution_connection`), neither of these key environment variables are injected.

## Table Translation Fields

- `tables`: `keep` / `translate`, default is `keep` (older specs did not have this key, so it defaults to `keep`). See "Translation Parameters" for the meaning. The `translation` section in `provider.stage.v1` also contains the same fields.
- `toc`: `agent` / `translate`, default is `agent` (as of 2026-11-25; older specs did not have this key, so it defaults to `agent`). See "Translation Parameters" for the meaning. The `translation` section in `provider.stage.v1` also contains the same fields.

## Pre-translation Preparation and Review Fields

- `preparation`: `off` / `artifacts_only` / `terms` / `terms+style`, default is `off`. See "Translation Parameters" for the meaning. The `translation` section in `provider.stage.v1` also contains the same fields.
- `reviewer_model`, `reviewer_base_url`: These are passed directly and are empty strings to fall back to `model` / `base_url`.

## Output

After a translation worker completes successfully, the following files are written:

- `translated/translation-manifest.json`
- `translated/term-base.v1.json`, `translated/style-guide.v1.json` (only when `preparation` is not `off`)
- Page-by-page translation payloads
- `artifacts/translation_diagnostics.json`
- `artifacts/translation_debug_index.json`
- `artifacts/translation_review.json`
- `artifacts/translation_qa.v1.json`: Deterministic QA report (zero LLM cost, generates a report only). The environment variable `RETAIN_TRANSLATION_QA=0` disables it; if generation fails, only a log message is written, and the task is not affected. To re-run QA for existing tasks offline: `python backend/pipeline/devtools/run_translation_qa.py --job-root <job_dir> [--output <path>]`. The fields are defined in `backend/translation/retainpdf_translation/services/quality/qa/translation_qa.v1.schema.json`
- `artifacts/pipeline_summary.json` (since 2026-11-29 it has an extra `toc_upgrade`: the result of re-splitting the table of contents, see below)

### Re-splitting the table of contents on retranslation (2026-11-29)

When `inputs.source_json` points at another job's normalized document (a retranslation reusing the old job's OCR), the table of contents in it has not yet been split into entries under the current rules
(a single `table_of_contents` block, or the old splitting from 11-25 to 11-28 where entries have no `toc_entry_title_lines`), and `source_pdf` is present,
the worker re-splits it from the original PDF's text layer and writes the result into **this job's**:

- `ocr/normalized/document.v1.json`: the re-split document, with `derived.toc_upgrade` recording `{from, split, legacy_groups, legacy_resplit}`;
- `ocr/normalized/document.v1.report.json`: the report, refreshed from the re-split document;
- `md/images/`: hard links to the original job's OCR images (copied when across disks); left alone if this job already has them;
- `ocr/normalized/toc-upgrade.v1.json`: the marker (`from`, `from_sha256`, `document`, `split`, `at`), written last.

This translation run (TOC agent, context recognition) reads the re-split document throughout; stdout prints `normalized document json:` and `normalization report json:` right at the start,
pointing at these two files (Rust updates the job record from them, and the reader page, live translation and export match translations by the re-split block IDs). When the render spec's `source_json` still points at the original document
(render preparation starts at the same time as translation), rendering switches to this job's copy if the marker's `from` matches. The original job's files are not touched; if nothing was split out, nothing is written;
no re-split happens when the document already lives in this job, is translated along with the OCR, or the translation directory already has checkpoints for pages translated from the original document; jobs that only re-typeset do not run the translation stage and keep using the original document.