> English translation of [backend/pipeline/retainpdf_pipeline/render/visual_profile/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/visual_profile/README.md). The Chinese original is authoritative.

# Rendering Visual Profiles

The `visual_profile` layer is a general-purpose visual sampling layer used before rendering. Its responsibility is to determine the background color and foreground text color for each OCR item from the page pixels.

It does not determine whether a PDF is editable, nor does it decide whether to physically remove the original text. Subsequent rendering strategies only consume the stable output provided by this layer:

- `background_rgb`: The local background color that should be used when overlaying the translation.
- `text_rgb`: The text color that Typst should use when re-rendering the translation.
- `confidence`: The confidence level of the current color determination.
- `method`: The source of the sampling, such as `background_pixels+span_color` or `background_pixels+foreground_pixels`.
- `warnings`: Diagnostic information such as failure to identify the foreground.

Design Boundaries:

- The visual layer should always be able to run, and is applicable to editable PDFs, pseudo-editable PDFs, and image-based PDFs.
- The deletion layer is merely an optimization, and even if it fails, the visual overlay should guarantee the final result.
- This package only generates the visual profile; it does not modify the PDF or write rendering strategies.

During the preheating phase, the complete visual profile is written to `render_prewarm/visual_profile.v1.json`. The main preheating manifest only stores the relative path and a lightweight `colors_by_item_id`, so that color extraction, deletion, and Typst rendering can read the same local JSON file at different times, rather than relying on temporary objects in memory.