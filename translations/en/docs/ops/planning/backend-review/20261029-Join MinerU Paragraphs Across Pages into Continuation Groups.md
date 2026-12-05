> English translation of [docs/ops/planning/backend-review/20261029-MinerU跨页段落连成接续组.md](../../../../../../docs/ops/planning/backend-review/20261029-MinerU跨页段落连成接续组.md). The Chinese original is authoritative.

# MinerU Cross-Page Paragraph Linking (2026-10-29)

OCR Normalization Review (2026-10-29) identified bug #2: users are requesting a "pre-requisite bug fix."

## Problem

MinerU combines cross-page paragraphs into the previous page. The latter part of the combined paragraph is marked with `cross_page`, and an empty `lines_deleted` placeholder is left in the original location. The `restore_cross_page_spans` function (in `mineru/cross_page.py`) splits the latter part back into its own page, recording the original path of the previous page's segment in the metadata of the latter page (using `cross_page_source_paths`). However, after splitting, no connection is maintained: both halves have a `continuation_hint` of `single`, causing the translation to treat them as separate segments, resulting in sentence breaks. Paddle previously had continuation hints (`paddle/continuation.py`), and the translation pipeline's `services/continuation` first consumes upstream hints and then uses rules as a fallback. Therefore, MinerU is only relying on rules for guessing.

## Solution

A new function `link_cross_page_continuations` has been added in `mineru/adapter.py`. It runs after generating records on a per-page basis:

- It finds the first record of each original block based on `source.raw_path` (a row that outputs a block outline is considered a separate row, but only the first row is considered), and then finds the corresponding segment from the previous page based on the `cross_page_source_paths` recorded in the latter page.
- It chains together segments that have been combined into multiple blocks, on a per-page and sequential basis. For example, a segment spanning three pages would be linked as head → middle → tail.
- It uses the existing `assign_provider_group_continuation_hints` function to create a hint with `source=provider`, `scope=cross_page`, and `group_id = mineru-cross-page-<block_id_of_the_head_segment>`.
- Blocks that already have provider continuation hints are left unchanged. The `provider_signals` report includes `cross_page_linked_group_count` (this key is not written if there are no cross-page segments).

The translation side already has checks in place for cross-page hints (ensuring adjacency, clear order, safe layout boundaries, and sufficient text length, see `document_schema/README.md` for the `continuation_hint` conventions). This change simply passes the evidence provided by MinerU.

## Verification

- Two new tests have been added to `test_mineru_cross_page.py`:  For an existing cross-page example (where the last two lines of the first page belong to the second page), splitting the segment results in the head and tail being part of the same group, with `scope=cross_page`, and the report indicates 1 group. Documents without cross-page segments do not have continuation hints or counters. Disabling the linking step causes the first test to fail.
- All 282 tests in `document_schema` pass.  The complete pre-merge checks, pipeline, and translation tests can be found in the merge description.

## Freezing Baseline Updates

The translation test `test_translation_offline_recovery.py::test_repair_matches_frozen_pre_refactor_output_and_preserves_source` pins the hash of the output file from the offline repair tool (`devtools/repair_mineru_cross_page.py`) in `fixtures/offline_recovery_legacy_hashes.json`. This time, it failed for three files: `document.v1.json`, `document.v1.report.json`, and `translation-checkpoint.v1.json`.  The same input was processed with and without the continuation hint setting for the repair tool, and the results were compared item by item: The normalized document differs only in the `continuation_hint` (head, tail) of two blocks and the `cross_page_linked_group_count` in the report. The translation checkpoint differs only in the `normalized_document_sha256` and the `fingerprint` calculated from it (the timestamp and temporary path tests were already normalized). Therefore, only these three hashes are updated, while the `result` and the hashes of the other 13 files remain unchanged.

## Not Implemented

- Only cross-page segments marked with `cross_page` by MinerU are linked.  Continuation within the same page (which MinerU doesn't provide evidence for) is not guessed.
- The remaining items under review (two MinerU normalization paths, Paddle network interface ignore options, and figure caption substrings) are in separate branches.