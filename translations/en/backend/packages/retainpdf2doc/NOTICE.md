> English translation of [backend/packages/retainpdf2doc/NOTICE.md](../../../../../backend/packages/retainpdf2doc/NOTICE.md). The Chinese original is authoritative.

# Third-Party Code

The source code for **VisualTeX** is located in the `vendor/visualtex/` directory, and it is licensed under the MIT protocol:

- Upstream: https://github.com/paulhe666/visualtex
- Based on `@visualtex/core` 0.2.0 and `@visualtex/office` 0.2.0
- License: MIT (see LICENSE-VISUALTEX)

## Why "vendor" instead of a dependency?

These packages are **not published on npm** (`npm view @visualtex/core` returns a 404 error), so they cannot be installed as regular dependencies.

## What we modified?

We only modified parts that allow it to be compiled outside of the original repository. No lines of logic were changed:

- `office/docx/fonts/fontEmbedding.ts` and `office/docx/package/validatePackage.ts`:
  `from "@visualtex/core"` was changed to point to the relative path of the core module within the `vendor` directory.
- `office/docx/model/types.ts`: The `BuildNativeMathDocxOptions` was removed. This option is used as an input for the "semantic reordering" feature in the upstream project, which relies on the core's document model. We only use the `buildDocxPackage` primitive and construct the document body ourselves, so we removed this dependency along with it.

## What we did not include?

pptx parsing, markdown parsing, the fixed layout builder in `docx/paddleocr/`, and semantic reordering (`buildDocument.ts`).

The last one, semantic reordering, is particularly worth mentioning: The upstream's fixed layout builder uses a hardcoded font size table based on block labels (e.g., `doc_title` → Arial 17pt), plus a rough estimate of `heightPt * 0.7`. In contrast, the font sizes in RetainPDF are derived from the convergence results of the layout layer (reading back the translated PDF or using a reader's binary search approach). We implemented our own version because it is more accurate, not because we think the upstream version is unusable.

## Fonts

`assets/fonts/latinmodern-math.otf` is Latin Modern Math, licensed under the GUST Font License (which allows redistribution, see the GUST-FONT-LICENSE.txt, README, or MANIFEST file in the same directory). The fonts are embedded in the document, so the target machine does not need to have them pre-installed.

## What else is in the package?

- `src/`: Our own code: layout specifications (`spec.mjs`), document body construction (`body.mjs`, including DrawingML absolute positioning of text boxes + background images + sections), formula bridging (`formula.mjs`), text mode symbol normalization (`text-symbols.mjs`), and the CLI.
- `vendor/`: The upstream's formula processing and docx packaging primitives, as mentioned above.