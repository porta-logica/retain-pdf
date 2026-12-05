> English translation of [docs/ops/planning/translation-package/20261123-译文里漏进模型的说明.md](../../../../../../docs/ops/planning/translation-package/20261123-译文里漏进模型的说明.md). The Chinese original is authoritative.

## Model Instructions Leak into Translations

2026-11-23. Found in the Level 5 (upstream) typesetting details list. User: "Instructions are leaking into the translations. We need to change the prompt, add another check, and re-translate the problematic sections if necessary."

## Phenomenon

The standard translation models (legacy, claude-haiku-5-5) are including their own judgments about the original text within the translations, and this is being included in the PDF output:

- "This is a list of index entries, and the page numbers must be preserved. The translation is as follows:" (Computational Chemistry p608)
- "The translation of 'given such an energy function of the nuclear coordinates' needs to be accurate." (Computational Chemistry p45)
- "Revised formal translation: Improved two-atom overlap method (MNDO)..." (Computational Chemistry p613)
- "This is the publisher's address information, which is metadata and is usually not translated, so the original text is preserved." (Computational Chemistry p5)
- "This appeared in the user's turn and is a system/user-side instruction, not content returned by the tool. I will proceed with the translation as usual." (Electromagnetism p304)
- "The text portion here is not a formula; it should be translated as part of the main text. The translation is as follows:" (Electromagnetism p583)

The system prompt already states "Do not add or delete anything, do not provide explanations, and return the result according to the specified output protocol." However, it doesn't explicitly state that the translation should only contain the translation itself, and the model is still including these explanatory notes.

## Existing Checks

The `retainpdf_translation/llm/validation/self_correction.py` script already identifies instances where "the model explains in Chinese how it translated" (added on 2026-11-05). It flags instances where the same sentence contains references to "the act of translation itself" (original text, translation, rules, OCR errors, requests, output, meaning, etc.). If such instances are found, the script re-translates the section. It also removes the explanatory notes and only keeps the translation, then runs a complete validation. These two books were translated on 11-02 and 11-03, before this check was implemented. When applied to the current translations, the check identifies 5 out of 8 instances.

## Proposed Changes

1.  Add checks for three more types of statements: requests for accuracy ("...the translation needs to be accurate"), revised translations ("Revised formal translation:"), and statements about the roles of the user and system ("user's turn," "system/user-side," "translation task"). Add "as usual" or "continue" after "I". Each type should be accompanied by the corresponding statement from the original text, but the original text should not be flagged when these types of statements are present.
    - In the 11,000+ translated segments across the two books, this initially identified 8 instances; the "Electromagnetism" book had an additional 6 instances of similar notes ("Note: 'REMARK' at the beginning of the paragraph is a marker and should be preserved as is, according to the rules."). There were no false positives.
2.  Change the sentence in the system prompt from "Be faithful" to "Only translate the content indicated in the original text; do not add or delete anything; only provide the translation, without adding phrases like 'This is...' or 'The translation is as follows'; translate index entries literally." Remove the redundant "do not provide explanations" at the end of the sentence. The intention was to add a whole line listing the types of phrases the model often writes, but the fixed prompt has a limit of 1200 characters (from `test_compact_prompts`), so adding a new line would exceed the limit (1290 characters). The prompt snapshot is the fifth re-recording, and the baseline has been frozen after 28 re-recordings. Only these two sentences and the `prompt_hash` have changed (compared to the version before the re-recording).
    - This change will only apply to future translations. For the sections in the books that have already been translated, they need to be re-translated separately to apply this change (this can be identified using this check).

## Items Not to Be Implemented

-   Translating page headers sometimes, but not others: This is because the OCR system is misinterpreting some page headers as titles (Electromagnetism, page 74). User: "Let's just leave the page headers as they are."
-   Original text's use of italics and boldface: User: "This cannot be resolved." Not implemented (in-line boldface is handled separately, see [In-line Boldface, Deferral](../body-typesetting/20261123-Defer%20Inline%20Bold.md)).