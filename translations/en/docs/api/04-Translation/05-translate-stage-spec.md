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
- `artifacts/pipeline_summary.json`