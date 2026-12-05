> English translation of [docs/ops/planning/state-management/20261126-状态梳理-翻译流水线.md](../../../../../../docs/ops/planning/state-management/20261126-状态梳理-翻译流水线.md). The Chinese original is authoritative.

## Status Breakdown: Translation Pipeline (2026-11-26)

> Appendix: Part of [Backend State Management Design](20261126-Backend-State-Management-Design.md). Scope: Python side: Block records, breakpoints, ancillary files for model output, reading priority.
> The original text is a read-only breakdown of the proxy from 2026-11-26, snapshot 076ec527a; only the local paths were removed and the title was unified, and the conclusions were not changed.
> **The verification status, severity of each issue, and which step in the roadmap it belongs to are based on the "Issue List" in the main file.** The "repro/read code/guess" in this article are self-assessments made during the analysis.
> "Previous version" in this article refers to [Translation State Review](../translation-state/20261126-Translation%20Status%20Review.md).

Original Title: Translation Pipeline Status Map (Python Side)

- Snapshot: Read-only checkout, detached 076ec527a (includes fixes for #224 regarding run group separation and SIGALRM).
- Scope: Core `backend/translation`, `translation-classic`, `translation-agent`, `table-agent`, `toc-agent`,
  worker shell `pipeline/retainpdf_pipeline/translate/`, and the rendering side where translations are read.
- Read-only, no repository changes. Reproduction tests are in a temporary directory (8, all passed, not committed).
- Does not duplicate what is already explained in `20261126-翻译状态审查.md`; when referring to it, write "previous version #n".

Path Abbreviations (used in the following text as `File:Line`):

| Abbreviation | Actual Directory |
|---|---|
| `T/` | `backend/translation/retainpdf_translation/` |
| `C/` | `backend/translation-classic/retainpdf_translation_classic/` |
| `A/` | `backend/translation-agent/retainpdf_translation_agent_engine/` |
| `AG/` | `backend/translation-agent/retainpdf_translation_agent/` |
| `P/` | `backend/pipeline/retainpdf_pipeline/` |
| `R/` | `backend/packages/` (Rust) |

Evidence Levels: Same as in the previous version: **Reproducible** (actual function, minimal data produces error result), **Read Code**, **Guess**.

---

## 0. Overview: Where are the states located?

```
translated/                                   ← One per task (Rust retries create new tasks, then "copy" a portion from the previous task)
├── page-NNN.json                             ★ Block state's only container: A JSON array, one record per block, approximately 80 fields, no schema version
├── translation-checkpoint.v1.json            ★ Breakpoint: Identity fingerprint, stage, page_hash/todo list/item fingerprint for each page, progress
├── .translation-checkpoints/generation-N/    ★ Hard link snapshot of the latest generation of committed pages (used to revert pages from the "leading breakpoint" during retries)
├── .translation-checkpoint.lock                 Process mutex
├── translation-manifest.json                 ★ Release marker (status=complete + page list + summary)
├── domain-context.json / .raw.txt            ◆ Domain identification (model)               Copied during Rust retries
├── continuation-review-memo.json             ◆ Continuation review conclusion (model)         Copied during Rust retries
├── toc-agent.v1.json                         ◆ Table of Contents translation (model)               Not copied
├── term-base.v1.json / style-guide.v1.json   ◆ Pre-translation preparation (model, frozen)         Not copied
├── job-memory.json                           ◆ Task memory (terminology learned from translations in ordinary translations) Not copied
├── tables.v1.json                            ◆ Table translation result (model)           Not copied
├── agent/                                    ◆ Entire state of the agent engine (reading, terminology, per-page results, progress) Not copied
├── translation-request-journal.v1.jsonl      ○ Request lifecycle log (requests with unclear results) Copied during Rust retries
├── revisions.v1.jsonl / .translation-revision-intent.v1.json  ○ History of translation edits and two-stage commit intent   Not copied
└── translation-qa / debug index …            ○ Reports, purely derived
Global (cross-task): _translation_unit_cache/、_agent_request_cache/、_domain_context_cache/ (90-day TTL)
```

★ = Within the breakpoint protocol; ◆ = Decisions made by the model, outside the breakpoint protocol; ○ = Logs or reports.

In one sentence: **The truth is only in the block records in the page file**, but the block record also contains a copy of the input (original text, layout), orchestrated intermediate results (grouping, units), policy labels,
three layers of translations, status, and diagnostic logs; the breakpoint projects a portion of this into a "to-do list" for monitoring; the model's decisions are scattered in 7 ancillary files,
5 of which are not carried over during retries.

---

## 1. Status List

The "retry" column is divided into two types: **Same-task retry** (same output directory, process restart) and **Cross-task retry** (Rust creates a new task, `R/retainpdf-runner/src/job_runner/translation_checkpoint_resume.rs:17-104` copies pages, snapshots, breakpoints, and three ancillary files).

### 1A. Block Records (`page-NNN.json` each line)

| Status | Location | Truth/Derivative | Writer | Reader | Value and Conversion | How to handle retry | Model Output? |
|---|---|---|---|---|---|---|---|
| Identity and Geometry: `item_id` `page_idx` `block_idx` `bbox` `lines` `reading_order` | Top of record | Derived from document.v1 | `T/core/payload/template_records.py:157-222` (creation); `template_sync.py:77-101` (overwritten each time a page is read) | All | `item_id = p{page}-b{block}`; if the block number changes, it is treated as a new block (the old record is cut off `translations.py:121-128`) | Overwritten from the document each time it is loaded | No |
| Original Text: `source_text` `source_line_texts` `text_flow` `toc_entries` | Same as above | Derived from document.v1 | `template_sync.py:84-98` | Template, context window, memo summary, rendering | Free text | Overwritten each time it is loaded; **Does not clear translations** (even if the original text changes, the translation remains) | No |
| Semantic Contract Fields: `block_kind` `block_class` `layout_role` `semantic_role` `structure_role` `policy_translate` `asset_id` `raw_block_type` `normalized_sub_type` | Same as above | Derived from document.v1 | `template_records.py:127-148`, `template_sync.py:77-80` | Policy, classification, rendering; if missing, the entire page is rebuilt ( `translations.py:113-116`) | Enumeration | Overwritten each time it is loaded | No |
| `metadata` (including `fixed_translation`, `fixed_translation_source`, `continuation_hint`, and several provider warnings) | Same as above | Derived from document.v1 + the result of the current directory agent | `template_sync.py:102-104`; fixed translations are first written to the in-memory document `T/workflow/fixed_translations.py:42-61` | Fast path for fixed translations `C/services/fast_path/*`, agent `A/agent_flow.py:431` | White list bridge `T/core/ocr/json_extractor.py:125-156` (rendering has a separate copy `P/render/workflow/source_page_records.py:~125-157`) | **Overwritten completely each time it is loaded**: Fixed translations change with the result of the current directory agent; hints written in the strategy stage are erased and rewritten | Yes (for fixed translations) |
| `ocr_continuation_*` (6), `provider_*` (13) | Same as above | Derived from metadata | `template_records.py:76-124`, `template_sync.py:156-163` | Continuation rules, zones | Enumeration/Boolean | Overwritten each time it is loaded | No |
| `math_mode` | Same as above | Derived from request (agent forces direct_typst) | `template_sync.py:120,135-137` | All | `direct_typst`/`placeholder` | Overwritten each time it is loaded; clears translations | No |
| Protected Original Text: `protected_source_text` `formula_map` `protected_map` | Same as above | Derived from segments | `template_records.py:151-155`; direct_typst synchronizes each time `template_sync.py:25-48,138-139`; **placeholder is only written when the field is missing** `template_sync.py:105-134` | Segmentation, request, validation, rendering | Placeholder `<fN-xxx/>` | direct_typst is recalculated; placeholder **does not recalculate with the original text** (even if the original text changes, the old placeholder text is used) | No |
| `mixed_original_protected_source_text` `mixed_literal_action` `mixed_literal_prefix` | Same as above | Dead field (no field is set as non-null); only `policy_mutations.py:25-31` resets it | Same as above | `apply.py:202-220`, de-duplication signature | Always empty | Reset each time the policy is reset | No |
| Layout Area: `layout_mode` `layout_split_x` `layout_zone` `layout_zone_rank` `layout_zone_size` `layout_boundary_role` | Same as above | Derived (geometry + provider fields) | `T/core/orchestration/zones.py:133` | Continuation rules, review filters | Enumeration | Recomputed each time it is loaded | No |
| Continuation: `continuation_group` `continuation_prev_text` `continuation_next_text` `continuation_decision` `continuation_candidate_prev_id/next_id` | Same as above | **Derived + Model**: Rules first clear and recalculate (`T/services/continuation/state.py:23-29,385`), the model reviews and connects ( `pairs.py:36-90`), #224 is further split (`T/core/orchestration/units.py:39-85`) | See above | Grouping, unit, context, rendering, Rust reader | decision ∈ `""`/`joined`/`provider_joined`/`review_joined`/`candidate_break`/`kept_translated` | Cleared and recalculated each time; review conclusions are preserved using memo (if the summary matches, it is used), and if not remembered, the model is asked again | Part of the model's output |
| `candidate_pair_prev_id/next_id` | Same as above | Derived, **written only, not read** | `T/core/payload/parts/common.py:105-106` | None | Same as candidate field | Rewritten each time | No |
| Summary Group: `translation_group_id` `translation_group_kind` `translation_group_strategy` | Same as above | Derived; **frozen after translation** | `T/core/orchestration/abstract_groups.py:81-127` | Grouping (priority over continuation group `common.py:45-56`), rendering cuts by block | `abstract:<first block>` / `abstract` / `aggregate_geometry` | Recalculated each time, but if the group has translations, it does not change | No |
| Unit: `translation_unit_id` `translation_unit_kind` `translation_unit_member_ids` | Same as above | Derived from group | `common.py:89-151`; `translation_units.py:37-107`; `units.py:100-113,256-265`; `apply.py:221-224` (single block result is temporarily marked as a group) | To-do, write-back, rendering, Rust reader (recognized as a group if the number of members ≥ 2) | `__cg__:<group number>` / block number; `single`/`group` | Recalculated each time; read as a single page during loading (see §5 N5) | No |
| Unit Original Text: `translation_unit_protected_source_text` `translation_unit_formula_map` `translation_unit_protected_map` `translation_unit_formula_before`, and redundant `group_protected_source_text` `group_formula_map` `group_protected_map` | Same as above | Derived; original text of the group is written **only when creating a to-do unit** `units.py:188-265` | Same as above, also `_reset_group_item_to_single` `units.py:100-113` | De-duplication signature, unit cache key, final rescue, revision verification, original text of the rendering group, Rust reader | Combined text | Rewritten only for "groups that are not yet translated"; groups that have been translated will revert to the original text of the block when read ( §5 N5) | No |
| Policy Trio: `classification_label` `should_translate` `skip_reason` | Same as above | **Half truth, half derivative**: Default from template (`template_records.py:50-73`) → Reset policy → Rules/model/engine re-mark | Leak funnel `T/core/payload/parts/policy_state.py:21-51`; bypass the funnel `template_contract.py:80-82` | To-do, gateway, rendering, Rust | Label prefix `skip_*`/`code`/`review*`/`translate*` will be reset; `skip_model_keep_origin`+`kept_origin`+False is frozen; `llm_reconstructed_garbled` is retained naturally, not in the prefix; `""` does not change | Policy stage `reset_policy_state` (`policy_mutations.py:22-53`) recalculates; only the above two are preserved | Indirectly |
| `final_status` | Same as above | **One truth, one derivative** (the other is in diagnostics) | Funnel `T/core/payload/parts/final_status.py:51-61`; bypass the funnel `result_status.py:13-18` | Gateway, commit blocking, agent skip judgment, rendering (only looks at `failed`), Rust | `""`/`translated`/`partially_translated`/`failed`/`kept_origin`; only "observe" degradation (translated→failed) does not block | Preserved; may be cleared when read (previous version #3); not affected by policy reset (so `should_translate=True`+`kept_origin` can occur) | Indirectly |
| Three-layer translations: `translation_unit_protected_translated_text`/`translation_unit_translated_text` (unit level), `group_protected_translated_text`/`group_translated_text` (group level, = redundant copy of the unit level), `protected_translated_text`/`translated_text` (block level) | Same as above | **Truth**: Protected unit level + block level; the reduction level (level without protected) is derived | `T/core/payload/parts/apply.py:109-300` (model result, reconstruction of garbled text, revision); `policy_state.py:12-18` (title preserves the original text and copies it into the translation); `clear_translation_fields` `common.py:190-192` | To-do (`common.py:167-187`), gateway (`T/artifacts/status.py:43-54`), rendering, Rust | Member of the group: unit level = entire group, block level = a segment cut out; for a single block: the two levels are the same (different when the prefix is mixed); reconstruction of garbled text: all 6 fields are written to the entire group | Preserved; the path that is cleared: reading, basic skip, `mark_policy_skip`, group level is refreshed and cleared to a single page | Yes |
| `translation_diagnostics` | Same as above | **Log + status mixed**: `final_status`, `dead_letter`, `route_path`, `fallback_to`, `degradation_reason`, `error_trace`, `history`, `manual_revision_*`, `agent_*` | Entire replacement: `apply.py:142,163,191,226`, `result_status.py:13-18`; append merge: `T/core/payload/parts/diagnostics.py:16-23` (agent, final rescue, revision, reconstruction of garbled text) | `item_final_status` ( **read diagnostics first**), dead letter count `T/artifacts/io.py:73`, judgment to allow not to skip `status.py:70-85`, Rust debug list | Free structure | Preserved; old keys may not be cleared when merged | Partially |
| `translation_style_hint` `translation_structure_kind` | Same as above | Derived (title, structured block hints) | `T/services/policy/title_rules.py:11-22`, `hints.py:15-36` | Hint words, **unit cache key** `C/llm/shared/cache.py:116-117` | Text | Appended each time it is retried (previous version already mentioned repetition); the result is that the cache key changes each time | No |
| Context Window: `translation_context_before/after/mode` | Same as above | Derived (original text of neighboring blocks) | `T/services/context/windows.py:136` | Hint words, cache key | Text | Recomputed each time it is loaded | No |
| `group_split_reason` | Same as above | Derived (splitting a group) | `units.py:113` | Only in diagnostics | `formula_heavy_group` etc. | Cleared once written | No |
| `toc_page_label_held`, `render_*`, `_render_*` | **Only in the rendering copy** | Derived | `P/render/layout/payload/toc_page_labels.py:39-47`, `render_item.py:68-84` | Rendering | — | Recomputed each time rendering is performed, and is not written back to the page file | No |

### 1B. File-level Status

## 2. A Field with Multiple Meanings

| Field | Meaning 1 | Meaning 2 | Meaning 3 |
|---|---|---|---|
| `final_status` | Whether a page has been translated. | Whether a page has been validated. | Whether a page has been committed. |
| `keep_origin` | Whether the original text of a page should be kept. | Whether the original text of a page should be used for translation. | Whether the original text of a page should be used for repair. |
| `mark_policy_skip` | Whether a page should be skipped by the policy. | Whether a page should be skipped by the agent. | Whether a page should be skipped by the human translator. |
| `should_translate` | Whether a page should be translated by the model. | Whether a page should be translated by the agent. | Whether a page should be translated by the human translator. |
| `mark_keep_origin` | Whether a page should have its original text kept. | Whether a page should have its original text used for translation. | Whether a page should have its original text used for repair. |
| `translation_unit_formula_before` | The original text of a unit of text. | The text of a unit of text that should be translated. | The text of a unit of text that should be used for context. |
| `translation_group_*` | The original text of a group of units of text. | The text of a group of units of text that should be translated. | The text of a group of units of text that should be used for context. |
| `layout_*` | The layout of a page. | The layout of a group of units of text. | The layout of a translation unit. |
| `pending_translation_items` | A list of units of text that should be translated. | A list of units of text that have been translated. | A list of units of text that have been completed. |
| `completed_item_count` | The number of units of text that have been translated. | The number of units of text that have been completed. | The number of units of text that have been committed. |
| `last_committed_unit` | The last unit of text that was translated. | The last unit of text that was committed. | The last unit of text that was published. |
| `snapshot_path` | The path to the snapshot of the page. | The path to the snapshot of the project. | The path to the snapshot of the system. |
| `published_page_hash` | The hash of the published page. | The hash of the page that was translated. | The hash of the page that was committed. |
| `progress` | The overall progress of the translation project. | The progress of a specific page. | The progress of a specific unit of text. |
| `committed_pages` | A list of pages that have been committed. | A list of pages that have been published. | A list of pages that have been finalized. |
| `committed_pages_event` | An event that indicates that a page has been committed. | An event that indicates that a page has been published. | An event that indicates that a page has been finalized. |
| `manifest` | A list of all the files that are part of the translation project. | A list of all the pages that have been translated. | A list of all the units of text that have been completed. |
| `domain-context.json` | A file that contains information about the domain of the translation project. | A file that contains information about the pre-processing steps that have been taken. | A file that contains information about the translation model that has been used. |
| `continuation-review-memo.json` | A file that contains information about the memo that was used for the continuation review. | A file that contains information about the feedback that was given during the continuation review. | A file that contains information about the decisions that were made during the continuation review. |
| `toc-agent.v1.json` | A file that contains information about the table of contents that was generated. | A file that contains information about the translation of the table of contents. | A file that contains information about the decisions that were made about the table of contents. |
| `term-base.v1.json` | A file that contains a list of terms and their definitions. | A file that contains information about the style guide that was used for the translation. | A file that contains information about the pre-processing steps that were taken. |
| `job-memory.json` | A file that contains information about the terms and phrases that have been learned from the translations. | A file that contains information about the translation history. | A file that contains information about the decisions that were made during the translation process. |
| `tables.v1.json` | A file that contains information about the tables that have been translated. | A file that contains information about the translation of the tables. | A file that contains information about the decisions that were made about the tables. |
| `agent/fingerprint.json` | A file that contains the fingerprint of the agent. | A file that contains information about the agent's status. | A file that contains information about the agent's run. |
| `translation-request-journal.v1.jsonl` | A file that contains a log of all the translation requests that have been made. | A file that contains information about the status of the translation requests. | A file that contains information about the decisions that were made about the translation requests. |
| `revisions.v1.jsonl` | A file that contains a log of all the revisions that have been made to the translations. | A file that contains information about the intentions behind the revisions. | A file that contains information about the decisions that were made during the revision process. |

This table is not exhaustive, but it provides a good overview of some of the most important fields and their multiple meanings. It is important to understand these nuances in order to correctly interpret the data and make informed decisions.





```json
{
  "schema": "translation_decisions_v1",
  "document": {"normalized_document_sha256": "...", "page_count": 1032},
  "domain": {
    "status": "ok",
    "value": {
      "domain": "...",
      "summary": "...",
      "translation_guidance": "..."
    },
    "model": "...",
    "decided_at": "..."
  },
  "fixed_translations": {
    "status": "ok",
    "source": "toc_agent",
    "input_sha256": "...",
    "complete_document": true,
    "items": {"p003-b004": "Chapter 1 ..."}
  },
  "continuation_review": {
    "pairs": [
      {
        "prev": "p027-b011",
        "next": "p028-b003",
        "digest": "...",
        "join": true,
        "decided_at": "..."
      }
    ]
  },
  "frozen_units": {
    "__cg__:cg-12": {
      "members": ["p027-b011", "p028-b003"],
      "reason": "translated"
    }
  },
  "artifacts": {
    "term_base_sha256": "...",
    "style_guide_sha256": "...",
    "agent_reading_sha256": "..."
  }
}

- **Writing Style:** Additive, atomic replacement. Decisions are written down as soon as they are made (not at the end of a stage).
- **Continuation:** Use the data as it is read, without asking the model again.
- **Checkpoint IDs:** The checkpoint IDs **do not include** the hashes of these decisions. They are not inputs but intermediate, frozen results.
- **Rust Copying:**  Change the copying process from a direct copy to a checklist. Python maintains `translated/resume-set.v1.json`, listing the "files and directories to carry across tasks": `decisions.v1.json`, `agent/`, `tables.v1.json`, `job-memory.json`, `term-base.v1.json`, `style-guide.v1.json`, `toc-agent.v1.json`, `revisions.v1.jsonl`, `memo`, request logs. Rust copies based on the checklist and no longer hardcodes filenames (fixed in N4, also fixes the cross-task part of #2).

### 6.5 Reconciliation Entry Point: `reconcile()`

After `TranslationCheckpointSession.acquire` and before the first `update`, run a full, flat pass of the entire document:

1. **Read:** Load the page files in read-only mode. Do not clean, migrate, or refresh on a per-page basis (remove `translations.py:83,144` refresh and `template_sync.py:171-174` re-hashing; if a page's JSON is corrupted, restore it from a snapshot before rebuilding it, and log the issue).
2. **Original Binding:** Calculate the `source_sha` for each block. If there is a `result` and the `basis.source_sha` does not match, then `invalidate("source_changed")`. This is the only way a translation can "disappear," and it also fixes issue #12.
3. **Grouping:** First, apply the `frozen_units` (groups that have already been translated are grouped based on the recorded members and are not re-grouped). Then, run the rules and memo, only grouping blocks that have not been frozen. If a new group encounters a block with a `result`, split it according to the rules in #224.
4. **Strategy:** Re-calculate only blocks where `kept.owner ∈ {policy, document}`; do not modify blocks with a frozen owner.
5. **Quality Labeling:** Mark `$` pairs as inconsistent, or JSON structure issues, as `quality=suspect`, and add them to the backlog (low-priority re-translation). **Do not delete the translations** (fixes issue #3 and N11).
6. **Report:** Generate `reconcile-report.v1.json`, listing the number of blocks that were invalidated, split, or had their strategy changed, and which blocks were affected.  Add a single line to stdout summarizing the changes, so the front end can display "12 original blocks changed during continuation, which have been re-queued."
7. **Single Submission:** Write the reconciled state as the new baseline in the checkpoint. The guard only becomes active after this submission.

Change the page strategy stage, agent skips, and the re-organization in each round of streaming to call the corresponding steps of `reconcile` instead of modifying individual pages.

### 6.6 Guards and Fingerprints

- **Guards:** Change from comparing the "backlog" to checking invariants.
  - Each block in the checkpoint stores `result_fp = sha(unit.id, basis, unit_text, member_text)` (expand the current `item_fingerprints`).
  - Invariant: For blocks that had a `result_fp` in the previous generation, either the `result_fp` must be the same in the current generation, or there must be an invalidate record for it in the reconciliation report.
  - The backlog is only used for display and is not used for calculation.
  - Projection functions must be pure functions: split `pending_translation_items` into "create unit (write)" and "list backlog (read-only)" (fixes N6).
- **Fingerprint Layering:**
  - Hard inputs (isolation of old translations and a prompt if they do not match): document sha (or block's `source_sha`), target language, `mode`, `math_mode`, engine and its identity, model, term base.
  - Soft inputs (only record): `batch_size`, `classify_batch_size`, concurrency, rule text version, domain identification, pre-translation (already frozen) (fixes N9).
- **Identity Calculation:** Use only fields that can be serialized in JSON, explicitly list the whitelist, and do not use `vars(policy_config)`.

### 6.7 Migration Steps (each step can be merged or rolled back individually)

| Step | Action | Compatibility | Acceptance |
|---|---|---|---|
| 0 | Fix a few minor issues, without changing the structure: N1 (pending replication), N2 (write memo after each critique; transient failures only allow the rules conclusion for that batch), N5 (read pages without per-page refresh), N8 (`reclassify` goes through the revision entry or breaks the checkpoint), N11 (synchronize `final_status` after JSON shell unboxing); Rust imports and copies `agent/`, `tables.v1.json`, `job-memory.json`, `toc-agent.v1.json`, `term-base.v1.json`, `style-guide.v1.json` | No change to the reading side | All "continuation regressed" scenarios from the previous version and this document pass, and both engines are covered |
| 1 | Add a write-only `state` projection: Before each `save_pages`, `infer_state(item)` derives the `state` from the old fields and writes it in; also write `decisions.v1.json` (initially, this is just a mirror of the existing cache file) and `resume-set.v1.json` | No change to the reading side; for old tasks, add the `state` during the first save | Attribute tests: For existing test fixtures, `infer_state` and the old judgments of the reading side are consistent (expose inconsistencies from §2.3 as a list of test failures) |
| 2 | Unify the reading interface: `block_view(item)` returns `status / member_text / unit_text / source / unit`; the checkpoint, guard, summary, rendering loading, agent, and revision on the Python side are all changed to read this; `value_extract.rs`, `live_translation.rs`, and `index.rs` in Rust are changed to "read `state` if it exists, otherwise use the old priority" | Use the new path if `state` exists, otherwise revert to the old path | Each line in §2.3 has a test |
| 3 | Reconciliation entry point goes live; change disk reads to read-only; strategy, agent skips, and streaming re-organization are changed to call the steps of `reconcile`; `decisions.v1.json` becomes the source of truth (domain, pre-translation, review, frozen groups, model keep) | For old tasks, the first time reconciliation is run, `basis.inferred=true`: The basis is claimed based on the "current original text", **no old translations are invalidated** because of a missing basis | All "continuation regressed" scenarios from the previous version and this document pass, and both engines are covered |
| 4 | Consolidate writing: All `mark_*`/`apply_*` are changed to `transition()`; old fields are only written by `project_legacy_fields`; downgrade in `final_status.py` changes from observation to interception | Old fields are still written; no impact on Rust or the front end | Add an architectural check: Do not directly write `final_status` outside of `policy_state.py` and `apply.py`, and 6 translation fields |
| 5 | Checkpoint v2: Each block has a `result_fp`; guards are changed to invariants; fingerprint layering; page files are wrapped in `translation_page_v2` | Rust recognizes both v1 and v2; Python runs the v1 guard once after reading a v1 checkpoint and writes v2 after submission | Run checkpoint creation and retrieval on the Windows runner |

**Method for Maintaining Compatibility with Old Checkpoints**

- **Old page files (without `state`):** Derive the `state` from the old fields using a fixed inference table.
  - If `should_translate=False` → kept, owner is mapped from the label: `skip_model_keep_origin` → model, the three categories for the agent → engine, and the rest → policy.
  - If there is a translation at the block or unit level → translated.
  - If `final_status=failed` and the diagnosis contains `dead_letter`/`dlq` → dead_letter.
  - Otherwise → pending.
  - The inferred `basis` is marked as `inferred=true`, and the current original text is used to claim the basis for the first reconciliation.
- **Old checkpoint v1:** Read and compare `pending_item_ids` as before. Before comparison, run reconciliation and treat the reconciled backlog as the "previous" one, so that no old translations are regressed due to changes in the interface. Then, write v2.
- **Old fingerprints:** Calculate both the old fingerprint and the layered fingerprint.
  - If the old fingerprint is the same → continue.
  - If the old fingerprint is different but the hard inputs are the same → also continue (this is the case that needs to be fixed), and add a line to stdout indicating the soft input difference.
  - If the hard inputs are different → isolate the old translation (move it to `result_stale`), do not delete the page file, and prompt the user.
- **Agent state directory:**
  - The fingerprint is changed to "engine identity + document" and no longer includes each block's `translate`/`group`.
  - When replaying, write back only blocks where `state.status=pending`, and do not overwrite translated blocks (also do not overwrite user edits, fixes issue #11).
  - Change the page key to the page number (the old `NNNN` list index is recorded in a mapping in `fingerprint.json`, and the old directory is converted when reading).
```