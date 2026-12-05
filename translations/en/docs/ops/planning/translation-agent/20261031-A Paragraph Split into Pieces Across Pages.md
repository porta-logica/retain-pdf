> English translation of [docs/ops/planning/translation-agent/20261031-跨页一段话被拆成几截.md](../../../../../../docs/ops/planning/translation-agent/20261031-跨页一段话被拆成几截.md). The Chinese original is authoritative.

# A paragraph spanning multiple pages was broken into several segments

2026-10-31. User: "p009-b0005 p009-b0006, can you see why they are not connecting?" (ACS paper, translation agent).

## Findings

This paragraph actually spans 3 pages and 5 blocks: `p008-b021` → `p009-b005` → `p009-b006` → `p010-b010` → `p010-b011`. The top portions of pages 9 and 10 contain only figures and captions, while the main text is only at the bottom of the page. The continuation logic (translation package `services/continuation/`, shared by two translation engines) divided it into three segments:

- **Captions at the top of the page are not considered part of the page's content:** When determining continuation, only the "last block of text on the previous page" and the "first block of text on the next page" are considered. The `layout_boundary_role` is used for the start and end, but the partitioning logic includes captions, which causes the top portions of pages 9 and 10 (containing captions) to be flagged as "middle," preventing direct continuation.
- **Pairs that are rejected during chain extension are not reviewed:** In the main loop, pairs that "should be connected but have mismatched boundaries" are flagged as candidates for model review. However, after the connection `p009-b005 → p009-b006`, the attempt to extend the chain to `p009-b006 → p010-b010` ("As macro-" / "phages are …", a word broken across two pages) was rejected, and the connection was immediately broken without being flagged as a candidate.
- **During review, the merged pair overwrites the original group:** The connection `p008-b021 → p009-b005` was approved during review. The program assigns new group IDs to these two blocks, overwriting the original group that `p009-b005` was part of with `p009-b006`. Consequently, `p009-b006` is treated as a single, unconnected block.

## Proposed Solutions

- Only count the start and end within blocks of text that can be connected ( `state._body_boundary_roles`): Captions and images at the top of the page are not considered part of the page's content. Even when partitioning is incomplete (missing blocks, or hand-written start/end markers in tests), the `layout_boundary_role` should still be used.
- Pairs that "should be connected but have mismatched boundaries" during chain extension should also be flagged as candidates for model review.
- When a pair is approved during review and merged, the entire original group containing the two blocks should be included, arranged in reading order (using a union-find data structure), and not overwritten.

## Verification

- Replay this document using the new rules: These 5 blocks, along with 2 more blocks on page 11, can be directly connected into a single group without review.
- Compare the recent three tasks using the old and new methods: The changes involve cross-page pairs that previously required review (the top of the next page contains a figure or caption) and are now directly connected by the rules. There are 8 such pairs. Each pair's boundary is checked, and they all exhibit sentence breaks in the middle. In the previous version, all of these were also judged to be connectable during review. No other groups have been changed.
- The 3 new test cases all fail on the old code.