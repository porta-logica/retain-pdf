> English translation of [docs/core/paddle_ocr_api/official/async_parse_official_excerpt.md](../../../../../../docs/core/paddle_ocr_api/official/async_parse_official_excerpt.md). The Chinese original is authoritative.

# Excerpts from the Official PaddleOCR-VL Service Implementation Guide

Source:

- GitHub Official Documentation:
  <https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/pipeline_usage/PaddleOCR-VL.md>
- Early excerpts stored in the current repository (historical source, the current file has been migrated):
  `backend/packages/retainpdf-data/src/ocr_provider/paddle/AsyncParse.md`

This excerpt only includes content directly related to integrating with this repository's provider and does not copy the entire official tutorial.

## 1. Markdown Content in the Official Response

The official service implementation example clearly demonstrates the following usage:

- Iterating through `result["layoutParsingResults"]`
- Reading `res["markdown"]["text"]`
- Reading `res["markdown"]["images"]`

This means that the Paddle official response not only provides structured `prunedResult` data, but also directly provides Markdown text and a mapping of Markdown images.

## 2. Key Response Structure

The structure most directly relevant to integration with this repository is:

```json
{
  "result": {
    "layoutParsingResults": [
      {
        "prunedResult": {},
        "markdown": {
          "text": "...",
          "images": {}
        },
        "outputImages": {},
        "inputImage": "..."
      }
    ]
  }
}
```

Field meanings:

- `prunedResult`: Structured page parsing results.
- `markdown.text`: Page-level Markdown text.
- `markdown.images`: Mapping of relative paths of images in the Markdown to their content/address.
- `outputImages`: Visualization or intermediate image results.
- `inputImage`: Input page image.

It is important to note the following:

- The keys in `markdown.images` are not "suggested values" but the actual relative paths referenced in the Markdown/HTML content.
- If the content contains `<img src="imgs/xxx.jpg">`, the key in `images` should be `imgs/xxx.jpg`.
- Integrating parties should not arbitrarily modify these provider-returned relative paths to a different directory structure; they can only perform the smallest, reversible packaging during the release phase.

## 3. Request Parameters Directly Related to the Current Main Branch of This Repository

- `restructurePages`
  Used for restructuring multi-page PDFs, affecting cross-page table and paragraph heading level recognition.
- `mergeTables`
  Merges tables across pages.
- `relevelTitles`
  Recognizes paragraph heading levels.
- `showFormulaNumber`
  Controls whether to include formula numbering in the Markdown.
- `prettifyMarkdown`
  Controls whether to output beautified Markdown.
- `visualize`
  Controls whether to return image results.

## 4. Conclusions for Our System's Implementation

The conclusions are straightforward:

1. `markdown_ready = false` should no longer be attributed to Paddle not officially supporting Markdown.
2. If the task already provides `markdown.text` / `markdown.images`, it should be exported as a job markdown artifact in our product layer.
3. The provider adapter/pipeline needs to clearly distinguish between:
   - Standardizing structured documents.
   - Saving Markdown output.
   - Saving Markdown images.
4. Markdown image paths should follow the provider's return values. If page prefixes are added to avoid conflicts for multi-page tasks, only this type of outer-scope packaging should be used, and the internal relative path pattern should not be hardcoded.

## 5. Update Principles

In the future, if we continue to supplement the Paddle documentation, prioritize these areas:

- Official entry point.
- Fields and parameters directly related to the current repository.
- Mapping to this repository's artifacts/normalized documents/provider adapter.

Do not simply copy the entire official deployment tutorial.