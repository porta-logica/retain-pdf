> English translation of [docs/ops/planning/translation-state/20261126-翻译状态审查.md](../../../../../../docs/ops/planning/translation-state/20261126-翻译状态审查.md). The Chinese original is authoritative.

# Translation State Management Audit (2026-11-26)

## Reason for Audit

A Windows desktop user's book, exceeding 1000 pages, failed to resume, resulting in the error:
`Translation checkpoint completed items regressed to pending: p028-b003, ...`

- **Direct Cause:** The resume process incorrectly re-segmented the text, combining translated and untranslated segments into a single group. This issue has been addressed in `fix/translate-resume-regroup` (PR #224).
- This safeguard has falsely triggered twice since 2026-11-03, indicating recurring issues.
- **User Feedback:** "State management is critical. We need to focus on design."

## Audit Methodology

Five Sonnet sub-agents conducted read-only audits using a snapshot incorporating the fix from #224 (commit 885d8f501):

| ID | Area of Focus |
|---|---|
| A | Workflow/checkpoint (breakpoints and sessions) |
| B | Segmentation, translation units, and groups |
| C | Rust-side task state, resume retries, and breakpoint import |
| D | Lifecycle of block-level translation state: re-translation, dead letters, fixed translations, and two engines |
| E | Persistence and Windows-specific issues |

- Reproduction tests were performed in a temporary directory (not committed to the repository).
- I re-executed these reproduction tests during the summary phase, and the results of those runs are indicated below with "Reproduced".
- For entries marked "Read Code", I reviewed the relevant code sections.

**Evidence Level Definitions:**

| Label | Meaning |
|---|---|
| Reproduced | The error was reproduced using a real function with minimal data; the full pipeline was not run, and a real model was not used. |
| Read Code | The code was reviewed and confirmed to contain the potential issue, but the error was not directly reproduced. |
| Speculated | The mechanism is plausible, but the triggering conditions have not been verified. |

## Findings (Ordered by Severity)

### Level 1: Complete Failure, Total Cost, or Unresolvable

1. **Agent engine task resume failures consistently regress.** (A, D - Independently reproduced)
   - After `prepare_book_payloads`, the agent engine incorrectly marks three types of blocks as "keep original": `skip_no_prose`, `skip_running_header`, and `skip_back_matter_index`.
   - During resume, the `reset_policy_state` function only exempts `skip_model_keep_origin` and reverts all other `skip_*` flags to "translate".
   - This triggers `update("policy_ready")` to regress. The agent's skip logic needs to run *after* this step, so each retry fails at the same point.
   - Books with indexes are particularly susceptible, with almost the entire index triggering this issue.
   - This issue only affects the agent engine and does not impact the default `legacy` engine.
   - Location: `services/policy/payload_rules/policy_mutations.py:22`; `translation-agent/.../agent_flow.py:310-360, 746-749`.

2. **Model outputs included in the resume fingerprint, causing complete book discard on any change.** (A, D, E - Independently reproduced)
   - `identity.py` includes the following in the fingerprint:
     - `vars(policy_config)`, which contains the `domain_context` (domain identification result).
     - The fixed translations SHA256 hash from the directory agent: `fixed_translations_sha256`.
   - Fingerprint changes occur in two scenarios:
     - The domain identification or directory agent fails (resulting in an empty value, which is not cached), and a subsequent retry succeeds.
     - When importing breakpoints, `toc-agent.v1.json`, `style-guide.v1.json`, and `term-base.v1.json` are not copied, causing a new task to re-process the entire content, leading to a non-identical byte-for-byte result.
   - Consequences:
     - Across-task resume: `discard_copied_resume_candidate` removes all translated pages, forcing a complete re-translation. Only a single line of stdout is logged, which the user may not see.
     - Within-task resume: A `fingerprint mismatch within the same attempt` error occurs, causing the entire book to fail permanently.
   - **Directly related to #224:** After the fix in #224 for Windows domain identification (SIGALARM), old failed tasks in sci mode on Windows were upgraded and retried. The domain identification succeeded for the first time, causing the fingerprint to change, leading to a complete re-translation of the book. The user's book likely experienced this outcome.

3. **Completed translations are silently erased when loading page files due to "uneven" `$` characters.** (D, E - Independently reproduced)
   - Location: `core/payload/template_contract.py:57-83` in the `sanitize_loaded_translation_record` function, which is called for each page during every resume.
   - This function counts `$` characters but does not exclude code blocks. The agent's validation excludes code blocks, allowing translations like `` `echo $HOME` `` to pass the agent's validation.
   - If an "uneven" `$ character count is detected, the six translation segments are cleared, reverting the block to a pending state, and causing a regression error. The original file is also overwritten.
   - Books on programming-related topics (shell, regular expressions, Makefiles) are likely to trigger this issue.

4. **On Windows, canceling the process does not stop the worker.** (C - Read Code)
   - `retainpdf-proc/src/lib.rs:172`: On non-Unix platforms, `worker_process_exists` is always false.
   - Consequences: Canceling the task, terminating jobsd, performing reconciliation, and exiting cleanup all assume the process is dead, preventing it from being killed.
   - The database is marked as Canceled, but the Python worker may continue to call the model (consuming resources) and continue writing breakpoints, potentially leading to a timeout (1800 seconds).

5. **The retry chain silently drops breakpoints.** (C - Read Code)
   - `translation_checkpoint_resume.rs:47`: If the source task does not have a breakpoint file, it directly returns `false`. The retry process only checks the "previous task".
   - If any link in the chain lacks a breakpoint (canceled during queuing or an error during the preparation phase), a complete re-translation occurs, and the user is not notified.
   - "Result unclear" request logs are also cut off at this point.

6. **Users have no recourse when breakpoint import fails or when there are inconsistencies within the breakpoint.** (C - Read Code)
   - When an import fails, the entire task is terminated using `?`, and the same erroneous breakpoint is re-used on each retry, leading to repeated failures.
   - There is no "discard breakpoint and re-translate" option in the retry request.
   - These errors are categorized as `python_unhandled_exception`, with a misleading message ("retrying will start from the beginning"), and the task is marked as retriable, potentially leading users to repeatedly trigger the error.

### Level 2: No Errors, but Incorrect Translations or Duplicates

7. **When a group contains members marked as "do not translate", the translated segment is truncated during write-back.** (B - Reproduced)
   - Location: `core/payload/parts/apply.py:312-326`. Only the segments to be translated are sent to the model, but the write-back process segments the text based on the entire group. The portion assigned to the "do not translate" member is discarded.
   - The new `keep_translated_blocks_out_of_mixed_groups` feature in #224 also includes the "do not translate" members in the segmentation, resulting in the same truncation issue. **This needs to be addressed as part of #224.**

8. **For members that have been moved out of a group, the member-level translation is empty, and the entire group translation is returned during rendering, resulting in duplicate segments.** (B - Reproduced)
   - This is a residual issue from #224: Before the fix, this would directly cause a regression error; after the fix, it silently results in duplication.

9. **When translating with OCR, the "tail segment" of a page is incorrectly included.** (B - Reproduced)
   - Location: `translation-classic/.../streaming_flow.py:57-76`.
   - Two scenarios:
     - For double-column pages, the last block of the *entire* page (not just the last block of the right column) is taken.
     - Pages containing only images or tables do not have the tail segment excluded.
   - Consequences: Paragraphs are translated before the tail segment, and the next page needs to be re-merged, resulting in a single paragraph being split into two separate translations. Before the fix, this would trigger a regression error; after the fix, it silently results in a paragraph being split into two.

10. **The final "rescue" mechanism re-applies the entire original segment to the group, resulting in the entire group being translated and rendered twice.** (B - Reproduced)

11. **In the agent engine:** (B, D - Reproduced and Read Code)
    - If one block in a group becomes a dead letter, its original translation is included with the translation of another block in the group, leading to the display of another user's translation.
    - During resume, the page state file is replayed, meaning user-modified translations are overwritten; dead letters are never retried.
    - The fingerprint does not include the glossary or fixed translations.

12. **OCR content is not included in the fingerprint of OCR-translated breakpoints.** After OCR is re-run or the engine is changed, old translations are associated with the changed original text. (A - Reproduced)
    - The documentation for `resumes_streamed_attempt` states that it "verifies the fingerprint based on the entry," but it does not actually verify the original text.

13. **Atomic writes on Windows do not have retries.** (E - Read Code; simulated a `PermissionError`)
    - This affects: breakpoints, page files, manifests, memos, domain context, OCR streaming checklists, and breakpoint import/renaming in Rust.
    - Anti-virus software or indexing services temporarily occupying files can cause a `PermissionError`, leading to task failure.
    - Failure of `prune_snapshots` can also lead to task failure.

### Level 3: Inaccurate Statistics, Occasional Issues, or Potential Problems

- The safeguard incorrectly flags "new blocks that appear for the first time on an existing page" as regressions (A - Reproduced).
- Breakpoint sets can silently shrink: progress regresses, and snapshots are cleared (A - Reproduced).
- Single-member resume groups are not added to the pending list, and progress displays "completed," even though one block remains untranslated (A - Reproduced).
- `published_page_hash` is inherited across tasks, causing the library to register fewer pages in a new task (A - Reproduced).
- Every `acquire` call reverts completed breakpoints to `preparing` (A - Reproduced).
- After a dead letter is successfully translated, the dead letter marker is not cleared, leading to an inaccurate `dead_letter_count` (D - Reproduced).
- After manual translation, the manifest summary is not updated (D - Read Code).
- The `translation_style_hint` for the title is appended with each resume, without being deduplicated (D - Reproduced).
- The cost of submitting breakpoints grows linearly with the number of pages in the book: approximately 0.85 seconds and 3.2 MB for a 1000-page book (E - Reproduced).
- Several places in the Rust code lack `PYTHONUTF8=1`, which can cause stdout to be encoded as cp936 on Windows when not launched through the desktop shell (E - Reproduced).
- When canceling a task, the reconciliation process re-writes the entire row instead of using a CAS operation, which could revert a user-canceled task back to a pending state (C - Read Code).
- Automatic resume for streaming GLM tasks does not re-include OCR output (C - Speculated).
- Changing the concurrency of `connection_fingerprint` invalidates all breakpoints (A, E - Read Code).

## Root Causes (Common Consensus from 5 Reports)

1. **Derived values are treated as facts and used for safeguarding.**
   - The `pending_item_ids` in the breakpoint file are calculated based on the group, policy, and tags at the time of creation.
   - During a subsequent resume, the result is compared to a calculation using a different criteria. Any change in criteria (re-grouping, policy reset, version upgrade, loading cleanup) is treated as a "loss of translation."
   - Both the 2026-11-03 incident and this one fall into this category.

2. **There are at least 5 different ways to determine if a block has been translated.**
   - Breakpoints, import guards, summaries, rendering, and loading cleanup each use different fields and logic to determine translation status.
   - While each individual check may be correct, the combination of these checks creates inconsistencies.

3. **Decisions made by the model are re-calculated during each resume.**
   - This includes: domain, fixed translations, glossary, segmentation review, engine-specific skips, and classification.
   - Because the model is not deterministic, the state changes during resume, either causing a fingerprint mismatch and leading to a complete book re-translation, or triggering a safeguard and causing a complete book failure.

4. **The safeguard only has two outcomes: pass or complete book failure.** There is no "reconciliation" step, and even within the same task, a task cannot self-correct.

5. **The persistence layer lacks key elements:**
   - Unified retries on Windows.
   - Breakpoints only exist in one file; there is no `.prev` version for rollback.
   - The loading path is not read-only.

6. **Rust and Python each manage only half of the breakpoint information, and the resume protocol is implicit.** It relies on finding the most recent breakpoint file in the directory of the previous task during import.

## Design Directions (To be defined by the user)

**Block State**
- Each block should have an explicit `state`: `pending`, `translated`, `kept_origin(owner=policy|engine|model)`, `dead_letter`, `blocked`.
- A fingerprint should also be stored, indicating the original text, group, and policy used for translation.
- All writes should go through a single transformation table, which also clears out fields that should no longer exist in a particular state.
- Breakpoints, guards, summaries, and rendering should only read the `state`.

**Safeguard**
- The safeguard should be based on immutable facts: "Blocks with existing results for the same original text should not lose those results."
- The pending list should only be used for display and calculated at runtime, not for comparison.

**Freeze Model-Generated Decisions**
- Domain, fixed translations, glossary, segmentation review results, the grouping of already translated blocks, engine skips, and model-determined "keep original" decisions.
- These decisions should be written to the breakpoint directory upon the first creation and carried with the breakpoint to new tasks. Resumes should only read these values, not re-calculate them.

**Reconciliation Entry Point**
- After loading from disk and before the first commit, a unified process should handle the following:
  - Blocks with changed original text should have their results cleared.
  - Completed blocks should remain in a completed state even after policy resets.
  - Existing completed blocks should not be split when re-grouping.
- All steps that modify a page (policy, engine skip, grouping) should go through this single entry point.
- The loading path should be made read-only.

**Fingerprint Layering**
- If the "hard inputs" (original text, model version, prompt version, mode) are different, it's a truly different task. In this case, the system should "isolate old translations and prompt the user" instead of deleting them.
- If only the "soft inputs" (concurrency, timeout, credentials, rule version) are different, these changes should be logged but not affect the resume process.

**Resume Protocol (Rust)**
- New tasks should explicitly record the `resume_from` point, allowing the retry chain to find the closest breakpoint ancestor.
- Import should be an atomic operation: copy a fixed replica, verify, and then publish.
- Retry requests should provide the user with an option to "discard breakpoint and re-translate."
- A new error type `checkpoint_state_inconsistent` should be introduced for situations where the state is inconsistent, preventing retries and prompting the user to correct the issue.

**Cancellation**
- The runner should be responsible for killing the entire process tree in the `wait_with_limits` function.
- On Windows, use `OpenProcess` and `GetExitCodeProcess`.

**Persistence**
- The `retainpdf_base` should contain a single `atomic_write` operation with Windows retry and `fsync`.
- Breakpoints should preserve a `.prev` version.
- Commits should only process dirty pages.

**Testing**
- Resume tests should cover the page policy phase and both engines.
- Fingerprint stability tests should ensure that fingerprints are either identical or explicitly categorized as different in both successful and failed model scenarios.
- Windows runner tests should cover breakpoint creation/deletion, atomic writes with retries, and process determination.

## Recommended Order of Implementation

| Step | Task | Reason |
|---|---|---|
| 0 | Implement the fixes from #224: items 7 and 8; remove `domain_context` from the fingerprint, or retry with an empty domain if there's a mismatch. | This prevents Windows old tasks from completely re-translating books and truncating translations in groups with members marked as "do not translate." |
| 1 | Implement items 1, 3, 4, 5, and 6 from Level 1. | These changes address immediate, high-impact issues that cause complete failures, waste resources, or are unresolvable. |
| 2 | Implement the design for freezing model-generated decisions and the reconciliation entry point. | These are significant design changes that should be planned and documented before implementation. |
| 3 | Implement the explicit block state and transformation table, and the updated resume protocol. | This is the largest chunk of work and can be broken down into smaller, manageable pieces. |

**Reproduction Tests (in a temporary directory, not committed to the repository; move to a formal test location when needed):**

| Directory | Source |
|---|---|
| `/private/tmp/claude-501/audit-checkpoint/` | A |
| `audit-groups/` | B |
| `audit-state/` | D |
| `audit-persist/` | E |