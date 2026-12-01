> English translation of [backend/pipeline/devtools/experiments/mineru_content_v2/README.md](../../../../../../../backend/pipeline/devtools/experiments/mineru_content_v2/README.md). The Chinese original is authoritative.

# MinerU `content_list_v2` Adaptation Experiment

This experimental pipeline converts MinerU's `content_list_v2.json` into a more structured intermediate JSON format, facilitating subsequent translation and rendering research.

It is intentionally isolated from the stable main pipeline and is not intended to be the default entry point.

Current recommendations:

- The main pipeline should primarily use `ocr/normalized/document.v1.json`.
- `ocr/unpacked/layout.json` should be reserved for adapter development, debugging, and backtracking.
- `content_list_v2.json` should only be used for more granular text/formula structure experiments.

## Input

- `output/<job-id>/ocr/unpacked/content_list_v2.json`

## Output

The output is a structured JSON file, primarily containing:

- A list of pages.
- Normalized block structures.
- Flattened text blocks and their corresponding `segments`.
- Non-text blocks retain their original MinerU payload.

## Execution

```bash
python scripts/devtools/experiments/mineru_content_v2/adapt_content_list_v2.py \
  --input output/<job-id>/ocr/unpacked/content_list_v2.json \
  --output output/<job-id>/ocr/mineru_content_v2_adapted.json
```

## Current Coverage

- Supports `title`, `paragraph`, `list`, `page_header`, `page_footer`, and `page_number`.
- `image`, `table`, and `equation_interline` elements are preserved as non-translatable blocks.
- MinerU list items are expanded into independent normalized blocks.

## Known Limitations

- Does not yet perform line-by-line geometric reconstruction.
- List item bounding boxes reuse the parent list's bounding box, as the MinerU input does not provide bounding boxes for individual items.
- Currently, it is not recommended as the default MinerU integration path.