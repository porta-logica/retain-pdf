> English translation of [docs/ops/planning/translation-package/20261031-原样交回与句首英文.md](../../../../../../docs/ops/planning/translation-package/20261031-原样交回与句首英文.md). The Chinese original is authoritative.

# Returning Text as Is and Handling English at the Beginning of Sentences

2026-10-31, During A/B testing for speed improvements, it was observed that the legacy system silently kept the English text left behind by the model. User: "How can we best handle these two?" → "Okay."

## Observations (Paid Testing, Quantum Chemistry-14 / Jensen, Chapter 12, claude-haiku-5-5)

| Section | Original Text | Returned | Result |
|---|---|---|---|
| p014-b022 | which has the same form as Eq. (8.94). | As is (both medium and low settings) | Treated as preserving the original text. |
| p011-b006, etc. | EXAMPLE, We have, Matrix Form of the Roothaan Equations | As is (when not prompting for translation) | Treated as preserving the original text. |
| p014-b022 (another instance) | Same as above | `which has the same form as Eq. (8.94). Its form is the same as equation (8.94).` | English and Chinese displayed together. |
| p020-b015 | from the electronic Hamiltonian … Let | Copy the original text, add a blank line, then append the Chinese translation. | Same as above. |
| p003-b022, p034-b004 | where … | `where $ \mathbf{r}_{i} $ represents ...` | English remains at the beginning of the sentence. |

## Reasons

- `llm/result_canonicalizer.py`: If the translation is identical to the original and is not a long, formal text that "must" be translated, it is treated as preserving the original text. This rule is intended for code, names, and numbers. However, short texts that "must" be translated are bypassed ( `should_force_translate_body_text`: less than 5-8 English words are not considered for translation). Short sentences and short titles are also bypassed.
- Copying the original text before adding the translation, and leaving "where" at the beginning of the sentence: This deviates from the original and bypasses the rule mentioned above. The English residue check also bypasses short texts.

## Solutions

- When returning text as is, if there are normal English words (at least two lowercase letters after the initial capital letter, or all-uppercase words with four or more letters; excluding code, URLs, references, and abbreviations like `DFT`), **add a prompt to re-translate it** ( `llm/shared/orchestration/identical_copy.py`, the prompt uses a block-level style).
  If it remains the same after the second attempt, preserve the original text – names, codes, and software names should not be translated. Blocks that are returned as is in batch requests are not processed or cached and are sent to the single-block processing path.
- When formatting the results (`result_canonicalizer`): If the beginning of the text is copied verbatim from the original, followed by Chinese text, remove the copied portion (`drop_echoed_source`). If the Chinese translation starts with the English word "where", replace it with "其中" (`translate_leading_where`). Run all 4690 previously tested blocks offline: Only the change in the 4th item in the table above was made, and it worked correctly.

## Additional Information: Network Fluctuations are Reduced Only Once

In the same test, translating Jensen section by section took 35.6 seconds. At the same time, two connections were reset by the other end (ConnectionError), and each timeout error reduced the concurrency by half (32 → 16 → 8). Afterward, it increased by 1 for every 12 successful attempts, reaching 11 by the end. Now, timeout errors and connection errors are handled like 429 errors: Requests sent before the speed reduction are no longer subject to reduction. The number of connections before the reduction is recorded as the recovery target, and it increases by 1 every 2 successful attempts (`artifacts/aggregator.py`).

## Verification

- Unit Tests: Verify that text is re-translated with a prompt, that text is preserved as is after the second attempt, that certain elements are not considered English, that batch requests are sent to the single-block processing path without being cached, that the copied original text is removed, that "where" remains at the beginning of the sentence, and that network resets only reduce concurrency once and quickly recover.
- Paid Testing: Run Quantum Chemistry-14 and Jensen once each (for the re-translation portion): Ensure that no blocks are mistakenly treated as preserving the original text. The two rules mentioned above are new issues identified during that run, and they are verified offline.