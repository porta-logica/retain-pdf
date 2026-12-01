> English translation of [docs/adr/0002-use-typst-for-overlay-rendering.md](../../../../../docs/adr/0002-use-typst-for-overlay-rendering.md). The Chinese original is authoritative.

# 0002 Using Typst as the Overlay Rendering Engine for Translated Text

## Background

RetainPDF needs to overlay translated text onto the original PDF while preserving formulas, images, tables, and the overall page layout. PyMuPDF's text rendering capabilities are limited, and it lacks the expressiveness needed to handle complex Markdown, formulas, and automatic fitting.

## Decision

The rendering process uses Typst to generate overlays, which are then composited with the cleaned-up background of the original PDF.

PyMuPDF continues to be responsible for:

- Reading and saving PDFs.
- Copying bookmarks.
- Page redaction / background cleaning.
- Final PDF merging and compression.

Typst is responsible for:

- Formatting translated text.
- Rendering Markdown and formulas.
- Compiling overlay pages.

## Consequences

- The rendering layer must maintain a clear link between `layout -> RenderBlock -> Typst source -> overlay PDF`.
- The Typst layer should not directly understand the OCR provider or translation strategies.
- Errors in redaction and layout will be reflected in the visual result of the Typst overlay, but the responsibilities should not be mixed.

## Alternatives

- Use PyMuPDF directly to write text. This is simpler to implement, but it lacks the ability to handle complex formulas, Markdown, and automatic fitting.
- Convert the entire original PDF into an image and then overlay the text. This provides visual stability, but the output file will be significantly larger, and it will lose the ability to copy text and bookmarks, which are part of the PDF structure.