> English translation of [docs/ops/planning/backend-review/20261029-Paddle图表附注归属和只对MinerU生效的选项.md](../../../../../../docs/ops/planning/backend-review/20261029-Paddle图表附注归属和只对MinerU生效的选项.md). The Chinese original is authoritative.

# Attribution of Paddle Chart Annotations and Options Applicable Only to MinerU (2026-10-29)

During the OCR normalization review (2026-10-29), two issues related to Paddle were identified, and the user requested a "bug fix."

## 1. Assigning `vision_footnote` to Table or Figure: Misjudgment due to Substring Matching

In `paddle/relations.py`, the `resolve_vision_footnote` function previously started with `lowered.startswith("表注") or "table" in lowered`: This uses substring matching, which is problematic.
Annotations below figures, such as "The stable phase...", "Suitable conditions...", and "A notable shift...", are incorrectly classified as table annotations. Annotations within figures that state "Parameters are shown in Table 2" are also counted under the table name.
The attribution determines which figure or table the annotation is associated with (used in relationship extraction, the reader, and the repository merging).

The proposed change prioritizes reliability:

1. Leading markers: "表注" (table annotation), `Table`, `Tab.` indicate a table; "图注" (figure annotation), `Figure`, `Fig.` indicate a figure (whole words only; `Tablet` is not considered).
2. The type of the preceding block (table or figure).
3. Finally, check for the presence of whole words `table(s)`, `figure(s)`, or `fig.` in the main text.

HTML tags should be removed before making the judgment (consistent with `resolve_figure_title`).

## 2. `disable_formula`, `disable_table`, and `language` Options Do Not Apply to Paddle – Not Documented

The review stated that "The Paddle network interface silently ignores these options." Verification confirmed that the official Rust implementation (`ocr_flow/paddle.rs`'s `log_paddle_unsupported_options`) logs "not supported, ignored" for `disable_formula` and `disable_table` in the task logs, indicating that they are not silently ignored. However, there are no corresponding switches in the network interface for Paddle VL models, and the official documentation in the repository does not mention them. Adding these parameters directly could cause the request to fail. Therefore, the code will not be modified. Instead, a note will be added under "Common Optional Fields" in `backend/api/OCR_Service_API.md` to clarify that these options are specific to MinerU and do not apply to Paddle. The `language` parameter defaults to `ch` and is included in every task, making it impossible to determine whether the user explicitly set it. Therefore, no log message will be added for this.

## Verification

- New tests `test_paddle_vision_footnote_target.py` (6 tests): These tests cover cases where words containing "table" follow the preceding block, cases where there is no preceding block (resulting in "unknown"), leading markers overriding the preceding block, annotations within figures mentioning "Table" remaining associated with the figure, and fallback using whole words (including HTML tags). Switching back to the old code resulted in 5 failures.
- `document_schema` tests: All 286 tests passed. For the complete set of pre-processing and pipeline tests, and translation tests, please refer to the merge description.

## Not Implemented

- Pre-processing rules (treating text preceding a summary tag on a page as metadata that should not be translated), treating vertical text and stamps as "unknown," and not running `body_repair` in production: These are medium-priority issues identified in the review and are not considered confirmed bugs in this iteration. They will be addressed later.