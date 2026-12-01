> English translation of [docs/core/translation/editorial-agents.md](../../../../../docs/core/translation/editorial-agents.md). The Chinese original is authoritative.

# Translation Editorial Department: Multi-Agent Workflow (Design Draft)

Status: Design finalized (2026-10-09), not yet started. This will replace the current linear pipeline for "premium translation"; the "standard" and "consistent terminology" tiers will remain unchanged.

## Why the Change

The current premium translation process is a linear pipeline:

```text
Terminology pre-scan → Style guide → Translation → Proofreading → Error detection → Modification (one round) → Typesetting
```

During a test run on "Theorems of Molecular Quantum Mechanics" (34 pages, 330 passages) on 2026-10-09, issues arose due to the workflow:

- Problems discovered later could not be easily traced back to the initial stages: A sentence was omitted in the initial translation, and "$D_e$" was written as "$R_e$". These errors could only be corrected through "point corrections," which were often blocked by placeholders in the equations, leaving the errors in the final product (while the corresponding passages in the standard translation were correct).
- No one reviewed the terminology list: 367 terms were collected, including names, journals, and book titles, all of which were locked. The premium translation team transliterated names in the bibliography and changed "J. Chem. Phys." to "《化学物理杂志》".
- Inconsistent terminology: The term "force theorem" was used in the terminology list, while the error detection phase used "Virial theorem," leading to inconsistent usage throughout the document.
- Problems were only addressed through "patches": There was no mechanism for re-translating entire sections or assigning tasks to different specialists.

## Principles

1. **Division of Labor:** Seven roles, each responsible for specific tasks; **only designated roles can modify specific elements** (only the terminology specialist can modify the terminology list, only translators and revisers can modify the translation, and all changes must pass quality control).
2. **Collaboration via a ledger, not direct communication:** Each task is a record in the ledger, with clear assignment and tracking of results. We avoid multiple models engaging in free-form discussions (which is costly and often leads to unnecessary additions to the translation).
3. **Quality control is the arbiter, not self-assessment by the models:** Each modification is re-checked to ensure it improves quality, not just changes something.
4. **Bounded Scope:** There is a limit to the number of modifications/re-translations allowed per passage. If the limit is reached, the task is assigned to a human. The time spent is tracked, but there is no hard limit (unless explicitly requested), and the process can be stopped at any time.
5. **Resumable:** The ledger is saved, allowing the process to be resumed from where it was interrupted. Completed and finalized sections are not re-processed.

## Roles

| Role | Responsibilities | Reads | Can Modify | Parallel |
|---|---|---|---|---|
| Editor (Model) | Assigns sections, distributes tasks, monitors progress, resolves disputes, decides when to finalize; makes decisions within the defined rules. | Ledger summary (not the full text) | Task assignment, dispute resolution | 1 |
| Terminology Specialist | Pre-scans terminology and approves: categorizes terms into professional terms, names, institutions, publications, and general terms; answers terminology questions; handles requests to change terminology. | Original text, terminology list, questions | **Terminology list** (only) | 1 |
| Translator | Translates sections; asks the terminology specialist for clarification when unsure; does not define terms independently. | Original text, frozen terminology list and style guide | Their assigned section's translation | Multiple |
| Proofreader | Proofreads completed sections, reporting only accuracy issues, and must cite the original and translated passages. | Original text, translation, terminology list, quality control results | Can only create issue tickets | Multiple |
| Revisor | Addresses issue tickets, decides whether to make local changes or re-translate entire sections, or explains why a change is not necessary. | Issue tickets, original text, translation, terminology list | The translation of the sections flagged in the issue tickets | 1–2 |
| Typesetter | Handles passages that cannot be typeset: creates shortened versions, selects the version that fits without changing the meaning. | Typesetting report, original text, translation | The translation of the passages flagged in the issue tickets | 1 |
| Quality Control (Program) | Checks each modification: numbers, placeholders, terminology, omissions, citations, punctuation, typesetting. | Original text, translation, terminology list | None (only judges) | — |

The terminology specialist defines how each type of term is handled: professional terms are locked with a specific translation and annotated on first appearance; names, institutions, journals, and publications are kept in the original language without being translated; general terms are not included in the terminology list.

## Ledger

`<task directory>/editorial/ledger.jsonl` (append only) + `state.json` (current state snapshot, can be used to replay the ledger). Each record includes: `id`, `from`, `to`, `at`, `refs` (related passages, sections, records), `kind`, and content.

| kind | Sender → Receiver | Content |
|---|---|---|
| `section.assign` | Editor → Translator / Proofreader | Which section (page range, list of passages) |
| `term.query` / `term.answer` | Translator → Terminology Specialist | How to translate a specific term; answers are cached, and the same question is asked only once |
| `term.change_request` / `term.decision` | Proofreader, Revisor → Terminology Specialist | Suggestion to change the terminology list; the terminology specialist decides, and if they cannot, it is passed to the editor |
| `issue.open` | Proofreader, Quality Control → Revisor | Passage, category, severity, original text excerpt, translated text excerpt, explanation |
| `issue.resolve` | Revisor → Ledger | `patched` / `retranslated` / `wontfix` (with explanation); includes quality control results |
| `issue.escalate` | Revisor, Editor → Human | Exceeds the number of allowed changes or cannot be resolved; goes to the "waiting for human review" queue |
| `dispute` / `ruling` | Any role → Editor | Contradictions (e.g., between the proofreader and the terminology list); the editor makes the final decision |
| `layout.request` / `layout.resolve` | Editor → Typesetter | Passages that cannot be typeset |
| `section.status` | Editor | Status changes for a section |

## Workflow

```text
Preparation: Terminology specialist pre-scans candidate terms → categorizes and approves → freezes the terminology list; style guide
          └─ Editor reviews (optional: human confirmation)
Translation: Editor assigns sections to translators (parallel); translators ask the terminology specialist for terms; each section is proofread after translation
Proofreading: Each translated section is assigned to a proofreader (parallel), who create issue tickets
Revision: Revisor addresses issue tickets → quality control → retries if not accepted, and if the limit is reached, assigns to a human
Typesetting: Rendering → typesetting report → Typesetting agent handles passages that cannot be typeset → re-rendering
Completion: Editor reviews the entire ledger: unresolved issues, "waiting for human review" list → finalization, output of the editing report
```

Each section progresses independently: While section 3 is being proofread, section 5 can be in the translation phase.

### Status of a Translated Passage

```text
To be translated → Translated → Proofread ─ Clean → Finalized
                   └ With issues → In revision → Proofread … (maximum N times) → Waiting for human review
```

Revision branching (the revisor agent chooses based on defined rules, without exceeding the scope):

| Issue | Default Action |
|---|---|
| Omissions, missing numbers/formulas (serious) | Re-translate the entire section, including the explanation of what was missed in the previous translation |
| Mistranslation | Point correction; if it cannot be corrected (e.g., due to placeholders or repeated passages), re-translate the entire section |
| Terminology mismatch | Directly correct according to the terminology list, without involving the model |
| Untranslated English citation labels | Automatically correct according to the rules (already implemented) |
| Proofreading opinions that conflict with the terminology list | Do not change; pass to the terminology specialist / editor |
| Cannot be typeset | Assign to the typesetter |

## Hard Rules

- Only the terminology specialist can change locked terminology; any modification that changes a locked term will result in automatic failure by quality control.
- Proofreader issue tickets must cite the exact passage in both the original and translated text; tickets without a citation will be rejected.
- Revisions must pass quality control after each change; the number of issues can only decrease; new issues result in a rollback.
- A maximum of 2 modifications and 1 re-translation are allowed per passage (configurable); if the limit is reached, it is assigned to a human.
- References, names, journals, etc., which should be "kept in the original language," cannot be translated by any role.

## Concurrency and Locking

- Translators and proofreaders work in parallel by section, with concurrent requests for passages within a section (using the existing concurrency settings).
- Only one role holds the write lock for a passage at a time; changes are written back using the existing `revise_translation_item` interface, preserving revision history.
- The editor and terminology specialist are single instances, processing records in the ledger queue.

## Cost

- Estimated (to be measured and calibrated): Approximately 3 times the cost of standard translation: 1x for translation, approximately 0.6x for proofreading, approximately 0.3x for revision (based on the number of issues), and approximately 0.4x for terminology pre-scanning and approval, with a small portion for editor decision-making per section.
- Actual measurement on 2026-10-09: Premium refinement (error detection + modification) for 330 passages cost approximately 200,000 tokens.
- There is no hard limit by default; an estimate is provided based on page count before starting, and the ledger tracks time spent in real-time; the process can be stopped at any time, and finalized sections are preserved.

## Relationship with Existing Code

| Existing | In the Editorial Department |
|---|---|
| Terminology pre-scan: `services/preparation/term_prescan.py`, Style guide: `style_guide.py` | Terminology specialist's tools; a new approval step is added after pre-scanning |
| Translation execution: `workflow/execution*.py`, Batch scheduling | Translator's tools (called per section) |
| Deterministic checks: `services/quality/qa/` | Quality control |
| Error detection: `services/refine/review.py` | Core of the proofreading phase |
| Point correction: `services/refine/fix.py` / `edits.py`, Rule correction | Revisor's tools |
| Revision write-back: `workflow/revision.py` | The only entry point for modifying translations |
| `services/agents/` (terminology matching, program quality control, translation repair) | Integrated into the tools for each role |
| Typesetting report: `fit_report.v1.json` | Input for the typesetting agent |
| Terminal agent (fx), Book details | Reads the ledger to display progress, handles the "waiting for human review" queue |

## Role Models

Each role (editor, terminology specialist, translator, proofreader, revisor, typesetter) has a set of model configurations: service provider, model, API protocol (OpenAI format / Anthropic format), thinking depth (automatic / off / shallow / medium / deep / very deep). The models used for roles that are not explicitly configured are the same as those used for translation. The recommended default thinking depth is:

| Role | Thinking Depth | Reason |
|---|---|---|
| Editor | Deep | Decision-making involves less content, but significant impact |
| Terminology Specialist | Medium | Requires judgment for categorization, but the volume is not large |
| Translator | Automatic | Large volume; thinking is not necessary for translation |
| Proofreader | Medium | Requires reasoning to identify errors |
| Revisor | Shallow | Local changes; the scope is already defined |
| Typesetter | Off | Only shortening |

The protocol and thinking depth are already task parameters (`translation.api_protocol` / `translation.thinking`, see `docs/api/04-翻译/01-翻译参数.md`) and configuration options in `~/.retainpdf`; the explicit specification for each call is possible, so the same model can be configured with different thinking depths for different roles.

## Phasing

1. **API Protocol and Thinking Depth** (already completed, see the merge before the first phase): OpenAI / Anthropic protocols, six levels of thinking depth, task parameters, configuration, command-line, settings page, and detection interface have all been integrated.
2. **Run the Core Workflow:** Ledger + Editor (model-based decision-making, within defined rules) + Terminology Specialist (including approval) + Translator (reusing existing translation) + Quality Control + Revisor (entire section re-translation, point correction, rule correction). Compare with the current premium translation process on the same section.
3. **Proofreading and Dispute Resolution** (already completed, see below): Parallel proofreading, terminology change requests, proofreading review, terminology inspection, and the "waiting for human review" list are integrated into the book details and terminal agent.
4. **Typesetting and Interface:** Typesetting agent; role model configurations are added to the settings page; cost estimation and real-time tracking are added to the interface.

## Actual Implementation in the First Phase

- Tier: `preparation=editorial` (terminology specialist approval) + `refine=editorial` (editorial department main loop); existing tiers remain unchanged. Parameter details are in `docs/api/04-翻译/01-翻译参数.md`.
- Terminology Specialist: `retainpdf_translation/services/preparation/term_review.py`. After pre-scanning, terms are approved in batches and categorized (professional terms are locked, publications are kept in the original language, names and institutions are not forced to be translated, general terms are excluded). Annotations are added only to professional terms marked for annotation; quality control uses the same criteria. Translation questions for the terminology specialist are deferred to the second phase.
- Main Loop: `retainpdf_translation/workflow/editorial.py`, pure logic in `retainpdf_translation/services/editorial/` (ledger, editor's rule box, entire section re-translation). The translator reuses the existing whole-book translation; the proofreader reuses the error detection from the premium process; the revisor reuses the point correction from the premium process for local changes, and the entire section re-translation is a new feature; quality control reuses the deterministic QA.
- Simplifications for the first phase:
  - Disputes are resolved by rules (all based on the terminology list); requests to change the terminology list are deferred to the second phase.
  - Sections are processed in sequential batches, not in parallel; there is no parallel processing of multiple sections.
  - The editor and proofreader use the same connection (the proofreader does not have a dedicated model, which will be added in the third phase); each role has separate models.
  - Modified passages are not subject to proofreading review; issues identified by the proofreader are considered resolved when the changes are accepted (consistent with the premium process).

## Actual Implementation in the Second Phase

- Parallelism: Proofreading, editor, revisor, and terminology specialist model requests are processed in parallel by batch (up to 4 concurrent requests), with the results processed in the order of the batches; translation of passages remains a serial process. The usage for each request is tracked in its own diagnostic object, not in the ledger.
- Terminology change requests: When the proofreader and the locked terminology conflict, the request is passed to the terminology specialist (using the translation model) for resolution (maintain, change to a new translation, or assign to a human). When the terminology is changed, the terminology list is updated (a change history is recorded), long entries are updated consistently, and passages using the old translation are automatically updated according to the rules (without involving the model). User terminology entries are always maintained.
- Proofreading review: After each round, passages that have been modified and accepted are returned to the proofreader for review; new issues are added to the next round; issues remaining after the final round are added to the "waiting for human review" list.
- Terminology inspection (replaces "translator asks the terminology specialist during translation"): Quality control reports "the same English word is translated differently in some places" are passed to the terminology specialist for standardization across the entire document. Real-time questions are less efficient than the post-inspection approach.
- "Waiting for human review" list: Displayed on the book details page ("N passages require your confirmation") and can be expanded (removed from the book details page on 2026-11-18; the `stage-actions` still lists `refine`, and the refinement records for old tasks are still displayed); the terminal agent's `translation issues` provides `needs_human`, `term_changes`, and `term_patrol`, which must be shown to the user first.
- Still to be implemented: Sequential processing of sections (currently, all sections are processed in parallel); editor's dispute resolution (if the terminology specialist cannot decide, it is passed to a human); separate model configurations for each role (third phase).

## Final Decisions

1. The editor will use model-based decision-making in the first phase, within the defined rules and constraints.
2. Each role can be configured with different models, protocols, and thinking depths, with the default being the same as the translation model.
3. The "waiting for human review" list will be displayed only after the entire document has been run, not intermittently.
4. By default, the terminology list will not require human confirmation before being frozen, but this option can be enabled.