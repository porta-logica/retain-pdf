> English translation of [docs/ops/planning/translation-agent/20261030-编辑部可视化和事件格式.md](../../../../../../docs/ops/planning/translation-agent/20261030-编辑部可视化和事件格式.md). The Chinese original is authoritative.

# Editorial Visualization and Event Format (2026-10-30)

User: "The frontend team should develop the 'Editorial' component, defining the workflow and actions for each stage. This will allow the frontend to directly integrate with the system. Essentially, the frontend will create a visual component that displays the collaborative workflow. If necessary, we can include small avatars (using online resources), and the component's design should match the existing frontend's color scheme and design style."

Tasks: The frontend team will build the component (using mock data initially, with a replay mode). The backend team will define the event format, which will be used to track the actual progress. This information has been sent to the frontend team (10-30).

## Workflow Stages

| Stage | Currently Available | Description |
|---|---|---|
| Dispatcher (Program) | Yes | Assigns tasks, counts attempts, and keeps track of progress. |
| Reader | Yes (`reader.py`) | Performs a full reading of the text once: genre, style, terminology, names, and all titles. |
| Translator | Yes (`agent.py`) | Translates one page at a time, in chunks. |
| Quality Control Judge (Program) | Yes (`checks.py`) | Checks each chunk for formulas, numbering, digits, markers, omissions, and terminology. Results are classified as: Pass / Warning / Fail. Failed chunks are sent back for re-translation; if still failing, they are placed in the "Pending Review" queue. |
| Reviewer | Yes (`review.py`) | Creates a list of issues for each page. |
| Editor (Program) | Yes (`review.py`) | Only modifies the sections indicated in the issue list. After modification, the changes are re-submitted for quality control. |
| Terminology Table | Yes (`memory.py`) | Includes version numbers. New or revised terms increment the version. Disambiguation notes are added for conflicting translation choices. |
| Index Agent, Reordering Agent, Table Agent, Source Text Checker, Consistency Checker | To be implemented | These will be reserved for future development. |

Workflow: Reading (full text once) → Page N to Translator → Quality Control → (Re-translation if failed, otherwise to "Pending Review") → Review → Editing → Re-Quality Control → Finalized. While reviewing page N, page N+1 can be translated concurrently.

## Event Format `editorial.v1` (Append Only)

Each event: `{"v": "editorial.v1", "ts": timestamp, "type": ..., ...}`

| Type | Fields |
|---|---|
| `run_started` | pages, model, doc_title |
| `reading_started` / `reading_done` | — / genre, name_policy, terms, headings |
| `page_started` | page, label, blocks |
| `translate_call` | page, attempt, blocks, role |
| `check_result` | page, attempt, ok, warn, error, codes (code → count) |
| `retry` | page, blocks |
| `fallback` | page, block, reason |
| `review_started` / `review_done` | page, blocks / page, tickets, applied, rejected |
| `glossary_changed` | version, action (add / promote / revise / widen / candidate), source, target |
| `ticket_opened` | term, current, proposed, page |
| `page_done` | page, statuses (ok, warn, error, fallback_source) |
| `run_stopped` | reason (quota_exhausted / auth_failed / rate_limited), can be resumed |
| `run_done` | pages, glossary_version, tickets |

The backend currently tracks the state in `state/ledger.jsonl` with fields like start, read, call, glossary, review, page, stop, and done. In the future, the dispatcher will generate these events when updating the ledger. These events will then be sent to the frontend as part of the task event stream. The API will only add new features, not modify existing ones (details will be documented in `docs/api/`).

## Design Requirements (For Frontend Team)

The component should use the existing frontend's color scheme, fonts, rounded corners, and animations. It should clearly indicate the stage each workflow component is in, the page being worked on, and cumulative statistics (e.g., number of passes, warnings, returns to source text, edits made during review, terminology table version). Avatars should be sourced from CC0 or commercially usable and modifiable repositories (publicly available). The source and license should be clearly indicated, or custom SVG images can be used. Data should only be derived from events, and a replay mode should be included.

## Complete Value Set (Asked by Frontend on 10-30, Subject to Code, Append Only)

`reading_done.genre`: science_paper, textbook, technical_manual, humanities, popular_book, other.

`reading_done.name_policy`: keep (retain original name), transliterate (provide Chinese transliteration with original name in parentheses).

`check_result.codes` (Quality Control Codes; severity: error = fail, warn = warning, info = metric, frontend can only display error and warn):

| Code | Severity | Chinese |
|---|---|---|
| missing | error | Omission |
| empty | error | Empty translation |
| formula_unbalanced | error | Unbalanced formula |
| formula_changed | error | Changed formula |
| code_changed | error | Changed inline code |
| citation_lost | error | Lost citation |
| footnote_mark_lost | error | Lost footnote marker |
| footnote_number_changed | error | Changed footnote number |
| untranslated | error | Untranslated |
| no_chinese | error | No Chinese in translation |
| stray_english | error | Untranslated English in Chinese |
| too_short | error | Translation too short, possible truncation |
| group_break | error | Paragraph break at incorrect location |
| group_overlap | error | Paragraph overlap |
| keep_original_lost | error (warn in footnote) | Original text lost for proper nouns |
| name_mismatch | error (warn in footnote) | Inconsistent name translation |
| abbr_first_use | error | Abbreviation not fully spelled out on first use |
| still_too_long | error (warn after two revisions) | Still too long after multiple revisions |
| foreign_script | error | Foreign script (e.g., Russian, Korean, Japanese katakana) appearing in translation (added 2026-10-30) |
| fallback_source | error | Returned to source text, pending review |
| number_lost | warn | Number may be missing |
| english_residue | warn | Excessive English residue |
| too_long | warn | Translation is too long |
| group_share | warn | Paragraph break position may be shifted |
| group_split_by_program | warn | Paragraph break inserted by program |
| group_merged | warn | Entire paragraph moved to the first block |
| mark_moved | warn | Marker moved to a different block within the same paragraph |
| duplicate | warn | Block submitted twice |
| term_mismatch | warn | Terminology mismatch |
| abbr_lost | warn | Abbreviation not retained |
| name_first_use | warn | Original name not provided in parentheses on first use |
| hedge_lost | info | Lost nuance |
| person_lost | info | Lost pronoun "we" |
| review_mistranslation / review_omission / review_number_term / review_fluency / review_tone | info | Reviewer made one change: mistranslation / omission / number/terminology / not fluent / tone |

`role`: translator, reviser, reader, reviewer; Currently, there is only one instance of each role, all using claude-haiku-5-5.

The origin and location of the events are yet to be determined. The plan is for the dispatcher to write the `events.jsonl` (editorial.v1) file while updating the ledger, and then send these events to the frontend as part of the task event stream. The frontend will be notified once the API is finalized.