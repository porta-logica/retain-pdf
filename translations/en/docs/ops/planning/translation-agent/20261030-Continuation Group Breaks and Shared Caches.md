> English translation of [docs/ops/planning/translation-agent/20261030-接续组断点和共用缓存.md](../../../../../../docs/ops/planning/translation-agent/20261030-接续组断点和共用缓存.md). The Chinese original is authoritative.

# Handling Breakpoints and Request Caching (2026-10-30)

[Three Errors Found During Paper Testing](20261030-Three%20Errors%20from%20Running%20a%20Paper%20through%20the%20System.md) After fixing the errors, the user re-tested the translation and pointed out a problem on page 1, section `p001-b0018`, stating that "there seems to be a major bug in how the text is split across pages."

## Breakpoints

`p001-b0018` is the last line of the right column on page 1 (the first part of the sentence consists of 9 words in the original text), and the second part is in the left column of page 2. Here's the breakdown of the request and response:

1.  The first full-page request resulted in the model not providing the correct continuation group ID. Instead, it provided two duplicate translations based on the IDs of the two separate sections, which was incorrect. The entire group was considered incomplete and required a re-translation.
2.  During the re-translation, the model placed a breakpoint, but after the entire sentence had been translated: The original breakpoint was in the middle of the sentence, making it impossible to break the Chinese sentence structure. Consequently, the model placed the entire sentence before the breakpoint.
    A single line was allocated for 120+ characters (5% of the original text, 41% of the translated text). The program only registered a `group_share` warning and proceeded.

Out of the 25 continuation groups in this 17-page paper, 2 had this issue (another group was only divided into a quarter, leaving a large empty space). The problem isn't with this specific section: **the breakpoints are entirely determined by the model**, which placed the breakpoint at the end of the sentence, causing the allocated space based on the original text size to be insufficient.

Proposed Solution: After splitting the text based on the model's breakpoint, if a section's proportion of the total group deviates from the original text by more than 20 percentage points (`SHARE_TOLERANCE`, the same line as the `group_share` warning), the model's breakpoint should not be used. Instead, the program should re-split the text based on the proportion of the original text length, using nearby Chinese punctuation marks (`breaks.split_by_ratio`, previously only used when the number of breakpoints was too low). This would generate a `group_split_by_program` warning. The Chinese sentences should be broken at the bottom of the column or page, similar to how books are typeset. Using the cached offline replay for page 1 of this task:
`p001-b0018` was divided into 22 characters (one line), and the other group was split into four sections. `CHECKS_VERSION` was increased to 2.

The original behavior where the model returned data in chunks without proper grouping remains unchanged: the two versions are duplicates and do not align correctly, requiring a re-translation to correct the issue (which it did this time).

## Request Caching

The previous version stated "When changing rule versions, clear the state but preserve request caching to avoid repeated charges for re-translating old tasks." However, this was incorrect: re-trying the translation **creates a new task**, with the cache stored in the task's own directory. The new task's cache is empty, resulting in charges for all 44 requests.

Proposed Solution: Move the request cache to a shared directory for all tasks: `paths.AGENT_REQUEST_CACHE_DIR` (located in the output directory, alongside `_agent_request_cache` and `_translation_unit_cache`). The key is the hash of the entire request body, so only identical requests will be cached. This shared cache prevents misuse across tasks. When a rule version is changed, the entire cache directory should be cleared.

Important Note: Each page's request includes the translated text from the previous page as context. If the translated text on a particular page changes, the requests for subsequent pages will also change and need to be re-asked. Therefore, even after fixing the issues on the first few pages, re-trying the translation will likely still result in charges for the later pages. Only parts of the translated text that remain unchanged can be retrieved from the cache. The cache directory will only increase in size, so a cleaning mechanism will be needed in the future.