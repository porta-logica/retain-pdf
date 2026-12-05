> English translation of [docs/ops/planning/translation-agent/20261029-多角色多轮翻译与记忆系统.md](../../../../../../docs/ops/planning/translation-agent/20261029-多角色多轮翻译与记忆系统.md). The Chinese original is authoritative.

## Multi-Role, Multi-Turn Translation and Memory System (2026-10-29)

### Reasons and User Decisions

The translation agent package (`backend/translation-agent/`) is currently single-turn: one page per request, programmatic verification in chunks, and re-translation for failures. The user proposed:

- **Multi-turn translation** is necessary for quality.
- **Contextual relationships** are crucial.
- **Long documents** exceeding the model's context require a solution.
- A **memory system** and related systems are needed.
- The ability to **view the original text directly** is essential, not just OCR.
- Multiple Sonnet participants should consider additional factors.

The discussion was divided into two rounds: the first round had four Sonnet participants focusing on different aspects (memory and long documents, viewing the original text and tools, multi-turn quality, engineering and product), and the second round involved a combined group for rebuttal and prioritization.

The opposing side argued against or deferred several points, but the user made final decisions on each:

| Item | Opposing Argument | User Decision |
|---|---|---|
| Chapter Summaries | Not necessary (may lose details, model may modify numbers in the summary) | **Implement**: Short summaries for each chapter included in the context, clearly marked as reference only; numbers and terminology refer to the original text and glossary. |
| Agent Actively Viewing Original Text | Not necessary (rely on programmatic triage) | **Retain, but with a limit**: Maximum of 2 times per page, with a stated reason, and tracked. |
| Translation Memory | Not necessary (less repetition in academic papers) | **Implement**: Exact repetitions are used directly; similar sentences are used as reference translations. |
| Review, Multi-Turn | Can be deferred | **Implement**: Second edition will include this. |
| Roles | Keep only four | **Multiple roles** (see table below). |
| Homonyms | Defer identification | **Consider**: Terminology is recorded as "word + scope"; context differences are determined by a terminology specialist. |

The opposing side agreed on: using "editor" rules instead of a model for editorial functions; delaying fine-grained rate limiting, circuit breakers, privacy levels, and Rust executors until the formal process; and preventing the model from arbitrarily modifying tools.

### User Decisions (2026-10-30)

1. **Un-translatable Blocks**: Keywords, algorithms, code blocks, inline formulas, headers, and footers are not translated, but preserved as is. The "pending" status for keywords and algorithms in the draft classification is changed to "not translated". The translation of document titles remains the default test value and is still pending.
2. **No Content Deletion in Revisions**: No content can be deleted during revisions; only wording can be modified. If shortening is not possible, the shortest version is returned, marked with "still too long" by the program, and passed to layout for font size reduction or human review.
3. **Model**: By default, all roles use the same model (`claude-haiku-5-5`); roles can specify a different model (e.g., a stronger model for review).
4. **Automatic Correction of OCR Errors**: Text errors in PDF documents that can be proven by the text layer are automatically corrected in the OCR text before translation (conditions and tracking in "View Original Text").
5. **Mimic Author's Writing Style and Tone** (new requirement, see "Author's Style" section).

## Roles

7 model roles + 2 programmatic roles. **Each role can only modify the specific data it is responsible for**, which is a key factor in ensuring data integrity.

By default, all roles use the same model (`claude-haiku-5-5`); the "Suggested" column in the table below provides references for when a different model might be appropriate; roles without a specified model use the default model, and the actual model used is recorded in the `meta` field.

| Role | Task | Modifiable | Suggestion (Alternative) |
|---|---|---|---|
| Reader | Reads chapters: extracts candidate terminology (with original sentence and page number), abbreviations and definitions, names and organizations, symbol definitions, dependencies on other chapters; writes chapter summaries; identifies different usages of the same word in different chapters; creates an author's style profile. | Only outputs extracted results. | Mid-range or higher. |
| Terminology Specialist | Reviews and approves terminology: defines translations, which parts are retained from the original (names, organizations, journals, references), whether homonyms are unified or chapter-specific; handles requests to change terminology. | **Terminology Table** (only role with modification privileges). | Mid-range or higher. |
| Translator | Performs initial translation of each page (current `translate_page`), including the context package. | Only the translation of the page. | Haiku. |
| Original Text Verifier | Handles suspicious blocks flagged by the program and translator requests to view the original text: reads the PDF text layer, views local screenshots, and writes OCR issue reports. | Can only submit reports. | Model with good image recognition capabilities. |
| Reviewer | Reviews each page, creates issue reports only; each report must include a verbatim quote from the original and the translation. | Can only create reports. | Model stronger than the translator, used only for pre-screened suspect blocks. |
| Reviser | Handles issue reports: local corrections / full re-translation of blocks / explains why no changes are made; handles group-based corrections. | Translation of the blocks indicated in the issue reports. | Haiku. |
| Consistency Checker | Performs end-to-end checks: terminology consistency, directory and heading consistency, consistent cross-references and numbering. | Can only create reports. | Program-driven with model assistance. |
| Dispatcher (Program) | Assigns tasks according to rules, tracks the number of attempts, hands off to a human when the limit is reached, manages budget. | Task assignment. | — |
| Quality Control Arbiter (Program) | After each modification, checks formulas, numbers, markers, terminology, omissions, and group-based corrections; **only reduces after a modification, no additions are allowed**, and additions result in a rollback. | Only judges. | — |

## Memory System

| Memory | Stores | Written by | Explanation |
|---|---|---|---|
| Terminology Table | Original text, translation, category, scope (global or chapter-specific), first occurrence (original sentence and page number), status (candidate / approved / locked), version. | Terminology Specialist (human can edit, highest priority). | Stored by version; old versions are not modified; candidates are promoted when "appears twice or more with consistent translation" or approved by a terminology specialist; entries with missing original sentences are discarded. |
| Retained Original Text Table | Names, organizations, journals, reference book titles. | Program rules + Terminology Specialist. | No translation into Chinese (verified by the editorial department on October 9: "J. Chem. Phys." was incorrectly translated as "《化学物理杂志》"). |
| Abbreviations and Definitions Table | Full form, abbreviation, definition location; symbol definitions ("where $E$ is energy"). | Program extracts "full form (ABBR)" sentences, model confirms. | Recognizes definitions from Chapter 1 and abbreviations only from Chapter 5. |
| Style Guide | Author's style profile (see "Author's Style"), numbering and labeling format (Figure → 图, Theorem → 定理). | Generated in Round 0 and then frozen; humans can edit. | No more than 500 words; numbering format is applied by the program, not by the model. |
| Chapter Summaries | 3-5 sentences per chapter. | Reader. | For reference only, not a source of truth. |
| Translation Memory | Original text and translation of blocks that have passed quality control and have not been flagged, including the version of the terminology table used. | Program. | Exact repetitions are used directly; similar sentences (n-gram similarity) are provided as reference. |
| Relationship Table | References from the main text ("see Figure 3", "equation (2)", "Section 4", "[12]") to the corresponding block; different renderings of the same entity (Smith et al. / Smith (2019) / [12]). | Program scans once and generates with evidence and confidence scores. | Low-confidence entries are not included in the context package; references are numbered separately for each chapter. |
| Log | Each action is a single line: block, round, role, model, prompt version, token count, result, validation issues. | All roles (append only). | Used for history, auditing, and observability. |

**Method for Correcting Errors**: Each block of translation records the terminology used and the version ( `used_terms`). If a term defined on page 3 is found to be incorrect on page 20, the terminology specialist updates the version and provides a reason. The program then identifies only the blocks that actually use this term and contain the original word. Literal replacements are handled by the rules, and context-related changes trigger an issue report for the reviser. A list is created for confirmation before making changes to finalized text. An estimate of the number of blocks and tokens that need to be changed is provided before the change. A term can be changed only once per round to prevent back-and-forth corrections.

## Context Package

Each page request includes a context package of a **fixed size** (approximately 6–8k tokens), which does not increase in size as the document length increases:

| Section | Budget |
|---|---|
| Style Guide (including author's style profile and example sentences) | ≤ 0.5k |
| Terminology used on the page (by scope) | ≤ 1.5k |
| Abbreviations and retained original text used on the page | ≤ 0.7k |
| One sentence from the entire document + chapter summary + previous chapter summary | ≤ 1k |
| Beginning of the previous page and beginning of the next page (original text and finalized translation) | ≤ 1k |
| Target elements referenced on the page (figure captions, table titles, formulas, reference entries) - original text and finalized translation | ≤ 1.5k |
| Similar sentences from the translation memory | ≤ 1k |

If the context package exceeds the limit, it is truncated in the order: Target Elements > Terminology > Abbreviations > Translation Memory > Summaries. The search does not use a vector database: terminology and abbreviations use the longest word match, translation memory uses a 5-gram character similarity, and "where does this word appear" uses a pre-built inverted index - all of which can be implemented using standard libraries.

## Author's Style

The translation should mimic the author's writing style and tone: not just the meaning, but also the tone, tone, and level of certainty.

- **Style Profile**: The reader writes a profile for each document (book chapters, preface and main text often differ), which is included in the style guide: pronouns ("we", "I", impersonal), level of formality, sentence length, strength of expressions of reservation (frequency of "may", "suggest"), rhetorical habits (rhetorical questions, metaphors, humor, colloquialisms), author's preferred emphasis techniques; includes 2-3 example original sentences and their translations. This profile is frozen after generation and can be edited by humans.
- **Translator**: The prompt includes a few pre-defined rules (already in `translation-agent-7`) - "we" is translated as "we"; expressions of reservation are preserved; colloquialisms are translated as colloquialisms, formal language as formal language; the translator does not add their own emphasis or remove existing emphasis. The style profile and example sentences are included in the context package.
- **Program Check** (warning level, uses standard libraries): If the original text contains words like "may", "might", "could", "suggest", "appear", "likely", "perhaps", the translation should include words like "possibly", "perhaps", "seemingly", "indicate", "appear"; if the original text uses "we", the translation should include "we" or a suitable impersonal construction.
- **Reviewer**: Issue reports include a fifth category, "tone deviates", but must specify a specific tone marker in the original text (a word expressing reservation, pronoun, emphasis, colloquialism) and quote it verbatim; "more natural" or "more academic" are not accepted.
- **No Tone Changes During Revisions**: Shortening is only allowed through concise wording; words expressing reservation, emphasis, examples are not allowed to be deleted (see user-added decision #2).

## Long Documents

- **Divide and Conquer**: Chapters are divided into segments (each segment no more than half the model's context), with breaks at section headings, and with a slight overlap (1-2 pages) between segments to avoid definitions being cut off. The reader performs **structured extraction** (not a summary) for each segment, which is combined by the program into a global terminology table, abbreviation table, and entity table, which are then reviewed by the terminology specialist; very long books are divided into chapters → sections → multi-layered structure.
- **Freeze Before Parallelization**: The terminology table is frozen into a single version before parallel chapter translation; new terms discovered during translation are added only to the candidate list, and a batch of versions is created after each chapter is translated to prevent parallel chapters from modifying the table.
- **Resume**: The progress file is saved by "page × round" (cache is not considered progress); the keys in the cache include a hash of the context package content, so that old translations are not used after the terminology table is updated.

## Viewing the Original Text

1. **Program Triage First** (signal generated by the OCR normalization layer): Illegal LaTeX, replacement characters and private use characters, numerous isolated single characters, mismatched box size and character count, OCR character count far less than PDF text layer (missing lines), inconsistent table rows and columns, lost superscripts and subscripts → blocks are flagged with "suspicious" and the reason.
2. **First Read the PDF Text Layer** (text, font, font size, superscripts), which is cheap and less prone to errors; if the font is disordered characters, if the PDF is a scan without a text layer, then view **local screenshots** (8-10% expansion, 150-220 dpi, maximum 1500 pixels on the long side). Rendering and cropping are performed by the calling application; the agent package only receives the image bytes.
3. **Translator Can Request to View the Original Text**: A maximum of 2 times per page, with a stated reason, handled by the original text verifier, with each request tracked.
4. **Errors Proven by the Text Layer are Automatically Corrected by the Program** (user decision 10-30): Only for digital PDFs where the text layer is reliable (font has Unicode mapping, PDF text layer is generally consistent with OCR); only pure text blocks are corrected, not formulas or tables; text is extracted based on the box alignment from the text layer; if there are recognized characters like l/1 or O/0, they are replaced. The correction is made in the OCR normalization layer and performed by the program, not the model; the translator receives the corrected text.
5. **OCR Errors are Reported Only**: The result includes `ocr_findings` (type, evidence, suggested original text, confidence); the translation is based on the OCR text, marked as "awaiting review"; if the normalization layer decides to correct it, it is re-translated; the model can make mistakes even when viewing images, so the text layer takes precedence in cases of conflict between the image and the text.
6. **Privacy**: By default, only local screenshots are sent; full-page images require explicit activation and a record of which pages have been sent.

## Multi-Turn Process

```text
Round 0: Reader reads chapters, extracts terms -> Terminology Specialist reviews -> freezes terminology table, style guide, chapter summaries
Round 1: Translator performs initial translation (with context package) -> Quality Control Arbiter
    - Suspicious blocks: Original Text Verifier -> OCR issue report
Round 2: Review (only reviews program-pre-screened suspect blocks) -> Issue Report
Round 3: Revisions -> Quality Control Arbiter (reductions only for violations) -> Rollback if not approved
    ↺ Rounds 2 and 3 are repeated a maximum of 2 times; only changes made in the previous round are re-reviewed
Wrap-up: Consistency Checker -> Issue Report -> Revisions -> Quality Control Arbiter -> Final
```

- **Issue Reports**: Must include verbatim snippets from the original and translation; if the reference is not found, the report is discarded; only five types of reports are accepted - omissions, mistranslations (with correct translation), numbers or terminology, unnaturalness, and tone deviation (must specify a specific tone marker in the original text and quote it verbatim); "more natural" or "more academic" are not accepted.
- **Revisions** are only allowed to modify the referenced snippets; the program compares the changes, and out-of-bounds changes are rejected; the revision group is the smallest unit, and the entire group is re-checked after modification; if the group fails, the entire group is rolled back.
- **Routing**: Changes to terminology (mismatches) are not routed to the model; missing translations, lost formula, mistranslations are fully re-translated; conflicts with the terminology table are routed to the terminology specialist; after the maximum number of rounds, the entire book is sent to a human; the version with the best-validated translation is used.
- **Attempt Limit**: Each block can be modified a maximum of 2 times, and fully re-translated a maximum of 1 time; a shared counter is used for all modifications, with a total limit; if the limit is reached, the best validated version is used; if there is no validated version, the original is retained, highlighted in red, and marked as "awaiting review" - no unvalidated translations are ever output.
- **Stoppage Conditions** (program metrics, not model self-assessment): no serious issues, revisions accepted in the round are less than 2%, round limit reached; if a block is rolled back to the state it was in 2 rounds prior, the process is stopped and handed off to a human.
- **User-Modified Blocks are Locked**: No role is allowed to modify blocks modified by the user; only issue reports can be created.

## Fields to Add to the Handover Format (only add, do not modify, still `translation_agent.v1`)

| Object | Field Added | Purpose |
|---|---|---|
| `BlockInput` | `locked_by_user` | Blocks modified by the user; the agent can only create issue reports. |
| `BlockInput` | `suspect` (list of reasons) | Suspicious tags assigned by the program. |
| `PageInput` | `context` (context package) | Terminology, summaries, target elements, adjacent pages, translation memory, style guide. |
| `TranslationAgent` Configuration | `models`: Specifies models for each role; uses the default model if not specified. | Uses a single model by default; can be changed to another model. |
| `BlockResult` | `meta`: Model, prompt version, classification version, handover format version, round, role, `used_terms`. | Indicates which version was used for translation; used for tracing terminology changes. |
| `BlockResult` | `ocr_findings`: OCR issues reported by the original text verifier. |  |
| `BlockResult.status` | New value `fallback_source` (retain original, awaiting review) | Used when a block fails to meet quality standards. |
| Log | Each line: block, round, role, model, prompt version, input/output token count, result, issue. | Appended only. |

## Evaluation

- **Long Examples**: Create 30-50 pages of synthetic long texts with intentional errors - cross-chapter terminology, homonyms (different meanings in different chapters), abbreviations used before definition, same entity with different renderings, cross-references, chapter-specific numbering of references, names and journals, corrections that appear later, intentionally incorrect numbers in summaries (to see if the translator is faithful to the original), OCR errors in formulas and missing lines, and scans with no text layer.
- **Metrics**: Terminology consistency (within and across chapters), accuracy of retained original text, abbreviation definition rate, cross-reference accuracy, recall and false positives of terminology changes, recall and false positives of program triage for suspicious blocks, retention rate of tone markers, consistency of pronouns, accuracy of program checks for tone, and rate of "more natural" or "more academic" reports; perform paired blind evaluations of single-turn and multi-turn processes to measure win rate and degradation rate; perform a separate blind evaluation for author's style: "which version is more like the author wrote".
- **Preventing Overfitting**: Divide the example set into development and holdout sets; add 2-3 real documents early on; add any bad examples found in production to the example set.
- **Hard Metrics (formulas, numbers, omissions) must not decrease; any prompt changes must be accompanied by an evaluation report and a comparison with the previous version.

## Releases

| Version | Contents |
|---|---|
| 1 | Foundation: Terminology table (version, scope fields, `used_terms`), retained original text table, fixed-size context package; log, `meta`, `fallback_source`; configuration for specifying models by role; program checks for tone and pronouns; 30-50 page long examples and consistency/style metrics; basic protection (abort on timeout, stop at quota). |
| 2 | Review (five types of issue reports) + Revision + Quality Control Arbiter ("reductions only for violations"); Consistency Checker (program part). |
| 3 | Reader (structured extraction + chapter summaries + author's style profile), Terminology Specialist (model-assisted review, handling homonyms), layered reading and parallelization. |
| 4 | Translation Memory, Relationship Table ("see Figure 3", "[12]"), different renderings of the same entity. |
| 5 | Original Text Verifier: program triage, PDF text layer, local screenshots, translator request to view original text; program automatically corrects OCR errors proven by the text layer (in the normalization layer). |
| Future | Rust model executors for Anthropic interface and prompt caching; block status (initial translation / reviewed / finalized) for real-time coverage; shared modification counter with the re-ranking agent. |

Each version is a separate branch, with A/B testing to measure performance improvements.

## Not Implemented

Adding an "editor" model; allowing unlimited