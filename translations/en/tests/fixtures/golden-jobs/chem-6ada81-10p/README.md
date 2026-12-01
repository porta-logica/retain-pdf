> English translation of [tests/fixtures/golden-jobs/chem-6ada81-10p/README.md](../../../../../../tests/fixtures/golden-jobs/chem-6ada81-10p/README.md). The Chinese original is authoritative.

# Golden fixture: chem-6ada81-10p

Source: `data/jobs/20260709124749-6ada81` (Chemistry A European J - 10 pages, paddle OCR + deepseek translation + overlay rendering, completed successfully in 181 seconds).

Purpose: Offline replay for regression testing - skips OCR/translation remote calls, only replays `render-only` and validates structural invariants, supporting a closed-loop approach where existing results are used as test cases.

Contents (anonymized, absolute paths replaced with placeholders `{JOB_ROOT}/{REPO_ROOT}/{UPLOADS_ROOT}`):

- `specs/{normalize,provider,translate,render}.spec.json` - Four stage specifications.
- `ocr/normalized/document.v1.json` + `document.v1.report.json` - Normalized document.
- `translated/{domain-context.json, translation-manifest.json, page-*-deepseek.json (10)}` - Translation results and manifest.
- `artifacts/pipeline_summary.json` - Expected values for `pages_processed`, `render_mode`, etc.

Excludes: `source/*.pdf` (large file; the corresponding source PDF is `tests/fixtures/pdfs/yakubenko-halogen-lithium-10p.pdf`, or a runtime copy), `rendered/*.pdf` (rendered output is generated and validated by the harness).

Invariants (assertions in the harness):
- Manifest: `pages.length == 10`
- All `page-*.json` files exist and are not empty; the total number of blocks is within tolerance of the number of blocks in the original `document.v1.json`.
- `pipeline_summary.pages_processed == 10`, `effective_render_mode == overlay`
- Number of pages in the rendered PDF == number of pages in the source PDF (verified by the harness at runtime).

Restoration method: `golden_harness.py` will rewrite the placeholders with the actual path to a temporary `job_root` and then call `run_render_only`.

## `specs/` is a contract baseline, not just a snapshot.

The `params` key collection in `specs/translate.spec.json` is rigidly defined on both sides:

- Rust: The `stage_specs_keep_python_loader_contract_keys` assertion in `retainpdf-data` verifies that the translate spec params written today are **exactly identical** (not a subset) to the params in this fixture.
- Python: `backend/pipeline/devtools/tests/test_stage_spec_contract.py` asserts that the params key collection in this fixture is **exactly identical** to the fields in the `TranslateStageParams` class, and uses `check_stage_specs_contract.py --strict` to actually run the loader against all four specs.

Therefore, when adding, deleting, or modifying translate params on the Rust side, this fixture must be updated synchronously. The Python loader will then be forced to keep up with the next assertion. This chain is to prevent issues like the `render_prewarm_*` situation from recurring, where fields are defined in Rust, parsed by the loader, passed as parameters to the entrypoint, received by the stage function, and ultimately have no consumers.