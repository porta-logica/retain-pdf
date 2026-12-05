> English translation of [docs/api/04-翻译/06-翻译工作流.md](../../../../../docs/api/04-翻译/06-翻译工作流.md). The Chinese original is authoritative.

# Translation Workflow

## Book Workflow

The main chain for `workflow=book`:

```text
OCR child -> normalize -> translate -> render
```

Rust will first prepare the OCR results and then start the translation phase. After successful translation, the rendering process continues.

## Translate Workflow

The main chain for `workflow=translate`:

```text
OCR child -> normalize -> translate
```

The task ends after translation, and no final PDF is generated.

## Reusing Existing OCR Artifacts

If the request includes `source.artifact_job_id`, the backend can reuse existing OCR artifacts, directly preparing the input for translation, and avoiding re-OCR.

## Input for the Translation Phase

- `source_json`: Normalized `document.v1.json`
- `source_pdf`: The original PDF.
- `layout_json`: Provider layout/result JSON, which can be used for diagnostics or additional information.

## Output for the Translation Phase

- Translation manifest
- Page translation payloads
- Diagnostics
- Debug index
- Review artifact

The rendering phase should only consume the translation output and the source PDF. It should not read private fields from the OCR provider.

## Structure of the Translation Agent (2026-11-19)

When the translation engine is an agent, books classified as humanities and social sciences, and popular reading materials are translated by section (default starting from the second edition, 2026-11-19): Several pages of text are combined into a draft with paragraph numbers.
The entire draft is given to the model at once, and then divided back into sections based on the paragraph numbers. Each section is then compared to the original text to verify the meaning. For other formats such as academic papers and textbooks, the translation is still done page by page (first edition). The server has an environment variable:
When `RETAIN_AGENT_STRUCTURE=page` is set, even humanities books are translated page by page. Switching the structure will restart the translation process for the same task (without reusing the breakpoints from the other structure).
The interface, output, and editorial events remain unchanged. When translating by section, the `page_started` events will come in sequence for each section, and there will be only one `translate_call` and a pair of review events for each section.
See the proposal [Translating by Section](../../ops/planning/translation-agent/20261119-Translate%20by%20Section.md).