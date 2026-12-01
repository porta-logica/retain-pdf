> English translation of [experiments/doc2x-gs/README.md](../../../../../experiments/doc2x-gs/README.md). The Chinese original is authoritative.

# doc2x-gs: Experiment to Remove Text from PDF Content Stream

This directory is used to reproduce the experiment of "removing the main text while preserving inline formulas" in a PDF content stream.

## Goal

To validate a more fine-grained approach than simply covering the entire bounding box:

- Avoid rasterizing entire pages.
- Avoid deleting content based on large bounding boxes.
- Directly modify the PDF content stream.
- Remove `TJ/Tj` text-show operations for regular text.
- Preserve the small `Tj/Tm` operations and vector elements within inline formulas.
- Subsequently, overlay our Typst Chinese translation.

The closed-source reference file `电子结构方法-第四章-高斯基组-onlyTrans.pdf` essentially follows a similar approach: the original English text is not extractable, but the inline formulas are preserved as the original PDF text/vector.

## Files

- `电子结构方法-第四章-高斯基组.pdf`: The original sample PDF.
- `电子结构方法-第四章-高斯基组-onlyTrans.pdf`: Output from a closed-source project, used for comparison.
- `content_stream_text_strip.py`: The current proof-of-concept (POC) script.
- `work/`: The directory for experiment outputs.

## Running

Run in this directory:

```bash
python3 content_stream_text_strip.py \
  --input 电子结构方法-第四章-高斯基组.pdf \
  --output work/content-op-strip.pdf \
  --diagnostics work/content-op-strip-diagnostics.json \
  --preview work/content-op-strip-page1.png \
  --pages 1
```

You can also run the expert-recommended approach of "redacting and then pasting back into the formula area":

```bash
python3 redact_restore_formula.py \
  --input 电子结构方法-第四章-高斯基组.pdf \
  --output work/redact-restore-formula.pdf \
  --diagnostics work/redact-restore-formula-diagnostics.json \
  --preview work/redact-restore-formula-page1.png \
  --pages 1
```

Output:

- `work/content-op-strip.pdf`
- `work/content-op-strip-diagnostics.json`
- `work/content-op-strip-page1.png`

## Current Results

For page 1:

- The English text, English headings, and footers have been removed.
- Three inline formulas have been preserved.
- The PDF has not been rasterized, and the formulas are still the original PDF objects.
- The extracted text now consists almost entirely of formula blocks.

## Current Limitations

This is still a sample POC and not a general-purpose backend implementation.

The current rules rely on specific structural features of this PDF:

- The main text is primarily encoded as long `TJ` arrays.
- Inline formulas are primarily encoded as numerous small `Tj/Tm` operations.
- Additional rules are needed to remove isolated variables within the text.

A general-purpose backend version requires:

- A stable `Tj/TJ -> bbox` mapping.
- Integration with PaddleOCR's `display_formula` bounding boxes as protected areas.
- Preserving original text operations within the protected areas and removing text operations outside the protected areas.
- Making this a selectable rendering mode in conjunction with existing Typst overlay/source cleanup strategies.

## Recommended Integration Approach

Experts recommend prioritizing the integration of `apply_redactions + show_pdf_page` because the engineering complexity is significantly lower than a complete text-op interpreter.

The backend process could be:

1. In the OCR stage, preserve the `display_formula` bounding boxes.
2. In the cleanup stage, redact the bounding boxes for the translated text.
3. After redaction, paste the formulas back into their original areas from the original PDF, using the `display_formula` bounding boxes as a guide.
4. Overlay the Typst Chinese translation.
5. If pasting back fails, fall back to the existing bounding box covering/stripping method.