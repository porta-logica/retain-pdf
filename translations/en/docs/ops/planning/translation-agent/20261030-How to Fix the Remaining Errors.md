> English translation of [docs/ops/planning/translation-agent/20261030-剩余错误怎么解决.md](../../../../../../docs/ops/planning/translation-agent/20261030-剩余错误怎么解决.md). The Chinese original is authoritative.

# Resolving Remaining Issues: Sonnet Discussion (2026-10-30)

User: "Regardless of cost, let's have multiple Sonnet discussions to figure out how to fix the remaining issues." They added: "We need a dedicated agent to handle the catalog section because it will be very complex."

The remaining issues (see the blind review of [Translation Quality Issues and Corrections](20261030-Translation%20Quality%20Issues%20and%20Fixes.md)): There are errors in reading the entire book, including incorrect tokenization ("token" instead of "令牌"), semantic and logical errors that are not caught during proofreading ("should not be surprised if it does not" translated incorrectly, "Luise Brandt" translated as "he," "good ruled paper" missing the word "lined"), missing translations and additions ("approximately," "random," "will try"), shifts in person and tone ("we" translated as "I"), inconsistencies in style (94% and "ninety-four," "Figure 1.1" and "Figure 2.1," "Note 1"), breakpoints occasionally shifted by half a sentence or placed within quotes, and entire footnotes describing bibliographic information were not translated.

## How to Discuss

In the first round, five Sonnet agents each focus on a different area (reading the code and real-world data): A focuses on reading and terminology, B on proofreading, C on initial translation, D on structure (breakpoints, style, footnotes), and E on the catalog agent.
In the second round, one Sonnet agent acts as the counter-argument: verifying the claims made by the other five, merging and removing duplicates, providing counter-arguments, deciding on the final version, and listing the requests made by the user. I verified the claims related to the model interface (Claude API documentation).

## Key Findings

- **Lack of Critical Thinking:** The `agent.py` script hardcodes a forced tool call (`tool_choice: tool`), and real-world tests show that the model is not actually thinking. It simply writes the translated text directly into JSON.
- **New Strong Models Do Not Support Forced Tool Calls:** Sonnet 5.5, Opus 5.5, and Fable 5.1 return a 400 error when using `tool_choice` with "any" or "tool."  It needs to be changed to `auto` + the tool with `strict: true` + a prompt specifying which tool to use. If no tool is used, the model should be re-prompted.
  These models also cannot adjust the temperature (multiple candidates can only be achieved using different models or different prompts).  The setting `thinking: {type: "adaptive"}` can be used for thinking, and `output_config.effort` can be used to adjust the depth of the thinking.
- **44 out of 62 translation units were rejected:** 43 of those were marked as "placeholder, no changes needed, retract" (meaning the translation was identical to the original and didn't involve any thinking).  Only 18 were accepted, and some of those were only accepted after some revisions. Not a single true error was caught.
- **Writing Style Instructions Create Errors:** The instruction "probably, it seems" should be translated as "probably, it seems," but the proofreader added "probably" to "as one generally does."  "The author uses 'I' and occasionally 'we'" led to several instances of "we" being translated as "I."  Example sentences were copied verbatim. The `reader.py` script truncates the writing style instructions to 600 characters, and the example sentence is cut off at "translated." The writing style instructions conflict with the prompt rules ("Note 1": the instructions say "use 'Note 1'," but the rule says "do not write 'Note 1'").
- **The Root Cause of the Token Error is Lack of Domain Knowledge:** The instructions state that "visual encoding creates patch units, not access tokens," but the system translates it as "token" (it should be "word token"). The metrics incorrectly calculate "token."
- **No Information on People's Names:** The people's name entries in `context.py` do not include gender, so the translator does not receive this information.
- **Breakpoints Are Generally Sufficient:** The 18 continuation group models correctly placed 16 breakpoints. The remaining English text is due to a lack of a consistent policy for citations (the breakpoints sometimes fall within quotes). The program sometimes generates false warnings when splitting into groups (checking digits and terminology in chunks).
- **The "Consistency" of the Catalog is Due to Too-Clean Examples:** The existing examples have catalog entries that are identical to the original title. The real challenges (different wording, abbreviations, no linking, Roman numerals for page numbers, cross-references, tables of figures, the "Chapter 1" format, and translations that are too long to fit) have not been addressed.

## Proposed Actions

- **Style:** Provide a set of fixed options for style (`conventions`: "you/formal you," "I," "we," "Figure N," "Chapter N," "percentage," footnote prefix, space between Chinese and English, appendix format; defaults to GB/T 15834, 15835). The `typeset.py` program will uniformly apply these after processing (skipping formulas, footnote markers, inline code, URLs; idempotent; numbers remain unchanged; first check the diff against the examples). Remove the descriptive writing style instructions, deduplicate prompt rules, and only allow prompts to be shortened.
- **Think Before You Write:** Change all requests to "automatic tool call + strict + adaptive thinking + effort," and check the `stop_reason`. If no tool is used, re-prompt. This is a prerequisite for using stronger models.
- **Proofreading:** Read each output table sentence by sentence (marking each sentence as "ok" or "problem" with a reason). Only sentences marked as "problem" can be flagged. Use back-translation only in revision judgments (starting a new request without providing the original text), as back-translation in the same request can bias the original text.
- **People's Names:** Add gender, descriptions, and example sentences to the terminology table. The program will provide the words "she/her/Mrs" and "he/his/Mr" as prompts to the reader when a person's name appears. If "he" appears for a female name in the same block and the original text does not contain "he," issue a warning.
- **Split the Reading Task into Three Requests:** Metadata (genre, name rules, style options, 3-5 sentences of writing style, no word mapping or example sentences, fix person first to "I" and "we"); chapter-specific terminology specialist (strong model); title (after the terminology is finalized, remove the number prefix, translate only the main text, and then add the prefix back).
  Use two different models to define the meaning of ambiguous words, and the strongest model will make the final decision (without adjusting the temperature).
- **Catalog:** A new package, `retainpdf-toc-agent`, will be responsible for parsing the catalog, aligning it with the main text titles, translating the entries, applying the correct style, and performing validation. The translation agent will only consider the titles and catalog entries defined by this agent as "pre-defined translations."

Items that were rejected or postponed: Manual confirmation of terminology will initially only produce a file and not block the process (making changes to the state machine and front-end is costly); postpone back-translation of terminology during translation (terminology court); postpone deep review based on risk characteristics (cost is not a factor, full review); change the tracking of pronouns, negations, and quantifiers from a program warning and metric to a program warning and metric.
Postpone multi-candidate approaches (using different models will result in inconsistent writing styles). Postpone segmented footnote formatting and first use the program to check for complete re-translation of the English. Postpone creating the entire catalog at once and first implement the program layer.

## User-Defined (10-30)

1. **Models Must Be Compared to Real-World Data First:** Use Opus 5.5 for proofreading and terminology, and Sonnet 5.5 for revisions and the catalog. For the initial translation, run the four models (Haiku / Haiku + thinking / Sonnet 5.5 + thinking / Opus 5.5 + thinking) and use whichever performs best. It's okay if it takes a little longer.
2. **Translate English Citations into Chinese:** Translate English in diaries, notes, and letters. Keep French, German, and other foreign language citations in the original language. When a word is discussed as a "word," write the first instance in Chinese followed by the original.
3. **Program-Added English Annotations Can Be Deleted:** Delete only lowercase, common words that are not in the terminology table or people's names. Keep annotations for abbreviations, people's names, and the first occurrence of a term. Each instance should be traceable.
4. **Catalog Agent is Responsible for the Translation of Titles and Catalogs:** The catalog agent is responsible for translating the titles and catalog entries, aligning them, and applying the correct style. The translation agent will only consider what the catalog agent defines as "pre-defined translations." First, implement the program layer for the catalog agent.

Evaluation will follow the suggestions from the counter-argument: The evaluator should use a model different from the one used by the translator (use Opus for evaluation) and create two new example sets as a hold-out set. Manual confirmation of terminology should initially only produce a file and not block the process. Do not add "《Chinese Title》" to the bibliography.

## User-Modified Decision (10-30): "We can just use Haiku for everything going forward. We'll use Haiku for testing, otherwise we can't handle it."

**Use `claude-haiku-5-5` for all roles and all real-world tests.** The previous instruction "models must be compared to real-world data first" is void. Adjust the version as follows:

- Do not change the model for version 2: Just change the requests to allow Haiku to think (automatic tool call + strict + adaptive thinking, adjust effort based on the role). Change the four-arm comparison to an internal Haiku comparison: not thinking / thinking effort medium / thinking effort high.
- Use Haiku for proofreading, revisions, terminology, and the catalog agent. Use thinking, sentence-by-sentence comparison, and different prompts to differentiate from the initial translation during proofreading, rather than switching models.
- Back-translation judgments should still start a new request without providing the original text.
- Change the "two different models to define the meaning of ambiguous words" in version 3 to use the same Haiku with two different prompts. If there is a disagreement, the result should go to manual terminology confirmation.

## Not All Roles Need to Think (User 10-30: "We can't have all roles think, or it will be too slow, right?")

Only use thinking in places where it's necessary. Keep the current speed for most requests:

| Role | Thinking | Reason |
|---|---|---|
| Initial Translation | No Thinking | Largest workload; most blocks are already passing on the first try |
| Blocks That Didn't Pass the Re-translation | Thinking | Smaller workload |
| High-Risk Blocks Identified by the Program | Thinking, only re-examine these blocks | The program first checks for mismatches in pronouns (her ↔ he), negations (not ↔ not/no), numbers, and quantifiers (only, most, about). Only re-examine blocks that show mismatches |
| Proofreading | Thinking, effort low-medium | To avoid missing logical errors; perform once per page, in parallel with the initial translation of the next page, to avoid slowing down the overall process |
| Reading | Thinking | Once per book, to catch errors throughout the entire book |
| Catalog Agent | No Thinking | Primarily relies on the program for alignment |

For version 2, compare the quality and time taken using the following: current state / proofreading only / proofreading + high-risk blocks thinking. Track how much extra time and effort each approach takes. The scheduler must support proofreading and the initial translation of the next page in parallel.