> English translation of [backend/packages/retainpdf2doc/README.md](../../../../../backend/packages/retainpdf2doc/README.md). The Chinese original is authoritative.

# retainpdf2doc

RetainPDF layout specifications → Creates a Word document preserving the layout, with formulas using **native, editable Office Math**.

```bash
retainpdf2doc <spec.json> <output.docx>
```

Normally, you shouldn't call this directly – `retainpdf-pipeline layout-docx` will calculate the specifications and then invoke it.

## Why is this code here?

The layout specifications (page size, position of each block, final font size and baseline spacing) are calculated by the Python side's `retainpdf_pipeline`. This involves thousands of lines of logic, and it's not feasible or desirable to move that code. This package is solely responsible for "specifications → document". The structure of the specifications can be found in `src/spec.mjs`.

## Why not continue using Python?

Formulas. The Python version uses `python-docx` to write OMML directly. The converter includes a **47-entry** symbol table. Any commands not in the table have their backslashes stripped and are treated as letters.  Here's a comparison:

|                                | Old Version (python-docx) | Current Version |
|--------------------------------|---------------------------|-----------------|
| Command names leaked in formulas with commands | 625 / 1933 (**32.3%**) | 0             |
| Same real-world document (91 formulas) | 58 leaks                 | 0             |
| `\mathbf{2a}`                   | `mathbf2a`               | `2a` + bold style |
| `\left(\frac{a}{b}\right)`       | `≤ft(abright)`          | `m:d` + `m:f`    |
| `\sum_{i=1}^{n}`               | `sumi=1^n`               | `m:nary`        |

This version uses LaTeX → MathJax → Presentation MathML → OMML (the MathML vendor is VisualTeX, MIT, see NOTICE.md). The entire TeX parser is included, so there's no situation where a command is "not in the table."

Additionally, text boxes have been changed from VML to DrawingML: VML is a legacy format from before Office 2007, and it **doesn't handle line breaks correctly** – text can spill over into adjacent blocks.

## Building

```bash
npm run build --workspace retainpdf2doc   # Creates dist/cli.mjs
npm test --workspace retainpdf2doc
```

The `dist/` directory is not included in the repository. If the Python side can't find it, it will directly report this command, rather than leaving the user to guess at a non-zero exit code.

## Coverage

All 3579 formulas in the test suite have been processed, and **all have been converted to native OMML** (approximately 0.09ms per formula).

There were 9 formulas missing from 100% coverage: 8 were `\AA` (Å) and 1 was `\L` (Ł) – both are **text mode** symbols that MathJax's TeX input doesn't support. `src/text-symbols.mjs` replaces these with Unicode characters.

That table is **not** a resurrection of the old 47-entry symbol table. The key difference is in how it handles unknown commands. If a command is not in the table and MathJax doesn't recognize it, it will **fail explicitly** (`assertResolvedPresentationMathMl` actively rejects unparsed commands). The calling code preserves the original LaTeX text and reports it to stderr. Silent errors are impossible.

## Math Font

The formulas use the **Latin Modern Math** font, and it is **embedded in the document** (`assets/fonts/`, licensed under the GUST license, allowing redistribution).

Cambria Math is not used because it is only included in the Windows version of Office. It may not be available in macOS versions of Word, LibreOffice, or WPS. If it's missing, Word will replace it with a font that doesn't have mathematical glyphs, causing integrals, summations, and scalable brackets to appear as blocks. Embedding ensures it works regardless of whether the font is installed on the user's system.

The added size is a fixed **+0.49 MB** (compressed). For a 5-page document, this is a 35% increase in size; for a 29-page document, it's a 6% increase. The impact is smaller for larger documents.