> English translation of [backend/pipeline/retainpdf_pipeline/translate/README.md](../../../../../../backend/pipeline/retainpdf_pipeline/translate/README.md). The Chinese original is authoritative.

# Translation Worker Shell

The translation functionality itself is encapsulated in a separate package [`retainpdf-translation`](../../../translation/README.md) (located in `backend/translation`, import `retainpdf_translation`).
Only the Rust-based shell for launching the translation worker remains here. The module name `retainpdf_pipeline.translate` is defined in the process conventions of `retainpdf-runner` and should not be modified.

| File | Purpose |
|---|---|
| `__main__.py` | Process entry point: `python -m retainpdf_pipeline.translate --spec <job_root>/specs/translate.spec.json` |
| `entrypoints/translate_only_pipeline.py` | "Translate-only" worker: Reads the `translate.stage.v1` specification, creates the task directory, writes event and stdout logs, and calls the public interface of the translation package. |
| `entrypoints/from_ocr_pipeline.py` | Local, end-to-end OCR -> Translation -> Rendering pipeline (Rust sequentially calls the three processes to generate the book). |
| `translation_stage.py` | Passes the translation parameters to `retainpdf_translation.public.execute_translation_request`. |
| `toc_upgrade_stage.py` | Re-splits the table of contents on retranslation (2026-11-29): if the document lives in another job and its table of contents was not split under the current rules, a fresh split is made from the original PDF and stored in this job (`ocr/document_schema/toc_upgrade.py`); both entry points switch to it before translating. |

The shell can depend on other parts of the pipeline; however, the translation package must not depend on the pipeline (controlled by the `check_translation_library_self_contained` gate).
All new translation logic should be placed within the translation package. No new files should be added here (controlled by the `TRANSLATION_SHELL_ALLOWED_FILES` gate).