> English translation of [docs/ops/planning/ocr-normalization/20261126-扫描件公式编号小模型.md](../../../../../../docs/ops/planning/ocr-normalization/20261126-扫描件公式编号小模型.md). The Chinese original is authoritative.

# In-line Formula Numbering: OCR Crop of Small Model Screenshots

2026-11-26. Branch `feat/formula-number-ocr-crop`, following up on [In-line Formula Numbering](20261126-Inline-Equation-Numbering.md).  The three sources (number block, LaTeX `\tag`, and original text layer) from the previous step are rarely applicable to scanned documents: GLM doesn't have number blocks, `\tag` is used infrequently, and scanned documents often lack a text layer – in the two scanned documents on this machine, only 18 out of 2008 formulas were assigned numbers.

User feedback (2026-11-26): When there is no text layer, use **a small model that can run on the CPU** to perform screenshot recognition of formula numbers, and **make it a formal feature**.

## How to implement (`ocr/document_schema/formula_number_ocr.py`, source: `ocr_crop`)

**At which step:** After rescaling the PDF to points, immediately after the text layer fallback (`pdf_geometry.rescale_document_geometry_to_pdf`: restore garbled characters -> `pdf_text_layer` -> `ocr_crop` -> add separators). At this point, we have the original PDF and the coordinates are in points.

**What to do:**

- The `get_text("words")` function cannot retrieve even a single character from a page (consistent with how `pdf_text_layer` determines a scanned document), and the rendered output is not a blank page (blank pages do not load the engine, and even artificially created blank PDFs are affected).
- Only process formulas that were not assigned numbers from the other three sources.

**Steps** (consistent with the experiment):

1. Render each page only once, grayscale, with a page width of approximately 2000 pixels. Do not use a fixed DPI: for small books, rendering at 110 DPI results in too-small characters that cannot be detected (the experiment showed a recall rate of only 45%).
2. For each formula, crop a narrow strip of the image to the right, with a margin of 15% (minimum 4 pixels) above and below the formula height, and horizontally from the right edge of the formula + 4 pixels to 97% of the page width. Only perform detection (`use_det=True, use_rec=False, use_cls=False`) and extract the text box closest to the formula (the leftmost one).
3. Expand the edges of this text box by 6 pixels, crop it from the entire page image, and only perform recognition (`use_det=False, use_rec=True, use_cls=False`). Only recognize text with a confidence score ≥ 0.5, and only consider complete sequences that resemble a number: with parentheses (including full-width characters), e.g., `(1.2)`, `(1.3a)`, `(A.1)`, `(5-37)`; treat `·` and `．` as decimal points, and `–` and `—` as hyphens.
4. If no text boxes are found on the right, use the same method to check the left side (the closest one to the formula is the one on the right). This is equivalent to the "text layer fallback" rule, which requires that the left side have a number only if there is no text on the right side of the same line: if there is text on the right, the `(1)` on the left is likely a list item.

**It's better to not assign anything than to assign incorrectly:**

- If the text box closest to the formula is adjacent to other text boxes (overlapping vertically by more than half and with a horizontal spacing of less than 1.5 times the character height), it is likely a line of regular text (e.g., `(2) where x is …`), so do not assign a number (`crowded`).
- After converting the text box back to PDF points and shrinking the edges by 0.2 times the character height (the detection box has been expanded outwards by one circle), apply the same rules as the text layer fallback (shared `formula_numbers.number_position_blocked`): blocked by a number block, located within another block (excluding the entire block that contains the number), separated from the formula by another block, or crossing a column (`other_block`). This step is based on real data: in the first version (5.8), the detection box encroached on the lower edge of the previous paragraph block by one point, causing it to be treated as located within the paragraph, resulting in the loss of numbers from both the previous paragraph and the current formula.
- If two formulas recognize the same text box (the number is between two formula lines), do not assign a number (`contested`).

**Pitfalls of RapidOCR:** The values passed to the previous calls of `use_det`, `use_rec`, and `use_cls` are retained, so specify all three values in each call. For detection, set `Det.limit_type = max` and `Det.limit_side_len = 960`, otherwise the narrow strip will be zoomed in to a short edge of 736 pixels, taking 2 seconds per formula. Set the log level to `error` (it issues a warning each time detection fails).

## Correcting missing points (`formula_numbers.repair_formula_number_separators`)

In scanned documents, the decimal points in numbers are often printed faintly, resulting in recognition errors such as `(57)` or `(510)`, or points being recognized as spaces or commas, resulting in `(5 20)` or `(5,20)`. This function is designed to handle these cases (the screenshot recognition records the latter two as labels: `5 20`). It is a generic function that operates on all recognized sources (`layout_block`, `latex_tag`, `ocr_crop`; `pdf_text_layer` refers to the original text and is not modified):

- Sort all formulas with numbers in the order of reading (page number, page-internal `reading_order`). For consecutive numbers with "missing points" (a sequence of 2-5 digits, or two numbers separated by a space), the preceding and following numbers must be "chapter.order" (e.g., `5.6`, `5-36`, `6.46b`), and the separators must be the same.
- For each number with a missing point, list all possible decompositions (e.g., `510` → 5|10, 51|0; the order number must not be 0, and cannot start with 0), and find the decomposition that allows a continuous sequence: increment the chapter number (e.g., `5.6 → 5.7`, `5.6b → 5.7`, `5.6 → 5.7a`), increment the letter in the same number (e.g., `5.6a → 5.6b`), and start from 1 in the next chapter (e.g., `5.54 → 6.1`).
- Only apply the decomposition if there is **only one** possible solution. Use the separators from the preceding and following numbers, and keep the parentheses as they are. Record `repaired: true` and `repaired_from` (the value before repair). A sequence can have at most 12 elements.
- If no solution is found (the preceding and following numbers are not "chapter.order", a digit is missing in the middle, or the decomposition is not unique):
  - If the screenshot recognition reads a sequence with a space in the middle (e.g., `(5 20)`), it is not a printable number, so remove it.
  - If the screenshot recognition reads a sequence of digits (e.g., `(58)`) that is located between two "chapter.order" numbers in the same chapter, it is likely that a point is missing and cannot be recovered, so remove it.
  - Otherwise, keep the original value: if only one side has a "chapter.order" number, or if the entire book is numbered like `(1)`, `(2)`; the numbers recognized by number blocks and `\tag` should also be kept as is (only correct, do not remove).
  - Record the removed items in `ocr_crop.rejected.unrepaired`, and subtract them from `numbered.ocr_crop`.

## Where the model comes from, and how to bypass

- Engine: RapidOCR (Apache-2.0) 3.10.0 + onnxruntime 1.32.0, CPU. In experiments, the PP-OCRv5 mobile and server versions performed worse, so use the default RapidOCR configuration: **the PP-OCRv6 small detection model (9.9 MB) and recognition model (21 MB) included in the package**.
- **No internet connection:** Choose "use the models included in the package" instead of "download to the data directory" – the included models work without an internet connection, so there is no need for additional downloads or a cache directory in Docker or offline environments. The code directly points the `Det.model_path` and `Rec.model_path` to the files in the package (bypassing the `model_root_dir` validation and download from modelscope). Verify the SHA256 checksum before use. The classification model is not used (`use_cls=False`, so it is not loaded). The character table for the recognition model is in the ONNX metadata and is not downloaded. The test for the real engine replaces `socket.connect` with a direct error to prevent network access.
- Loading: The engine must be loaded once at the beginning of each process (it will only attempt to load once even if it fails). Run a quick test with a small blank image to check if the models can be loaded. Loading takes approximately 2 seconds on this machine.
- **Bypass** (this step is skipped, normalization and translation continue; record the reason in `derived.formula_numbers.ocr_crop.skipped` and log a message in the worker log):
  `ocr_engine_unavailable` (RapidOCR/onnxruntime is not installed, or the import failed), `ocr_model_unavailable` (the models specified in the package are not found, or the SHA256 checksum does not match), `ocr_engine_failed` (the model failed to load), `disabled` (the environment variable `RETAINPDF_FORMULA_NUMBER_OCR` is set to `0`, `off`, `false`, or `no`). After determining that it cannot be performed, only count the number of pages and formulas, and do not render the page. If a single formula recognition fails, record `ocr_error` without affecting other formulas.

## Dependencies and Packaging

- Add `scan-ocr = ["onnxruntime==1.32.0", "rapidocr==3.10.0"]` as an extra to `retainpdf-pipeline`. Change the backend workspace's `backend/pyproject.toml` to depend on `retainpdf-pipeline[scan-ocr]`, and re-lock `uv.lock` (new dependencies: numpy 2.4.6, opencv-python-headless 5.1.0.95, shapely, pyclipper, omegaconf, PyYAML, tqdm, colorlog, six, protobuf, flatbuffers). This automatically includes the dependencies in the development environment, CI (`uv sync --all-extras`), Docker (`uv export` workspace), and the standalone backend source package (which includes the workspace and `uv.lock`).
- Why is it an extra and not a mandatory dependency: The dependencies listed in the desktop installation package (`frontend/desktop/requirements-desktop-*.txt`) are generated by `sync_backend_python_requirements.py` based on the mandatory dependencies of the pipeline. The backend does not modify the frontend files. By making it an extra, the desktop list will not change this time, and if the desktop is not installed, this step will be skipped automatically. Change the two lists in the Docker file (`ops/deployment/docker/requirements-{app,test}.txt`) to include both the mandatory dependencies and `scan-ocr`. Write the changes to be made in the frontend to [backend change handoff](../../../core/frontend/backend-changes-handoff.md) (which file, old syntax, new syntax, size).
- `ops/release/desktop_python_check.py` registers `rapidocr` as an optional import (skips the feature if not installed) to prevent errors in the desktop package checks due to importing libraries that are not installed in the source code.
- Regenerate the dependency report (`docs/core/python/pipeline_dependencies.*`, `pipeline_runtime_requirements.in`), adding `rapidocr`.
- Size (new packages): Approximately 138 MB for the Linux x86_64 wheel, and approximately 350 MB when uncompressed (opencv 63.7 MB, onnxruntime 27.8 MB, rapidocr 27.3 MB including 31 MB of models, numpy 16.9 MB); approximately 215 MB for the macOS arm64 native installation. The Docker image will be approximately 350 MB, with opencv being the largest component (RapidOCR's image preprocessing requires it).
- Platform: onnxruntime 1.32.0 does not have a macOS x86_64 wheel; the opencv 5.1 wheel for macOS requires macOS 15 or later. The development machine for the backend workspace is macOS 15 arm64, while Docker and CI are Linux, which are not affected; a separate build will be needed to support Intel Macs and older macOS versions (see handoff).

## Record Format

Continue using `content.formula_number`: the `source` field has an additional value `ocr_crop`, and `repaired: true` and `repaired_from` are optional. Update the schema (`$defs/formula_number`), `validator.py` (`source` has four values, `repaired` is a boolean, `repaired_from` only appears when repaired), and `document_schema/README.md` ("In-line Formula Numbering").

```json
{"text": "(5.7)", "label": "5.7", "source": "ocr_crop", "in_latex": false, "repaired": true, "repaired_from": "(57)"}
```

The `derived.formula_numbers` document (and the corresponding report) will have a new `ocr_crop` field for `numbered`, and a `repaired` field indicating the number of formulas that were repaired. The screenshot recognition step will have `ocr_crop: {pages, formulas, rejected: {no_text, crowded, not_a_number, other_block, contested, ocr_error, unrepaired}, skipped?}`. The execution time will not be included in the document (due to instability) but will only be logged in the worker log. The sample snapshots will be regenerated: the documents and reports for the 8 samples will only have `"ocr_crop": 0` and `"repaired": 0` added.

## Real-world data (two scanned GLM tasks on the local machine `data/jobs`, read-only)

Re-run the complete normalization process (adapt -> scale -> text layer -> screenshot recognition -> add separators -> add line breaks -> validate) on the original shards using the code from this branch. The original PDF files are used for each task; no changes were made to the `data/` directory.

| Task | In-line formulas | Assigned numbers by screenshot recognition | Decimal point correction | Removed (could not be assigned) | Reason for removal | Screenshot recognition time |
|---|---|---|---|---|---|---|
| `20261031160024-08f6e5` (21 pages with formulas, 1 chapter) | 55 | 53 | 14 | 0 | 1 with no text on either side, 1 that doesn't look like a number | 44.3 seconds, 0.81 seconds/formula |
| `20261101154521-25e53c` (481 pages, 351 pages with formulas) | 1953 (18 with `\tag`) | 1417 | 0 | 0 | 446 with no text on either side, 70 that don't look like numbers, 2 that were recognized by two formulas | 400.6 seconds, 0.21 seconds/formula |

- In the first document: The 14 numbers with "missing decimal points" (e.g., `(57)`, `(59)`, `(5 10)`, `(5 19)`, ... `(5 54)`) were all corrected to the correct values by inferring the preceding and following numbers. The 53 numbers ranged from 5.1 to 5.59 without any duplicates or incorrect order (the numbers 5.34, 5.43-5.47 were not recognized even in the experiment).
- In the second document: 84 more numbers were recognized compared to the experiment, mainly due to appendices with numbers like `(A.1)` and `(C.3)` (the experiment's regular expression didn't recognize numbers followed by letters); approximately 95.5% recall, based on estimating the number of missing numbers by extrapolating from the chapter numbering; there were no duplicate labels (in the experiment, one `(6.46b)` was duplicated, but it was avoided this time due to being "recognized by two formulas"). A few numbers started a new section with `(1)`, `(2)`, etc., and were left as is.
- Time: The machine was heavily loaded (10 cores, load average 160-240) during the run, so it was slower than the experiment; in the experiment, the first document took 0.28 seconds/formula, and the second document took 0.11 seconds/formula (total of approximately 3.6 minutes for the entire book). Rendering each page takes approximately 0.1 seconds, and model loading takes approximately 2 seconds.
- Verification: 20 random screenshot recognition results were checked by placing the recognized number next to the formula on the same line (screenshots were only placed in the temporary directory of the session and not committed to the repository), and **40 of them were correct**, including the corrected numbers in the first document: `(5 9)→(5.9)`, `(5 38)→(5.38)`, `(57)→(5.7)`, `(5 49)→(5.49)`, `(5 52)→(5.52)`, and the numbers `(A.3)`, `(1.132b)`, `(5.149a)` in the second document, as well as the number at the end of a multi-line formula.
- Additional observation (not part of this change): In the second document, 8 of the `\tag` values recognized by GLM only recognized the chapter number (e.g., `\tag{2}`), `latex_tag` recognized them correctly. This is due to the rule from the previous step, which has not been changed.

## What is not done, and what is pending

- The current correction only handles numbers that "perfectly fit" (e.g., a missing digit in the middle, such as `5.6, (58), 5.9`, cannot be corrected by inserting a decimal point). Consider relaxing this to "same chapter, between preceding and following numbers, unique decomposition", based on future data.
- The Docker image size is approximately 350 MB (opencv accounts for most of the size, and RapidOCR's image preprocessing requires it). If the size needs to be reduced, RapidOCR can be replaced and custom image preprocessing can be implemented.
- Whether to include the desktop installation package (size, Intel Mac, older macOS) will be decided by the frontend team; if not included, this step will be skipped.
- Threading: RapidOCR uses all available cores by default; when running in parallel with other tasks, it may be necessary to limit the number of threads. This will be added when needed.
- The normalization process needs to be re-run for tasks that have already been processed in order to apply these new numbering corrections.

## Verification

- `devtools/tests/document_schema/test_formula_number_ocr.py` (mock engine: "characters" placed at the points of the PDF are created, the detection returns text boxes located on the narrow strip, and the recognition returns the text in the text box):
  Test the right side numbering (narrow strip location), do not process pages with a text layer, do not load the engine for blank pages, only process formulas that were not assigned numbers from other sources, do not assign numbers to text boxes adjacent to other text boxes, do not assign numbers to text that doesn't look like a number, do not assign numbers to text located within other blocks, do not assign numbers if two formulas recognize the same sequence, do not look at the left side if there is text on the right, skip if the engine is not available, skip if the environment variable is set, and count the number of pages and formulas even if the process is skipped. Record `ocr_error` if a single formula recognition fails without affecting other formulas.
- Update the statistics and sample snapshots in `test_formula_numbers.py` with the new fields.
- Check the results in the development log `docs/ops/devlog/2026-11.csv` for this change.

## Record Format

Continue using `content.formula_number`: the `source` field has an additional value `ocr_crop`, and `repaired: true` and `repaired_from` are optional. Update the schema (`$defs/formula_number`), `validator.py` (`source` has four values, `repaired` is a boolean, `repaired_from` only appears when repaired), and `document_schema/README.md` ("In-line Formula Numbering").

```json
{"text": "(5.7)", "label": "5.7", "source": "ocr_crop", "in_latex": false, "repaired": true, "repaired_from": "(57)"}
```

The `derived.formula_numbers` document (and the corresponding report) will have a new `ocr_crop` field for `numbered`, and a `repaired` field indicating the number of formulas that were repaired. The screenshot recognition step will have `ocr_crop: {pages, formulas, rejected: {no_text, crowded, not_a_number, other_block, contested, ocr_error, unrepaired}, skipped?}`. The execution time will not be included in the document (due to instability) but will only be logged in the worker log. The sample snapshots will be regenerated: the documents and reports for the 8 samples will only have `"ocr_crop": 0` and `"repaired": 0` added.