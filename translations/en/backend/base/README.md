> English translation of [backend/base/README.md](../../../../backend/base/README.md). The Chinese original is authoritative.

# retainpdf-base

This is the base package for the RetainPDF Python worker. It includes components used by the pipeline (`retainpdf-pipeline`) and translation modules, but contains functionalities that don't belong to either of them.
It only relies on the standard library; the modules here do not import the pipeline or translation components.

| Module | Function |
|---|---|
| `contracts` | Defines the worker's standard output tags and the filenames for `pipeline_summary.json` and `pipeline_events.jsonl` (see the contract at `backend/contracts/pipeline-stdout.v1.schema.json`). |
| `events` | Provides a stage event writer: `PipelineEventWriter`, `pipeline_event_writer_scope`, `emit_stage_progress`, etc. It writes nothing if no event writer is enabled. When opening event files, it truncates any trailing incomplete lines, and the `seq` number corresponds to the complete line count (2026-11-26). |
| `upstream_wait` | Handles rate limiting from upstream services (429/529/503 errors) and reports stage progress.  The `upstream_wait_scope(...)` function wraps the original `sleep` function, and emits a `stage_progress` event at the beginning and end (with a payload of `upstream_wait`). It supports concurrent waiting and merging. See the `stage_observation_event.upstream_wait` section in the `pipeline-stdout.v1` contract. |
| `io` | Provides functions for saving JSON data: `save_json` (streaming, not atomic), `save_json_atomic`, and `load_json`. It also provides the only "temporary file renaming" atomic write mechanism: `atomic_write`, `atomic_write_text`, `atomic_write_bytes`, and `replace_file` (retries on file access errors on Windows for approximately 2 seconds, 2026-11-26). Avoid implementing your own version elsewhere (see `pipeline/devtools/tests/test_atomic_write_single_implementation.py`). |
| `paths` | Defines the repository root, `OUTPUT_ROOT` (the output root directory), and the directories under these roots for translation unit caches, domain inference caches, and layout memory. |
| `output_layout` | Defines the names of the `source/`, `ocr/`, `translated/`, `rendered/`, `artifacts/`, and `logs/` directories within a task directory (these can be changed using environment variables). |
| `local_env` | Reads secrets from the local `.env` directory (default: `backend/pipeline/.env`; can be changed using the `RETAIN_PDF_ENV_DIR` environment variable). |
| `credentials` | Parses the `credential_ref` from the stage specification (currently only supports `env:<variable_name>`). |
| `toc_upgrade` | The marker `ocr/normalized/toc-upgrade.v1.json` for splitting out the table of contents during a retranslation (2026-11-29): written by the translation worker, read by rendering (`upgraded_document_for` checks whether `from` matches, and if so uses this job's document with the table of contents split out). |
| `upstream` | Provides information about upstream failures, including `{provider, http_status, code}`. This includes the translation interface address -> error code mapping for each provider, error codes from the response bodies, and information extracted from exceptions (for structured upstream failure information, see `docs/api/08-debugging-and-diagnostics/01-failure-structure.md`). |

## Testing

```sh
cd backend && uv run --package retainpdf-base pytest base/tests -q
```

The tests for the event protocol itself are located in the pipeline component: `pipeline/devtools/tests/translation/test_pipeline_events_protocol.py` and `pipeline/devtools/tests/pipeline/test_stdout_contract_schema.py`.