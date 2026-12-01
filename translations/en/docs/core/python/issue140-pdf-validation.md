> English translation of [docs/core/python/issue140-pdf-validation.md](../../../../../docs/core/python/issue140-pdf-validation.md). The Chinese original is authoritative.

# Two-Column Continuation and PDF Output Fix Verification

This fix addresses issue #140: The OCR was returning double-column text as a series of lines, causing the first paragraph of the right column and the last paragraph of the left column to be translated as incomplete sentences. The sentence recognition and the member ID, along with the model input, now all follow the same order: top-to-bottom within a column, and left column to right column. The original payload order, block IDs, and coordinates remain unchanged. Author information containing email addresses is no longer included in the sentence continuation process.

During verification of real-world samples, three output issues were also discovered and fixed:

- Link annotations were previously located in English positions. After exporting, the click rectangles now move with the translated text, preserving the link target and appearance. This also supports references and line breaks within cross-page continuations. Region-based links and links to icons with no text are preserved in their original positions. Unmatched links are retained and included in `last_render_diagnostics.link_relocation.unresolved`.
- In some cases, parts of the main text and figure captions extended beyond the original boundaries after line breaks. The process now prioritizes reducing line spacing; if that is insufficient, it slightly reduces the font size. If the font size cannot be reduced further without exceeding the minimum allowed font size, the original settings are restored, and the issue is reported by the layout engine.
- The OCR was replacing some mathematical symbols with "�". The system now restores the original text for blocks that contain these replacement characters and reliably match the PDF text layer, and it reconstructs superscripts and subscripts based on the font size and baseline. If a text layer is not available or the match is insufficient, the OCR result is preserved.
  As of 2026-11-25, an additional rule: "�" characters on their own, preceded and followed by spaces, Chinese characters, punctuation, or appearing at the beginning or end of a line, must correspond to actual characters in the text layer.
  If a symbol is not present in the text layer (e.g., a variable represented as a line, or a font that is not mapped), the system will not replace it, even with a high similarity score, to avoid accidentally deleting variables (as noted in external PR #160).
  Bad characters appearing in the middle of words (e.g., "photore�sistors") are deleted and considered a restoration.

No new versions of `document.v1`, the translation manifest, or the stage specification were added. The `pdf_text_recovered` flag is written to the block metadata in the text layer. New normalization results require a re-translation before they are included in the translated text. Existing translations can be directly re-rendered to apply text box and link fixes.

## 2026-11-08 Local Verification

| Sample | Pages | Out-of-bounds fixes (before → after) | Translated links migrated | Links preserved as is | Unmatched |
| --- | ---: | ---: | ---: | ---: | ---: |
| FourierLoss (attachment in #140) | 15 | 4 → 0 | 186 | 177 | 0 |
| "Why Should I Trust You?" (LIME) | 10 | 14 → 0 | 94 | 3 | 0 |

The FourierLoss sample was re-requested using MinerU OCR; the LIME sample reused the existing MinerU OCR. Both samples were translated using DeepSeek `deepseek-flash`, and complete PDFs were generated. The focus was on inspecting the 2nd page of FourierLoss, the damaged formulas, and the 2nd page of LIME. Both samples had zero text collisions, object collisions, and formula rendering failures. All original link targets were preserved. The cross-page "Table 1" link in LIME was migrated with the translated text. The line break URLs were split into multiple click rectangles. 24 damaged blocks were restored in FourierLoss, 22 translation units were re-translated, and one pure formula was directly restored.

Source code regression checks: 9 pytest tests passed (sentence continuation, author email, text layer restoration, superscripts/subscripts, cross-page link targets and positions); pipeline architecture checks passed; the source code version `rpr-fit` was run on 138 layout blocks in LIME, with zero out-of-bounds errors, collisions, or formula rendering failures.

The Rust, frontend, and full Python test suites were not run and were not modified. The automated QA still showed some warnings for terminology and formatting. The missing "15,000" digit in the LIME sample was confirmed by manual review to be a difference in LaTeX thousands separator formatting. The entire text was not manually proofread word-for-word.

The sample PDF, user credentials, local task directory, and generated files are not included in the source code submission.

## 2026-11-09 Adjustments made before merging into main

- The text boundary tightening (engine `clampTranslatedTextFrames`) did not work: The engine replica in `backend/rendering-engine/` is synchronized from the engine repository, so direct changes to the replica will be overwritten during the next synchronization. Furthermore, the engine now includes a setting that intentionally causes text to extend beyond the OCR box (e.g., for footnotes that bypass graphics, or using extra space below the line, or widening short lines). This change restores all of those cases to their original boundaries, which will cause the engine test "render footnotes with original font size" to fail (9 pt is reduced to 7.65 pt). Out-of-bounds issues should be investigated using the current engine.
- Link migration was changed to only process pages that contain links, and then discard the data after processing. PDFs are not re-written for pages that do not contain links. Errors are logged in `link_relocation.error`, and the PDF is submitted as usual.
- OCR recovery of garbled characters is now performed after scaling in `document_schema/pdf_geometry.py`, and applies to all OCR sources (previously, it was only in the normalization process for Paddle).
- Independent formulas that are sandwiched between two columns in the two-column continuation are now placed in reading order before the formulas (the `formulas_before` setting was added later in main).