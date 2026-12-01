> English translation of [backend/pipeline/retainpdf_pipeline/render/pdf_structure_profile/README.md](../../../../../../../backend/pipeline/retainpdf_pipeline/render/pdf_structure_profile/README.md). The Chinese original is authoritative.

# PDF Structure Profile

The `pdf_structure_profile` records the structural elements inherent to the original PDF, rather than OCR-generated bounding boxes, and does not record color information.

It is best generated after OCR normalization and before translation, as it only relies on:

- The original PDF.
- The `item_id/bbox` of the normalized items, used to establish a mapping between OCR items and the PDF's internal text objects.

The output file is recommended to be named `pdf_structure_profile.v1.json`, and can be directly read during the deletion phase:

- `text_objects`: Bounding boxes for PDF text objects, obtained from `page.get_bboxlog()`.
- `text_spans`: Bounding boxes for visible text spans, obtained from `page.get_text("dict")`.
- `path_objects`: Bounding boxes for paths/vectors, obtained from `bboxlog`, which include markers that will block physical deletion.
- `image_objects`: Bounding boxes for images, obtained from `bboxlog`.
- `form_xobjects`: Bounding boxes for XObjects, obtained from `page.get_xobjects()`.
- `item_hits`: The best overlap mapping between OCR items and PDF text objects.

This profile serves as the factual basis for deletion strategies; it does not determine whether or not something will be deleted, nor does it modify the PDF.