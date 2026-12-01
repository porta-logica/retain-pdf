> English translation of [docs/ops/planning/ocr-normalization/20261029-归一化拆分方案.md](../../../../../../docs/ops/planning/ocr-normalization/20261029-归一化拆分方案.md). The Chinese original is authoritative.

# OCR Normalization and Decomposition Plan (2026-10-29)

Status: **Plan finalized (see "User's Decision" at the end), starting from step 0.** User on 2026-10-29: "We need to carefully examine the coupling in the normalization section. It needs to be split very finely. This is crucial for our subsequent work. If the data is incorrect, it will be very problematic."
Normalization (OCR raw output → `document.v1.json`) is the single source of truth for translation, rendering, readers, libraries, and AI. If something is wrong here, everything downstream will be wrong, and it will be difficult to debug.

## I. Current Situation (Quantified as of 2026-10-29)

`backend/pipeline/retainpdf_pipeline/ocr/`: 95 modules, 15288 lines of code. The following statistics show module imports based on the abstract syntax tree (script is read-only and does not go into `devtools/`):

**1. 16 cycles exist between sub-packages, all passing through `document_schema`.** It should be the most basic "data structure," but it imports:

| Modules in `document_schema` | Imports | Reason |
|---|---|---|
| `normalize_pipeline.py` | `ocr_provider.paddle_normalize`, `mineru_provider.artifacts` | The workflow orchestration for normalization (reading files, resizing, writing to disk, assets) is placed in the data structure package. |
| `adapters.py` | Four adapters | Dispatch table. |

`ocr_provider` (the layer that calls the OCR service), `mineru_provider`, and each adapter also import `document_schema`, creating cycles. When fixing a bug on 2026-10-29:
Making "resizing and rebuilding lines" a common function created a cycle when `job_flow` was imported.

**2. Common logic is placed in modules of different packages.**
- `ocr_provider/paddle_normalize.py` contains the "resizing to the original PDF" (`rescale_document_geometry_to_pdf`) and "rebuilding lines" (`post_rescale_rebuild_paddle_text_geometry`) functions that all service providers need.
- The logic for determining "whether this block should be translated" is scattered across three layers: core default values (`contract_v1.py`), whitelists in each adapter (`mineru/projection.py`, `paddle/translation_policy.py`), and a fallback list in the translation package extraction (`json_extractor.py`).

**3. Adapters mutually reference each other.** The v2 adapter for the new MinerU imports the old MinerU adapter and the MinerU transport layer (`mineru_provider`).

**4. The same document has three reading codes.** `ocr/document_schema/consumer_reader.py`, `normalized_reader.py` in the translation package, and `render/semantics/document_reader.py` for rendering all first read old fields (`bbox`, `text`) and then read new fields (`geometry`, `content`). This is because there is a rule that the OCR/translation/rendering stages **cannot import each other** (`architecture_tasks.csv`, DEC-001, by design). Shared read/write contracts can only be copied, and `devtools/architecture_checks/stage_contract_duplicates.py` checks whether the set of keys with the same name in the copied code is consistent.

**5. Several stages modify the same document in place.** After the adapters are created, default values are added (`apply_document_defaults_with_report(in_place=True)`), contract fields are added, resizing is performed, and lines are rebuilt, all directly modifying the same dictionary. This can lead to quiet overwrites (e.g., original lines being overwritten), making it difficult to determine which step caused the error.

**6. Tests cannot catch "data errors."** Most existing tests are small, artificial examples that assert individual fields. The so-called "golden files" are **inputs**, not expected outputs. There are no end-to-end tests that run with real OCR raw output and validate the entire `document.v1.json` file. The issue of original lines being overwritten was not detected during testing from the adapter to the final document.

## II. Target Structure

Each layer depends only on the layer below it, and layers at the same level do not import each other:

| Layer | What it contains | Dependencies |
|---|---|---|
| L0 Document Model | `document.v1` vocabulary, version, JSON Schema, validator, **single reader** | Nothing |
| L1 Standard Semantics | Roles, categories, translation decision (**single strategy module**), default values, common writing for continuation prompts | L0 |
| L2 Adapters (one per provider) | Raw output → standard document, pure functions: does not read or write files, does not touch PDFs, does not call networks | L0, L1; **no mutual imports**, shared components are placed in L1 or a "provider-specific" sub-package |
| L3 Geometry | Resizing to the original PDF, adding lines (based on whether there are real lines in the data, **not based on the provider's name**), table of contents entries | L0 |
| L4 Normalization Process | Adapter → geometry → validation → writing to disk; **single entry point for all paths** (normalize worker, command-line OCR, MinerU Python direct execution) | L0-L3 |
| L5 Transport (one per provider) | Calling MinerU / Paddle APIs, official command line, local commands; only responsible for retrieving the raw file and then calling L4 | L4 |

**Data Security Rules:**
1. Each layer's entry point creates a new copy and passes it to the next layer, avoiding in-place modification of the caller's document.
2. Each layer runs invariant checks (e.g., bounding boxes within pages, lines within blocks, unique numbering, correct page count) and reports "which layer, which page, which block" if an error occurs.
3. Architectural checks enforce the layering: L0 is not allowed to import any `ocr` sub-packages, adapters are not allowed to import each other, and only L4 is allowed to write to disk. Violations will cause the CI to fail.

## III. Decomposition Steps (No Output Changes in Each Step)

**The most important prerequisite: create a "snapshot guard" before changing the structure.** The decomposition is a pure refactoring, and the output of each step must be **identical to the output before the decomposition** in every byte. Intentional behavior changes should be fixed in separate branches with separate explanations.

| Step | Action | Verification |
|---|---|---|
| 0 | Snapshot Guard: Run the entire normalization process with a set of raw outputs (existing artificial examples + real MinerU and Paddle raw outputs) and store the entire `document.v1.json` as the expected file. Fail if the output changes. If a change is necessary, regenerate the snapshot and compare the diff. | New test itself |
| 1 | Move geometry logic out of the Paddle module: Move resizing, adding lines, and table of contents entries to L3. Change how lines are added to be based on whether "there are real lines in the data." | No change to the snapshot |
| 2 | Move process orchestration out of `document_schema`: Move `normalize_pipeline` to L4, and have all three paths call it. Add architecture rules: "`document_schema` is not allowed to import `ocr_provider` or `mineru_provider`." This will eliminate the cycles. | No change to the snapshot; architectural check |
| 3 | Isolate adapters: The v2 adapter for the new MinerU will no longer import the old adapter and the transport layer. Shared components will be moved to the MinerU public sub-package. | No change to the snapshot; architectural check |
| 4 | Prevent in-place modification between stages: At each layer's entry point, create a new copy, and add a set of invariant checks between layers. | No change to the snapshot; new invariant tests |
| 5 | Centralize translation decision: Adapters should only provide factual information (raw labels, relationships), and the strategy module should make the decision. Remove the fallback list in the translation package. | No change to the snapshot; translation tests (positive and negative cases) |
| 6 | Keep only one reader: See item #2 in "What You Need to Decide" below. | Rendering and translation tests; code inspection |
| 7 | Properly use JSON Schema: Use it to validate the snapshot in the tests, add missing field definitions, and tighten `additionalProperties` for core objects. | Snapshot passes all Schema validations |

Steps 1-4 only modify packages within `ocr/`. Step 5 affects the translation package. Step 6 is cross-stage. Create a separate branch for each step and run all checks and the pipeline after merging.

## IV. What You Need to Decide

1. **The snapshot guard needs real raw outputs.** I will not read the tasks in `data/`. You need to provide 1-2 non-confidential research papers' raw outputs (MinerU's `layout.json` or middle.json, and content_list_v2, Paddle's raw JSON), or agree that I can run OCR on the files in the repository's `tests/fixtures/pdfs/` (using your OCR quota).
2. **Should we keep only one reader, or should we overturn DEC-001?** Two options:
   - A. Place the document model (vocabulary, validator, reader) in a low-level package that all three stages can depend on (e.g., `backend/base/retainpdf_base` or a new `retainpdf_document`), and have all three stages read from there. Delete the copied versions. This is a cross-stage change, but it eliminates the "copied code drift" from the ground up.
   - B. Maintain DEC-001, and only clean up the internal structure of `ocr/`, keeping the three readers. This involves smaller changes, but the risk of "reading something different from what was written" remains.
3. **Should we change the directory names?** It would be clearer to change the directory names according to the layers (e.g., `ocr/model`, `ocr/geometry`, `ocr/normalize`), but this requires synchronizing changes to the paths hardcoded in tests, documentation, and architecture checks. Alternatively, you can postpone the directory changes and only change the dependency direction first.

## User's Decision (2026-10-29)

1. **Start the snapshot guard with artificial examples:** Use the existing raw output examples in the repository (`devtools/tests/document_schema/fixtures/`, MinerU middle.json, content_list_v2, Paddle complex examples, and inline cross-page and multi-line examples in the tests) to create the initial snapshot. Real raw outputs will be added later. Since artificial examples are more likely to reveal problems, each decomposition step will still require that the "snapshot is identical in every byte." Intentional behavior changes should be fixed in separate branches.
2. **Keep only one reader, and place it in a public low-level package:** Place the document model (vocabulary, validator, reader) in a low-level package that all three stages can depend on, and delete the copied versions. The rule that stages are not allowed to import each other (only half of DEC-001 remains) will still apply. This is a cross-stage change and will be done in step 6.
3. **Change directory names according to layers, but do it last:** First, only change the dependency direction and do not change the directory names. After the structure is stable, change the directory names in one go, and synchronize the changes to the paths hardcoded in tests, documentation, and architectural checks.