> English translation of [docs/ops/planning/translation-agent/20261030-真实文档实测.md](../../../../../../docs/ops/planning/translation-agent/20261030-真实文档实测.md). The Chinese original is authoritative.

# Real-World Document Testing (2026-10-30)

User: "Please proceed with the translation tasks, and you can use my latest PDF document for testing."

The test uses the user's latest translation task: a chapter from a quantum chemistry textbook (34 pages, page numbers start from 402, with many formulas: approximately 790 inline formulas and 210 interline formulas).
The OCR engine is PaddleOCR. The normalized `document.v1.json` file is directly fed into the testing system (a new file `devtools/agent_lab/real_doc.py` was added: the block categories from OCR are converted to our classification, titles are assigned levels based on their numbering, and the printed page numbers are used; run with `python -m devtools.agent_lab --document … --pdf … --baseline …`). The baseline is the translation from the official process (DeepSeek) for the same task, and the results are compared page by page and block by block (330 blocks were successfully matched).
The files are only run locally and are not committed to the repository. Only the Haiku 5.5 model is used (with read-aloud and proofreading features).

## Issues Encountered in the First Pass (Not Found in Synthetic Examples)

| Issue | Cause | Solution |
|---|---|---|
| The process crashes midway | The connection is dropped without a response (`RemoteDisconnected`), and these network errors are not caught and handled. | Implement error handling and retry mechanisms at the network layer. |
| 29 blocks were returned to the original text, and 64 blocks were re-translated | All are misclassifications of "formula changes": 1) The real OCR writes `$ \hat{F} $` (with a space), while the model returns `$\hat{F}$`; 2) The model adds formula symbols to text in the main body, such as 'z', 'n/2', 'x, y, z'; 3) Two formulas are combined into one; 4) Formulas are written as plain text (e.g., `$H_2$` becomes H₂, `$(14.135)$` becomes (14.135)). | Compare formulas based on the content without spaces; disregard errors where the original text contains formula content; when a formula is missing, mark it as a warning if it's included in another formula or remains as plain text in the translation. |
| The model "corrects" OCR errors in formulas (adding or removing a dash or a vertical line) | The rule is that no character in a formula can be modified. | For pairs with a similarity score ≥ 0.85, the program reverts to the original OCR output, and a warning `formula_restored` is logged (the OCR error is left for the later human reviewer). |
| The number checking process counts text within formulas as missing numbers | Remove the formula before counting. | Text within formulas, when originally tagged with formula symbols, is counted as plain text. |

## Results After Modifications

| | New Agent (Haiku 5.5, Read-Aloud + Proofreading) | Official Process (DeepSeek, same program checks) |
|---|---|---|
| Returned to original text | 2 blocks (both were genuine errors: one variable was missing a prime, one formula was omitted) | — |
| Formula and original text inconsistent | 2 | 22 (mostly formulas written as plain text or with extra symbols) |
| Original text "we", translated as something other than "we" | 35 | 53 |
| Numbers potentially missing | 1 | 6 |

Read-aloud: Both sides are accurate and fluent, and the formulas are preserved. The overall quality is roughly the same. The new agent's sentences are more fluent (less "translationese"), while DeepSeek is closer to the original text's use of parentheses in some cases. The titles are almost identical.
This chapter contains approximately 520,000 input tokens and 56,000 output tokens, costing approximately $0.08 with Haiku 5.5. Running with proofreading from the beginning takes about 6 minutes.

Conclusion: The new agent using only Haiku performs roughly the same as the current official process on a real textbook. The main challenges in real-world documents are the formatting of formulas and OCR noise. Checks should be lenient regarding the actual formatting, which is not captured in synthetic examples. The next step is to continue with the first edition (checking for style, tone, names, and terminology) and to test with more real-world documents (papers, humanities texts).

## Quantum Chemistry Glossary and Second Real-World Document (10-30)

User: "You can create a glossary, mainly for quantum chemistry terms. I've added a paper for you."

- Glossary `devtools/agent_lab/glossaries/quantum_chemistry.csv` (approximately 200 entries): Wave function and operator, Hartree–Fock and self-consistent field, integral and basis set, electron correlation, density functional, molecular properties,
  potential energy surface and geometric optimization (equilibrium point, saddle point, transition state, gradient, Hessian, quasi-Newton, internal coordinates, vibrational frequency, etc.). The format is the same as the CSV file used for importing web glossaries (source, target, note, level, match_mode),
  and it can be directly imported into the product. `level`: `preserve` retains the original text (method names, abbreviations), `canonical` must be used exactly, `preferred` is recommended. Stem words that are often used as modifiers (e.g., "steepest descent", "quasi-Newton", "Hessian")
  without suffixes like "method" or "matrix" – in the first attempt, suffixes were added, and terms like "steepest descent direction" were misclassified as not being used correctly.
- Add `glossary_from_csv` to the translation agent package: `preserve` → lock to original text, `canonical` → term (locked), `preferred` → term (pending review). Add `--glossary` to the testing system.
- Second real-world document: The user added a geometric optimization paper (double-column, 141 blocks to translate, with many references with superscript indices).

Issues encountered in the second document: The superscript indices in the references were written as superscript formulas by OCR (`$ ^{48-50} $`), the model often drops the `$` symbol, resulting in "^{53-68}" in Chinese or missing the superscript indices (4 blocks were returned to the original text);
In the previous iteration, the lenient rule for "formulas written as plain text" also missed "^{53-68}". The solution is to convert pure numerical superscript formulas to footnote markers `{{fn:48-50}}` (protected and can be checked if missing);
"written as plain text" will only recognize text without LaTeX markers. During the official process, these markers must be converted back to superscript.

| | Without Glossary | With Glossary | DeepSeek |
|---|---|---|---|
| Quantum chemistry textbook: glossary usage rate | 94.9% (407/429) | 98.8% (423/428) | 90.6% (394/435) |
| Geometric optimization paper: glossary usage rate | — | 97.3% (397/408) | 86.5% (353/408) |
| Geometric optimization paper: returned to original / re-translated | — | 0 / 3 blocks | — |

The terms that were not used in the paper include "geometry" (geometric configuration) and "eigenvector" (eigenvalue). In the context of optimization algorithms, "geometric structure" and "eigenvalue" are also acceptable. In the future, we will use the "acceptable writing" (accept) in the glossary to be more lenient.